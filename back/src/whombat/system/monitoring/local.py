"""Opt-in monitoring of database queries.

The monitor answers three questions about the database load of each
request: how many queries ran, which were the slowest, and which were
repeated. It also keeps process-wide totals so the most used and the
slowest statements can be reviewed across requests.

It is built on SQLAlchemy engine events, so it works with every backend and
sends nothing outside the process. Only the SQL text (with bind
placeholders) is recorded. Parameter values are never stored or logged;
they are only hashed to tell identical repeated queries apart from the same
statement run with different values.
"""

import hashlib
import logging
import time
from collections import Counter
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Engine, event
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from whombat.system.settings import Settings

__all__ = [
    "LOGGER_NAME",
    "QueryMonitoringMiddleware",
    "QueryRecorder",
    "QueryStats",
    "get_query_stats",
    "reset_query_stats",
    "start_recording",
    "stop_recording",
    "log_query_stats",
    "shorten",
]

LOGGER_NAME = "whombat.monitoring.local"
"""Name of the logger used for all local monitoring output."""

logger = logging.getLogger(LOGGER_NAME)

MAX_TRACKED_STATEMENTS = 2000
"""Cap on distinct statements kept in the process-wide totals."""

MAX_STATEMENT_LENGTH = 300
"""Statements are shortened to this length when logged."""


def _normalize(statement: str) -> str:
    return " ".join(statement.split())


def shorten(statement: str) -> str:
    if len(statement) <= MAX_STATEMENT_LENGTH:
        return statement
    return statement[:MAX_STATEMENT_LENGTH] + "..."


def _hash_parameters(parameters: Any) -> str:
    return hashlib.blake2b(
        repr(parameters).encode(), digest_size=8
    ).hexdigest()


@dataclass
class QueryRecorder:
    """Queries run while handling a single request."""

    count: int = 0
    total_seconds: float = 0.0
    slowest: list[tuple[float, str]] = field(default_factory=list)
    statements: Counter[str] = field(default_factory=Counter)
    identical: Counter[tuple[str, str]] = field(default_factory=Counter)

    def add(self, statement: str, parameters: Any, seconds: float) -> None:
        statement = _normalize(statement)
        self.count += 1
        self.total_seconds += seconds
        self.statements[statement] += 1
        self.identical[(statement, _hash_parameters(parameters))] += 1
        self.slowest.append((seconds, statement))
        self.slowest.sort(key=lambda item: item[0], reverse=True)
        del self.slowest[5:]

    def repeated_statements(self, threshold: int) -> list[tuple[str, int]]:
        """Statements run at least `threshold` times in the request."""
        return [
            (statement, count)
            for statement, count in self.statements.most_common()
            if count >= threshold
        ]

    def identical_repeats(self) -> int:
        """Count queries that repeated an earlier query exactly."""
        return sum(count - 1 for count in self.identical.values())


@dataclass
class _Totals:
    count: int = 0
    total_seconds: float = 0.0
    max_seconds: float = 0.0


@dataclass
class QueryStats:
    """Process-wide totals per statement."""

    totals: dict[str, _Totals] = field(default_factory=dict)
    dropped: int = 0

    def add(self, statement: str, seconds: float) -> None:
        entry = self.totals.get(statement)
        if entry is None:
            if len(self.totals) >= MAX_TRACKED_STATEMENTS:
                self.dropped += 1
                return
            entry = self.totals[statement] = _Totals()
        entry.count += 1
        entry.total_seconds += seconds
        entry.max_seconds = max(entry.max_seconds, seconds)

    def most_used(self, n: int = 10) -> list[tuple[str, _Totals]]:
        return sorted(
            self.totals.items(), key=lambda item: item[1].count, reverse=True
        )[:n]

    def slowest(self, n: int = 10) -> list[tuple[str, _Totals]]:
        return sorted(
            self.totals.items(),
            key=lambda item: item[1].max_seconds,
            reverse=True,
        )[:n]


_current: ContextVar[QueryRecorder | None] = ContextVar(
    "whombat_query_recorder", default=None
)
_stats = QueryStats()


def get_query_stats() -> QueryStats:
    return _stats


def reset_query_stats() -> None:
    global _stats
    _stats = QueryStats()


def start_recording() -> tuple[QueryRecorder, Any]:
    """Start recording queries in the current context."""
    recorder = QueryRecorder()
    return recorder, _current.set(recorder)


def stop_recording(token: Any) -> None:
    _current.reset(token)


@event.listens_for(Engine, "before_cursor_execute")
def _start_timer(conn, cursor, statement, parameters, context, executemany):
    if _current.get() is None:
        return
    conn.info.setdefault("whombat_query_start", []).append(time.perf_counter())


@event.listens_for(Engine, "after_cursor_execute")
def _stop_timer(conn, cursor, statement, parameters, context, executemany):
    recorder = _current.get()
    starts = conn.info.get("whombat_query_start")
    if recorder is None or not starts:
        return
    seconds = time.perf_counter() - starts.pop()
    recorder.add(statement, parameters, seconds)
    _stats.add(_normalize(statement), seconds)


@event.listens_for(Engine, "handle_error")
def _record_failed_query(exception_context):
    # NOTE: SQLAlchemy does not emit `after_cursor_execute` when a statement
    # raises, so failed queries (for example after waiting on a database
    # lock) are finished here. Each execution ends in exactly one of the two.
    recorder = _current.get()
    connection = exception_context.connection
    statement = exception_context.statement
    if recorder is None or connection is None or statement is None:
        return

    starts = connection.info.get("whombat_query_start")
    if not starts:
        return

    seconds = time.perf_counter() - starts.pop()
    recorder.add(statement, exception_context.parameters, seconds)
    _stats.add(_normalize(statement), seconds)


def log_query_stats(n: int = 10) -> None:
    """Log the most used and slowest statements seen by this process."""
    stats = get_query_stats()
    if not stats.totals:
        return

    logger.info("Most used database queries:")
    for statement, entry in stats.most_used(n):
        logger.info(
            "  %d runs, %.1f ms total: %s",
            entry.count,
            entry.total_seconds * 1000,
            shorten(statement),
        )

    logger.info("Slowest database queries:")
    for statement, entry in stats.slowest(n):
        logger.info(
            "  %.1f ms max over %d runs: %s",
            entry.max_seconds * 1000,
            entry.count,
            shorten(statement),
        )

    if stats.dropped:
        logger.info(
            "%d queries were not tracked: too many distinct statements.",
            stats.dropped,
        )


class QueryMonitoringMiddleware:
    """Log database query statistics for each HTTP request."""

    def __init__(self, app: ASGIApp, settings: Settings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        status = 500

        async def send_wrapper(message: Message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        recorder, token = start_recording()
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            stop_recording(token)
            self.report(scope, status, recorder)

    def report(self, scope: Scope, status: int, recorder: QueryRecorder):
        if recorder.count == 0:
            return

        slow_seconds = self.settings.query_monitoring_slow_ms / 1000
        repeat_threshold = self.settings.query_monitoring_repeat_threshold

        logger.info(
            "%s %s -> %d: %d queries in %.1f ms (%d exact repeats)",
            scope["method"],
            scope["path"],
            status,
            recorder.count,
            recorder.total_seconds * 1000,
            recorder.identical_repeats(),
        )

        for seconds, statement in recorder.slowest:
            if seconds < slow_seconds:
                break
            logger.warning(
                "Slow query (%.1f ms): %s", seconds * 1000, shorten(statement)
            )

        for statement, count in recorder.repeated_statements(repeat_threshold):
            logger.warning(
                "Query run %d times in one request: %s",
                count,
                shorten(statement),
            )
