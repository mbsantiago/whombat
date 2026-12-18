"""Custom exceptions for Whombat."""

__all__ = [
    "WhombatError",
    "NotFoundError",
    "UserAlreadyExists",
    "DataFormatError",
    "SettingsError",
    "PathOutsideRootError",
]


class WhombatError(Exception):
    """Base class for application-defined errors."""


class SettingsError(RuntimeError, WhombatError):
    """Raised when a Whombat settings file cannot be loaded."""


class NotFoundError(RuntimeError, WhombatError):
    """Raised when an application resource lookup finds no matching object.

    Storage-specific file lookups use ``RecordingNotFoundError`` instead.
    """


class UserAlreadyExists(WhombatError):
    """Raised when a user identity is already registered."""


class DataFormatError(RuntimeError, WhombatError):
    """Raised when imported or supplied data has an unexpected format.

    Attributes
    ----------
    format : str
        Expected format name.
    name : str | None
        Name of the input, if available.
    details : str | None
        Additional information about the format error.
    """

    format: str
    """The expected format."""

    def __init__(
        self,
        message: str,
        format: str,
        name: str | None = None,
        details: str | None = None,
    ):
        super().__init__(message)
        self.format = format
        self.name = name
        self.details = details


class PathOutsideRootError(ValueError, WhombatError):
    """Raised when a path resolves outside its permitted root."""
