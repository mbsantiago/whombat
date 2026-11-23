"""Custom exceptions for Whombat."""

from whombat.core.db.exceptions import (
    DataIntegrityError,
    DuplicateObjectError,
    MissingDatabaseError,
)
from whombat.errors import WhombatError

__all__ = [
    "WhombatError",
    "NotFoundError",
    "DuplicateObjectError",
    "MissingDatabaseError",
    "DataIntegrityError",
    "DataFormatError",
    "SettingsError",
]


class SettingsError(RuntimeError):
    """Raised when a Whombat settings file cannot be loaded."""


class NotFoundError(RuntimeError, WhombatError):
    """Raised when an application resource lookup finds no matching object.

    Storage-specific file lookups use ``RecordingNotFoundError`` instead.
    """


class InvalidAudioFileError(RuntimeError, WhombatError):
    """Raised when an audio file is invalid or unreadable.

    The message describes the failure and its affected file.
    """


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
