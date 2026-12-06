from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, BinaryIO, Generic, Protocol, Self, TypeVar

from pydantic import BaseModel

if TYPE_CHECKING:
    from whombat.core.storages.exceptions import StorageError

__all__ = ["DatasetStorage", "StorageStatus"]


StorageConfig = TypeVar("StorageConfig", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class StorageStatus:
    """Point-in-time diagnostic for a storage backend.

    Attributes
    ----------
    healthy
        Whether the backend was accessible during the check.
    error
        Storage failure observed during the check, if any.
    """

    healthy: bool
    error: StorageError | None = None


class DatasetStorage(Generic[StorageConfig], Protocol):
    """Contract implemented by dataset-specific storage backends.

    A backend validates its own Pydantic config, addresses objects with
    string locators in the format it supports, and opens encoded audio as a
    seekable binary reader.
    """

    @property
    def config(self) -> StorageConfig:
        """Return the validated configuration for this instance."""
        ...

    def update_config(
        self, config: StorageConfig | Mapping[str, object]
    ) -> Self:
        """Validate and apply a complete replacement configuration."""
        ...

    def list_locators(self) -> list[str]:
        """Discover supported audio objects without registering them."""
        ...

    def normalize_locator(self, locator: str) -> str:
        """Validate and return the backend's standard locator for a file.

        Whombat saves this string and uses it to look up the file later.
        """
        ...

    def has_locator(self, locator: str) -> bool:
        """Return false only when an object is absent; raise other errors."""
        ...

    def check_status(self) -> StorageStatus:
        """Return a diagnostic snapshot of the backend's read access."""
        ...

    def open_recording(self, locator: str) -> BinaryIO:
        """Return a seekable reader that the caller closes."""
        ...

    @classmethod
    def from_config(
        cls,
        config: StorageConfig | Mapping[str, object],
        secrets: BaseModel | Mapping[str, object] | None = None,
    ) -> Self:
        """Construct a backend from its complete configuration."""
        ...
