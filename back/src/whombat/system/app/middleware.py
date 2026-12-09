import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from whombat.system import query_monitor
from whombat.system.settings import Settings

logger = logging.getLogger(__name__)

__all__ = ["add_middlewares"]


async def debug_exception_handling_middleware(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception as exc:
        logger.warning("Unhandled error: %s", exc)
        return JSONResponse(
            content={
                "exception": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc(),
            },
            status_code=500,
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

        recorder, token = query_monitor.start_recording()
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            query_monitor.stop_recording(token)
            self.report(scope, status, recorder)

    def report(
        self,
        scope: Scope,
        status: int,
        recorder: query_monitor.QueryRecorder,
    ):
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
                "Slow query (%.1f ms): %s",
                seconds * 1000,
                query_monitor.shorten(statement),
            )

        for statement, count in recorder.repeated_statements(repeat_threshold):
            logger.warning(
                "Query run %d times in one request: %s",
                count,
                query_monitor.shorten(statement),
            )


def add_middlewares(app: FastAPI, settings: Settings):
    if settings.query_monitoring:
        app.add_middleware(QueryMonitoringMiddleware, settings=settings)

    if settings.debug:
        app.middleware("http")(debug_exception_handling_middleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
