"""Dataset storage helpers and configuration types."""

from whombat.core.storages.filesystem import (
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
)
from whombat.core.storages.registry import (
    build_storage,
    get_dataset_storage_config_model,
    get_dataset_storage_type,
    register_dataset_storage_type,
)
from whombat.core.storages.types import DatasetStorage, StorageStatus


def register_built_in_dataset_storage_types() -> None:
    """Register the built-in dataset storage backends."""
    if not get_dataset_storage_config_model("local"):
        register_dataset_storage_type(
            LocalDatasetStorageConfig,
            LocalFilesystemStorage,
        )


register_built_in_dataset_storage_types()


__all__ = [
    "DatasetStorage",
    "StorageStatus",
    "build_storage",
    "get_dataset_storage_config_model",
    "get_dataset_storage_type",
    "LocalFilesystemStorage",
    "LocalDatasetStorageConfig",
    "register_dataset_storage_type",
    "register_built_in_dataset_storage_types",
]
