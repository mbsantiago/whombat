"""Optional error and performance monitoring with Sentry.

Sentry is disabled unless `sentry_dsn` is set. It needs the `sentry` extra
(`pip install whombat[sentry]`), which is already included in the Docker
image. This uses the configuration contract of Sentry SDK 3.
"""

import logging
from importlib import metadata
from typing import Any

from whombat.system.monitoring.local import LOGGER_NAME
from whombat.system.settings import Settings

__all__ = ["init_sentry"]

logger = logging.getLogger("whombat.sentry")


def get_release() -> str | None:
    try:
        return f"whombat@{metadata.version('whombat')}"
    except metadata.PackageNotFoundError:
        return None


def init_sentry(settings: Settings, **options: Any) -> bool:
    """Start reporting to Sentry if a DSN is configured.

    Returns
    -------
    bool
        Whether Sentry reporting was started.
    """
    if not settings.sentry_dsn:
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import (
            LoggingIntegration,
            ignore_logger,
            ignore_logger_for_events,
        )
    except ImportError:
        logger.warning(
            "A Sentry DSN is set but sentry-sdk is not installed. "
            "Install it with `pip install whombat[sentry]`. "
            "Continuing without Sentry."
        )
        return False

    # NOTE: The FastAPI, Starlette and SQLAlchemy integrations are enabled
    # automatically by the SDK, so unhandled request errors are reported and
    # slow queries show up in traces. Logging is not, so it is enabled here:
    # error logs become events and INFO and WARNING logs are kept as
    # breadcrumbs, the trail of what happened before an error. Logs are not
    # sent to the separate Sentry Logs product (`level=None`).
    # Log messages are sent as written, so they must not contain user data.
    integrations = [
        LoggingIntegration(
            level=None,
            event_level=logging.ERROR,
            breadcrumb_level=logging.INFO,
        ),
        *options.pop("integrations", []),
    ]

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        release=get_release(),
        traces_sample_rate=settings.sentry_traces_sample_rate,
        # NOTE: Collect only what is needed to debug errors and slow
        # requests. Anything that can hold user data stays out: user
        # identity, cookies, request headers, request bodies, query string
        # values, SQL parameter values and local variables in stack frames.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "stack_frame_variables": False,
        },
        integrations=integrations,
        **options,
    )

    # NOTE: Local query monitoring output contains SQL text and must stay
    # local, so keep it out of breadcrumbs, events and Sentry logs.
    ignore_logger_for_events(LOGGER_NAME)
    ignore_logger(LOGGER_NAME)

    logger.info("Sentry monitoring is enabled.")
    return True
