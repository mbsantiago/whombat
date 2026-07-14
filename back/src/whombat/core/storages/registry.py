"""Registry and factory helpers for dataset storage implementations."""

from dataclasses import dataclass
from pathlib import Path
from typing import Generic, Protocol, Self, Type, TypeVar

from pydantic import BaseModel

__all__ = [
    "DatasetStorage",
    "instantiate_dataset_storage",
    "StorageConfigModel",
    "get_dataset_storage_config_model",
    "get_dataset_storage_type",
    "register_dataset_storage_type",
]

StorageConfigModel = TypeVar("StorageConfigModel", bound=BaseModel)


class DatasetStorage(Generic[StorageConfigModel], Protocol):
    """Protocol for dataset storage implementations."""

    def resolve_path(self, locator: Path) -> Path:
        """Resolve a dataset recording locator into an absolute path."""
        ...

    def list_audio_files(self) -> list[Path]:
        """List all audio files available in this storage."""
        ...

    def get_recording_path(self, path: Path) -> Path:
        """Map an absolute storage path to the canonical recording path."""
        ...

    @classmethod
    def from_config(cls, config: StorageConfigModel) -> Self:
        """Instantiate a dataset storage from a config."""
        ...


@dataclass
class StorageRegistration(Generic[StorageConfigModel]):
    """Registered metadata for a dataset storage type."""

    config_model: type[StorageConfigModel]
    storage_type: type[DatasetStorage[StorageConfigModel]]


_DATASET_STORAGE_TYPE_REGISTRY: dict[str, StorageRegistration] = {}


def register_dataset_storage_type(
    storage_type: str,
    config_model: Type[StorageConfigModel],
    storage_model: Type[DatasetStorage[StorageConfigModel]],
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
) -> type[DatasetStorage] | None:
    """Return the storage class registered for a dataset storage type."""
    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(storage_type)
    if registration is None:
        return None
    return registration.storage_type


def instantiate_dataset_storage(
    storage_type: str, config: BaseModel
) -> DatasetStorage:
    """Instantiate a dataset storage from a storage type and config."""
    storage_model = get_dataset_storage_type(storage_type)

    if storage_model is None:
        raise ValueError(f"Unsupported storage type: {storage_type}")

    return storage_model.from_config(config)
