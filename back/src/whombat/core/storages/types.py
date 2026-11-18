from collections.abc import Mapping
from pathlib import Path
from typing import BinaryIO, Generic, Protocol, Self, TypeVar

from pydantic import BaseModel

__all__ = ["DatasetStorage"]


StorageConfig = TypeVar("StorageConfig", bound=BaseModel)


class DatasetStorage(Generic[StorageConfig], Protocol):
    """Contract implemented by dataset-specific storage backends.

    A backend validates its own Pydantic config, addresses objects with
    storage-relative locators, and opens encoded audio as a seekable binary
    reader. It owns neither database sessions nor recording identities.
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

    def has_locator(self, locator: str) -> bool:
        """Return false only when an object is absent; raise other errors."""
        ...

    def open_recording(self, locator: str) -> BinaryIO:
        """Return a seekable reader that the caller closes."""
        ...

    def resolve_path(self, locator: Path) -> Path:
        """Return a path for legacy path-based callers.

        TODO: Remove this adapter after callers move to storage readers.
        """
        ...

    @classmethod
    def from_config(cls, config: StorageConfig | Mapping[str, object]) -> Self:
        """Construct a backend from its complete configuration."""
        ...
