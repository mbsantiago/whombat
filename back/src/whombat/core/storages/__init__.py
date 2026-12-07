"""Dataset storage helpers and configuration types."""

from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageConfigurationError,
    StorageError,
    StoragePermissionError,
    StorageResolutionError,
    StorageUnavailableError,
)
from whombat.core.storages.filesystem import (
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
)
from whombat.core.storages.registry import (
    build_storage,
    build_storage_with_encrypted_secrets,
    get_dataset_storage_config_model,
    get_dataset_storage_type,
    register_dataset_storage_type,
    validate_storage_input,
)
from whombat.core.storages.resolver import resolve_storage
from whombat.core.storages.s3 import (
    S3DatasetStorage,
    S3DatasetStorageConfig,
    S3DatasetStorageSecrets,
)
from whombat.core.storages.types import DatasetStorage, StorageStatus


def register_built_in_dataset_storage_types() -> None:
    """Register the built-in dataset storage backends."""
    if not get_dataset_storage_config_model("local"):
        register_dataset_storage_type(
            LocalDatasetStorageConfig,
            LocalFilesystemStorage,
        )
    if not get_dataset_storage_config_model("s3"):
        register_dataset_storage_type(
            S3DatasetStorageConfig,
            S3DatasetStorage,
            S3DatasetStorageSecrets,
        )


register_built_in_dataset_storage_types()


__all__ = [
    "DatasetStorage",
    "InvalidLocatorError",
    "LocalDatasetStorageConfig",
    "LocalFilesystemStorage",
    "RecordingNotFoundError",
    "S3DatasetStorage",
    "S3DatasetStorageConfig",
    "S3DatasetStorageSecrets",
    "StorageConfigurationError",
    "StorageError",
    "StoragePermissionError",
    "StorageResolutionError",
    "StorageStatus",
    "StorageUnavailableError",
    "build_storage",
    "build_storage_with_encrypted_secrets",
    "get_dataset_storage_config_model",
    "get_dataset_storage_type",
    "register_built_in_dataset_storage_types",
    "register_dataset_storage_type",
    "validate_storage_input",
    "resolve_storage",
]
