"""Local filesystem-backed dataset storage definitions."""

import os
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import BinaryIO, Literal, Self

from pydantic import BaseModel, ConfigDict, field_validator

from whombat.core import files
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageConfigurationError,
    StoragePermissionError,
    StorageUnavailableError,
)
from whombat.core.storages.types import StorageStatus
from whombat.core.validation import validate_schema_input

__all__ = [
    "LocalFilesystemStorage",
    "LocalDatasetStorageConfig",
]


class LocalDatasetStorageConfig(BaseModel):
    """Versioned configuration for local filesystem storage."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    """Supported schema version for serialized local storage configs."""

    storage_type: Literal["local"] = "local"
    """Registry key identifying the local filesystem backend."""

    base_dir: Path
    """Absolute storage root, including unavailable or moved directories.

    A ``~/...`` input expands to the user's home directory before validation;
    the expanded absolute path is stored in the config.
    """

    @field_validator("base_dir", mode="before")
    @classmethod
    def expand_home(cls, value: object) -> object:
        """Expand a home alias before checking for an absolute root."""
        if isinstance(value, (str, Path)):
            try:
                return Path(value).expanduser()
            except RuntimeError as exc:
                raise ValueError("Unknown home directory") from exc
        return value

    @field_validator("base_dir")
    @classmethod
    def require_absolute_root(cls, value: Path) -> Path:
        """Accept absolute roots even when their drives are unavailable."""
        if not value.is_absolute():
            raise ValueError("Local storage root must be absolute")
        return value


class LocalFilesystemStorage:
    """Read audio under a configured local filesystem root.

    Locators are stored relative to the root. Concrete absolute paths inside
    that root are accepted as input and normalized to relative locators.
    """

    def __init__(
        self, config: LocalDatasetStorageConfig | Mapping[str, object]
    ) -> None:
        """Validate a complete config and initialize its resolved root.

        Parameters
        ----------
        config
            Local storage config model or a mapping of its fields.

        Raises
        ------
        StorageConfigurationError
            If the supplied configuration is invalid.
        """
        self._config = validate_schema_input(config, LocalDatasetStorageConfig)
        self._base_dir = self._config.base_dir.resolve()

    @property
    def config(self) -> LocalDatasetStorageConfig:
        """Return the validated, immutable storage configuration."""
        return self._config

    @property
    def base_dir(self) -> Path:
        """Return the resolved root used for file operations."""
        return self._base_dir

    def resolve_locator(self, locator: str) -> Path:
        """Return a storage-relative path after containment checks.

        Parameters
        ----------
        locator
            Relative locator or absolute path within this storage root.

        Raises
        ------
        InvalidLocatorError
            If the path escapes the root or uses a home-directory alias.
        StoragePermissionError
            If access to the path is denied.
        StorageUnavailableError
            If the filesystem cannot resolve the path.
        """
        if locator.startswith("~"):
            raise InvalidLocatorError(
                storage=self,
                locator=locator,
                message="Home aliases are not valid recording locators",
            )
        path = Path(locator)
        if not path.is_absolute():
            path = self.base_dir / path
        try:
            resolved = path.resolve()
        except PermissionError as exc:
            raise StoragePermissionError("Access to locator denied") from exc
        except OSError as exc:
            raise StorageUnavailableError("Unable to resolve locator") from exc
        except RuntimeError as exc:
            raise InvalidLocatorError(
                storage=self, locator=locator, message=str(exc)
            ) from exc
        if not resolved.is_relative_to(self.base_dir):
            raise InvalidLocatorError(
                storage=self,
                locator=locator,
                message="Locator escapes the storage root",
            )
        return resolved.relative_to(self.base_dir)

    def normalize_locator(self, locator: str) -> str:
        """Return the validated storage-relative string for persistence."""
        return self.resolve_locator(locator).as_posix()

    def _check_root(self) -> None:
        """Distinguish an unavailable root from a denied one.

        Raises
        ------
        StorageUnavailableError
            If the root is missing or is not a directory.
        StoragePermissionError
            If the root cannot be inspected.
        """
        try:
            root_mode = self.base_dir.stat().st_mode
        except PermissionError as exc:
            raise StoragePermissionError(
                "Access to storage root denied"
            ) from exc
        except OSError as exc:
            raise StorageUnavailableError(
                "Local storage root is unavailable"
            ) from exc
        if not stat.S_ISDIR(root_mode):
            raise StorageUnavailableError("Local storage root is unavailable")

    def check_status(self) -> StorageStatus:
        """Check read access to the configured root at this moment.

        Returns
        -------
        StorageStatus
            Health and any storage error observed while opening the root.
        """
        try:
            self._check_root()
            with os.scandir(self.base_dir):
                pass
        except (StorageUnavailableError, StoragePermissionError) as exc:
            return StorageStatus(healthy=False, error=exc)
        except PermissionError as exc:
            error = StoragePermissionError("Access to storage root denied")
            error.__cause__ = exc
            return StorageStatus(healthy=False, error=error)
        except OSError as exc:
            error = StorageUnavailableError(
                "Local storage root is unavailable"
            )
            error.__cause__ = exc
            return StorageStatus(healthy=False, error=error)
        return StorageStatus(healthy=True)

    def has_locator(self, locator: str) -> bool:
        """Check whether a regular file exists at a locator.

        Parameters
        ----------
        locator
            Relative locator or absolute path within the storage root.

        Returns
        -------
        bool
            ``False`` only when the recording is absent from an available
            storage root.

        Raises
        ------
        InvalidLocatorError
            If the locator escapes the root or contains a home alias.
        StorageUnavailableError
            If the root or backend is unavailable.
        StoragePermissionError
            If access to the recording is denied.
        """
        relative = self.resolve_locator(locator)
        try:
            return stat.S_ISREG((self.base_dir / relative).stat().st_mode)
        except FileNotFoundError:
            self._check_root()
            return False
        except PermissionError as exc:
            raise StoragePermissionError("Access to recording denied") from exc
        except OSError as exc:
            raise StorageUnavailableError("Storage lookup failed") from exc

    def list_locators(self) -> list[str]:
        """List supported audio files relative to the storage root.

        Returns
        -------
        list[str]
            Locators found recursively beneath the root.

        Raises
        ------
        StorageUnavailableError
            If the storage cannot be scanned.
        StoragePermissionError
            If access to a scanned directory is denied.
        """
        self._check_root()
        try:
            return [
                str(path)
                for path in files.get_audio_files_in_folder(
                    self.base_dir, relative=True
                )
                if self.resolve_locator(str(path)) == path
            ]
        except PermissionError as exc:
            raise StoragePermissionError("Access to storage denied") from exc
        except OSError as exc:
            raise StorageUnavailableError("Storage listing failed") from exc

    def open_recording(self, locator: str) -> BinaryIO:
        """Open encoded audio for reading and leave closing to the caller.

        Parameters
        ----------
        locator
            Relative locator or absolute path within the storage root.

        Returns
        -------
        BinaryIO
            Seekable binary reader for the encoded recording.

        Raises
        ------
        InvalidLocatorError
            If the locator escapes the root or uses a home alias.
        RecordingNotFoundError
            If the file is missing from an available storage root.
        StorageUnavailableError
            If the storage cannot be accessed.
        StoragePermissionError
            If reading the recording is denied.
        """
        relative = self.resolve_locator(locator)
        try:
            return (self.base_dir / relative).open("rb")
        except FileNotFoundError as exc:
            self._check_root()
            raise RecordingNotFoundError(
                storage=self, locator=locator, message="Recording not found"
            ) from exc
        except PermissionError as exc:
            raise StoragePermissionError("Access to recording denied") from exc
        except OSError as exc:
            raise StorageUnavailableError("Storage read failed") from exc

    def update_config(
        self, config: LocalDatasetStorageConfig | Mapping[str, object]
    ) -> Self:
        """Validate a full replacement and update the instance atomically.

        Parameters
        ----------
        config
            Local storage config model or a mapping of all its fields.

        Returns
        -------
        Self
            This storage instance with its new configuration.

        Raises
        ------
        StorageConfigurationError
            If the replacement fails schema validation or changes type.
        """
        replacement = validate_schema_input(config, LocalDatasetStorageConfig)
        new_root = replacement.base_dir.resolve()
        self._config, self._base_dir = replacement, new_root
        return self

    @classmethod
    def from_config(
        cls,
        config: LocalDatasetStorageConfig | Mapping[str, object],
        secrets: BaseModel | Mapping[str, object] | None = None,
    ) -> Self:
        """Create a local backend from a config model or mapping.

        Parameters
        ----------
        config
            Complete local storage configuration to validate.

        Returns
        -------
        Self
            Backend configured with the validated local root.

        Raises
        ------
        StorageConfigurationError
            If credentials are supplied to local storage.
        """
        if secrets is not None:
            raise StorageConfigurationError(
                "Local storage does not support secrets"
            )
        return cls(config=config)
