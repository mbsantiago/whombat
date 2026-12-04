import json
from typing import Any

from uvicorn.config import LOGGING_CONFIG

from whombat.system.data import get_app_data_dir
from whombat.system.settings import Settings


def get_logging_config(settings: Settings) -> dict[str, Any]:
    """Get the logging configuration.

    Will create the logging configuration file if it does not exist,
    otherwise it will read the configuration from the file.

    Parameters
    ----------
    settings: Settings
        The application settings.

    Returns
    -------
    dict[str, Any]
        The logging configuration.
    """
    if settings.dev:
        return generate_dev_logging_config()

    data_dir = get_app_data_dir()
    log_config_file = data_dir / settings.log_config

    if not log_config_file.exists():
        config = generate_logging_config(settings)
        log_config_file.write_text(json.dumps(config, indent=4))

    try:
        config = json.loads(log_config_file.read_text())
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid logging configuration: {log_config_file}"
        ) from error
    _upgrade_legacy_console_handlers(config)
    return config


def _upgrade_legacy_console_handlers(config: dict[str, Any]) -> None:
    """Separate application logging in older generated configurations."""
    if "whombat" not in config.get("formatters", {}):
        return

    handlers = config.get("handlers", {})
    if handlers.get("console") != {
        "class": "logging.StreamHandler",
        "formatter": "access",
        "stream": "ext://sys.stdout",
    }:
        return

    for name in ("whombat", "uvicorn"):
        logger = config.get("loggers", {}).get(name, {})
        if "console" not in logger.get("handlers", []):
            continue

        handlers.setdefault(
            "console.application", _application_console_handler()
        )
        logger["handlers"] = [
            "console.application" if handler == "console" else handler
            for handler in logger["handlers"]
        ]


def _application_console_handler() -> dict[str, str]:
    return {
        "class": "logging.StreamHandler",
        "formatter": "whombat",
        "stream": "ext://sys.stdout",
    }


def generate_dev_logging_config():
    """Generate the logging configuration for development.

    Returns
    -------
    dict[str, Any]
        The logging configuration.
    """
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            **LOGGING_CONFIG["formatters"],
            "whombat": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            },
        },
        "handlers": {
            "default": {
                "class": "logging.StreamHandler",
                "formatter": "whombat",
                "stream": "ext://sys.stdout",
            },
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "access",
                "stream": "ext://sys.stdout",
            },
            "console.error": {
                "class": "logging.StreamHandler",
                "formatter": "default",
                "stream": "ext://sys.stderr",
            },
        },
        "loggers": {
            "uvicorn": {
                "handlers": ["default"],
                "level": "INFO",
                "propagate": False,
            },
            "uvicorn.error": {
                "handlers": ["default", "console.error"],
                "level": "INFO",
                "propagate": False,
            },
            "uvicorn.access": {
                "handlers": ["console"],
                "level": "INFO",
                "propagate": False,
            },
            "whombat": {
                "handlers": ["default"],
                "level": "DEBUG",
                "propagate": False,
            },
        },
    }


def generate_logging_config(settings: Settings) -> dict[str, Any]:
    """Generate the logging configuration.

    Parameters
    ----------
    settings: Settings
        The application settings.

    Returns
    -------
    dict[str, Any]
        The logging configuration.
    """
    data_dir = get_app_data_dir()
    log_dir = data_dir / settings.log_dir
    whombat_log_file = log_dir / "whombat.log"
    access_log_file = log_dir / "access.log"
    error_log_file = log_dir / "error.log"

    if settings.log_to_file:
        log_dir.mkdir(parents=True, exist_ok=True)
        whombat_log_file.touch(exist_ok=True)
        access_log_file.touch(exist_ok=True)
        error_log_file.touch(exist_ok=True)

    file_handlers = {
        "error": {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "default",
            "filename": str(error_log_file),
            "backupCount": 10,
            "maxBytes": 2 * 1024 * 1024,
        },
        "access": {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "access",
            "filename": str(access_log_file),
            "backupCount": 10,
            "maxBytes": 2 * 1024 * 1024,
        },
        "default": {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "whombat",
            "filename": str(whombat_log_file),
            "backupCount": 10,
            "maxBytes": 2 * 1024 * 1024,
        },
    }

    console_handlers = {
        "console.application": _application_console_handler(),
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "access",
            "stream": "ext://sys.stdout",
        },
        "console.error": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "stream": "ext://sys.stderr",
        },
    }

    handlers = {}
    if settings.log_to_file:
        handlers.update(file_handlers)

    if settings.log_to_stdout:
        handlers.update(console_handlers)

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            **LOGGING_CONFIG["formatters"],
            "whombat": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            },
        },
        "handlers": handlers,
        "loggers": {
            "uvicorn": {
                "handlers": _get_handlers(
                    "default", "console.application", settings
                ),
                "level": "INFO",
                "propagate": False,
            },
            "uvicorn.error": {
                "handlers": _get_handlers("error", "console.error", settings),
                "level": "INFO",
                "propagate": False,
            },
            "uvicorn.access": {
                "handlers": _get_handlers("access", "console", settings),
                "level": "INFO",
                "propagate": False,
            },
            "whombat": {
                "handlers": _get_handlers(
                    "default", "console.application", settings
                ),
                "level": settings.log_level.upper(),
                "propagate": False,
            },
        },
    }


def _get_handlers(
    file_handler: str,
    console_handler: str,
    settings: Settings,
) -> list[str]:
    if settings.log_to_file and settings.log_to_stdout:
        return [file_handler, console_handler]

    if settings.log_to_file:
        return [file_handler]

    if settings.log_to_stdout:
        return [console_handler]

    return []
