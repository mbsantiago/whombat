"""Optional error and performance monitoring with Sentry.

Sentry is disabled unless `sentry_dsn` is set. It needs the `sentry` extra
(`pip install whombat[sentry]`), which is already included in the Docker
image.
"""

import logging
from importlib import metadata
from typing import Any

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
    except ImportError:
        logger.warning(
            "A Sentry DSN is set but sentry-sdk is not installed. "
            "Install it with `pip install whombat[sentry]`. "
            "Continuing without Sentry."
        )
        return False

    # NOTE: The FastAPI, Starlette and SQLAlchemy integrations are enabled
    # automatically by the SDK, so unhandled request errors are reported and
    # slow queries show up in traces. SQL parameter values are not sent.
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        release=get_release(),
        traces_sample_rate=settings.sentry_traces_sample_rate,
        send_default_pii=False,
        # NOTE: Request bodies can hold usernames, annotations and other
        # user data, so they are never sent.
        max_request_body_size="never",
        # NOTE: Stack frames would otherwise include variable values.
        include_local_variables=False,
        **options,
    )
    logger.info("Sentry monitoring is enabled.")
    return True
