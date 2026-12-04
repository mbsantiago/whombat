"""Errors raised by storage configuration and file operations."""

from whombat.core.storages.types import DatasetStorage
from whombat.exceptions import WhombatError


class StorageError(WhombatError):
    """Base class for errors originating in a storage backend.

    Catch this class when an operation can handle any storage failure.
    """


class StorageResolutionError(StorageError, RuntimeError):
    """Raised when no storage binding contains the requested recording."""


class StorageConfigurationError(StorageError):
    """Raised for an invalid storage config or unsupported schema version.

    The exception message describes the rejected configuration. Pydantic
    validation details remain available through ``__cause__`` when present.
    """


class StorageUnavailableError(StorageError):
    """Raised when a configured storage root or backend is unavailable.

    Use this when a drive is unmounted or a backend cannot be reached. An
    absent recording on an available backend raises ``RecordingNotFoundError``.
    """


class StoragePermissionError(StorageError, PermissionError):
    """Raised when access to a storage root or object is denied.

    The underlying permission failure is retained in ``__cause__``.
    """


class InvalidLocatorError(StorageError):
    """Raised when a locator is malformed or escapes its storage root.

    Attributes
    ----------
    storage : DatasetStorage
        Backend rejecting the locator.
    locator : str
        Supplied locator.
    message : str
        Description of the validation failure.
    """

    def __init__(
        self, storage: DatasetStorage, locator: str, message: str
    ) -> None:
        super().__init__(message)
        self.storage = storage
        self.locator = locator
        self.message = message


class RecordingNotFoundError(StorageError, FileNotFoundError):
    """Raised when a valid locator has no recording on available storage.

    Attributes
    ----------
    storage : DatasetStorage
        Backend searched for the recording.
    locator : str
        Supplied locator.
    message : str
        Description of the missing object.
    """

    def __init__(
        self, storage: DatasetStorage, locator: str, message: str
    ) -> None:
        super().__init__(message)
        self.storage = storage
        self.locator = locator
        self.message = message
