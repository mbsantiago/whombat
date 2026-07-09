"""Local filesystem-backed dataset storage definitions."""

from pathlib import Path

from pydantic import BaseModel

from whombat.core import files
from whombat.core.storages.registry import register_dataset_storage_type

__all__ = [
    "LocalFilesystemStorage",
    "LocalDatasetStorageConfig",
]


class LocalDatasetStorageConfig(BaseModel):
    """Configuration for local dataset storage."""

    base_path: Path


class LocalFilesystemStorage:
    """Dataset storage implementation backed by a local filesystem path."""

    config: LocalDatasetStorageConfig

    def __init__(self, config: LocalDatasetStorageConfig):
        self.config = config

    def resolve_path(self, locator: Path) -> Path:
        """Resolve a dataset recording locator into an absolute filesystem path."""

        return self.config.base_path / locator

    def list_audio_files(self) -> list[Path]:
        """List audio files available in this storage relative to its base path."""

        return files.get_audio_files_in_folder(
            self.config.base_path, relative=False
        )

    def get_recording_path(self, path: Path) -> Path:
        """Map an absolute local storage path to the canonical recording path."""

        return path.relative_to(self.config.base_path)


register_dataset_storage_type(
    "local",
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
)
