"""Registry and factory helpers for dataset storage implementations."""

from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

__all__ = [
    "DatasetStorage",
    "create_dataset_storage",
    "StorageConfigModel",
    "get_dataset_storage_config_model",
    "get_dataset_storage_type",
    "register_dataset_storage_type",
]

StorageConfigModel = TypeVar("StorageConfigModel", bound=BaseModel)


class DatasetStorage(Protocol):
    """Protocol for dataset storage implementations."""

    config: BaseModel

    def resolve_path(self, locator: Path) -> Path:
        """Resolve a dataset recording locator into an absolute path."""
        ...

    def list_audio_files(self) -> list[Path]:
        """List all audio files available in this storage."""
        ...

    def get_recording_path(self, path: Path) -> Path:
        """Map an absolute storage path to the canonical recording path."""
        ...


class StorageRegistration(BaseModel):
    """Registered metadata for a dataset storage type."""

    config_model: type[BaseModel]
    storage_type: type


_DATASET_STORAGE_TYPE_REGISTRY: dict[str, StorageRegistration] = {}


def register_dataset_storage_type(
    storage_type: str,
    config_model: type[StorageConfigModel],
    storage_model: type,
) -> None:
    """Register the config and storage classes for a dataset storage type."""

    _DATASET_STORAGE_TYPE_REGISTRY[storage_type] = StorageRegistration(
        config_model=config_model,
        storage_type=storage_model,
    )


def get_dataset_storage_config_model(
    storage_type: str,
) -> type[BaseModel] | None:
    """Return the config model registered for a dataset storage type."""

    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(storage_type)
    if registration is None:
        return None
    return registration.config_model


def get_dataset_storage_type(
    storage_type: str,
) -> type | None:
    """Return the storage class registered for a dataset storage type."""

    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(storage_type)
    if registration is None:
        return None
    return registration.storage_type


def create_dataset_storage(
    storage_type: str, config: BaseModel
) -> DatasetStorage:
    """Instantiate a dataset storage from a storage type and config."""

    storage_model = get_dataset_storage_type(storage_type)
    if storage_model is None:
        raise ValueError(f"Unsupported storage type: {storage_type}")
    return storage_model(config)
