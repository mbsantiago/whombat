"""Custom exceptions for Whombat."""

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


class WhombatError(Exception):
    """Base class for application-defined errors.

    Catch this class at application boundaries to handle Whombat errors while
    allowing unrelated Python and database exceptions to propagate.
    """


class NotFoundError(RuntimeError, WhombatError):
    """Raised when an application resource lookup finds no matching object.

    Storage-specific file lookups use ``RecordingNotFoundError`` instead.
    """


class DuplicateObjectError(RuntimeError, WhombatError):
    """Raised when a unique application object already exists.

    Use for tags and other resources identified by a unique set of fields.
    The message identifies the conflicting object or unique constraint.
    """


class MissingDatabaseError(RuntimeError, WhombatError):
    """Raised when the configured database cannot be opened or reached.

    The original connection failure can be retained as ``__cause__``.
    """


class DataIntegrityError(RuntimeError, WhombatError):
    """Raised when database constraints prevent an operation.

    Cascading deletes can conflict with foreign-key restrictions. The
    message describes the constraint failure and its affected objects.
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
