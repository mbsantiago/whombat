"""Optional monitoring: Sentry reporting and local query logging.

Both are disabled by default. See the monitoring guide for details.
"""

from fastapi import FastAPI

from whombat.system.monitoring.local import (
    QueryMonitoringMiddleware,
    log_query_stats,
)
from whombat.system.monitoring.sentry import init_sentry
from whombat.system.settings import Settings

__all__ = [
    "add_monitoring_middleware",
    "init_monitoring",
    "shutdown_monitoring",
]


def init_monitoring(settings: Settings) -> None:
    """Start the monitoring that needs to run before the app is created."""
    init_sentry(settings)


def add_monitoring_middleware(app: FastAPI, settings: Settings) -> None:
    """Add the local query monitoring middleware if it is enabled."""
    if settings.query_monitoring:
        app.add_middleware(QueryMonitoringMiddleware, settings=settings)


def shutdown_monitoring(settings: Settings) -> None:
    """Log what monitoring collected while the app was running."""
    if settings.query_monitoring:
        log_query_stats()
