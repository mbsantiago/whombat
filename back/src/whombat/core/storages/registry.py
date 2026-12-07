"""Registry and factory helpers for dataset storage implementations."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Generic, Type

from pydantic import BaseModel

from whombat.core.encryption import decrypt
from whombat.core.storages.exceptions import StorageConfigurationError
from whombat.core.storages.types import DatasetStorage, StorageConfig
from whombat.core.validation import validate_schema_input

__all__ = [
    "build_storage",
    "build_storage_with_encrypted_secrets",
    "get_dataset_storage_config_model",
    "get_dataset_storage_type",
    "register_dataset_storage_type",
    "validate_storage_input",
]


@dataclass
class StorageRegistration(Generic[StorageConfig]):
    """Pair schemas with the backend that implements them."""

    config_model: type[StorageConfig]
    storage_type: type[DatasetStorage[StorageConfig]]
    secrets_model: type[BaseModel] | None = None


_DATASET_STORAGE_TYPE_REGISTRY: dict[str, StorageRegistration] = {}


def register_dataset_storage_type(
    config_model: Type[StorageConfig],
    storage_model: Type[DatasetStorage[StorageConfig]],
    secrets_model: type[BaseModel] | None = None,
) -> None:
    """Register a backend under its config model's storage type.

    Parameters
    ----------
    config_model
        Pydantic schema containing a default ``storage_type`` field.
    storage_model
        Backend class accepting that schema.

    Raises
    ------
    StorageConfigurationError
        If the config schema has no storage type key.
    """
    field = config_model.model_fields.get("storage_type")
    storage_type = field.default if field is not None else None
    if not isinstance(storage_type, str) or not storage_type:
        raise StorageConfigurationError(
            "Storage config model must define a storage_type field"
        )
    _DATASET_STORAGE_TYPE_REGISTRY[storage_type] = StorageRegistration(
        config_model=config_model,
        storage_type=storage_model,
        secrets_model=secrets_model,
    )


def validate_storage_input(
    config: Mapping[str, object],
    secrets: Mapping[str, object] | None = None,
) -> tuple[BaseModel, BaseModel | None]:
    """Validate a config and optional credentials using registered schemas."""
    storage_type = config.get("storage_type")
    if not isinstance(storage_type, str) or not storage_type:
        raise StorageConfigurationError("Storage config needs storage_type")

    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(storage_type)
    if registration is None:
        raise StorageConfigurationError("Unknown storage type")

    if "schema_version" not in config:
        raise StorageConfigurationError("Storage config needs schema_version")

    validated_config = validate_schema_input(config, registration.config_model)
    if secrets is None:
        return validated_config, None

    if registration.secrets_model is None:
        raise StorageConfigurationError(
            f"Storage backend {storage_type} does not support secrets"
        )

    try:
        validated_secrets = validate_schema_input(
            secrets, registration.secrets_model
        )
    except StorageConfigurationError:
        raise StorageConfigurationError(
            "Invalid storage credentials"
        ) from None

    return validated_config, validated_secrets


def get_dataset_storage_config_model(
    storage_type: str,
) -> type[BaseModel] | None:
    """Look up the Pydantic config schema registered for a storage type."""
    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(storage_type)
    if registration is None:
        return None
    return registration.config_model


def get_dataset_storage_type(storage_type: str) -> type[DatasetStorage] | None:
    """Look up the backend class registered for a storage type."""
    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(storage_type)
    if registration is None:
        return None
    return registration.storage_type


def _deserialize_encrypted_secrets(ciphertext: str) -> dict[str, object]:
    try:
        secrets = json.loads(decrypt(ciphertext).decode("utf-8"))
    except (ValueError, TypeError, UnicodeDecodeError):
        raise StorageConfigurationError(
            "Stored dataset storage secrets are invalid"
        ) from None
    if not isinstance(secrets, dict):
        raise StorageConfigurationError(
            "Stored dataset storage secrets are invalid"
        )
    return secrets


def build_storage(
    config: BaseModel | Mapping[str, object],
    secrets: BaseModel | Mapping[str, object] | None = None,
) -> DatasetStorage:
    """Construct a backend from a complete versioned configuration.

    Parameters
    ----------
    config
        Pydantic config model or mapping containing ``storage_type`` and
        ``schema_version``. The registry validates it with the backend schema.
    secrets
        Optional separately validated credentials passed to the backend.

    Returns
    -------
    DatasetStorage
        Backend instance configured for the requested storage type.

    Raises
    ------
    StorageConfigurationError
        If the type is unknown, fields are missing, or validation fails.
    """
    if isinstance(config, BaseModel):
        data = config.model_dump()
    elif isinstance(config, Mapping):
        data = dict(config)
    else:
        raise StorageConfigurationError("Expected a config object or mapping")

    declared_type = data.get("storage_type")
    if not isinstance(declared_type, str) or not declared_type:
        raise StorageConfigurationError("Storage config needs storage_type")

    registration = _DATASET_STORAGE_TYPE_REGISTRY.get(declared_type)
    if registration is None:
        raise StorageConfigurationError(
            f"Unknown storage_type: {declared_type}"
        )

    if "schema_version" not in data:
        raise StorageConfigurationError("Storage config needs schema_version")

    validated, validated_secrets = validate_storage_input(
        data,
        dict(secrets) if isinstance(secrets, BaseModel) else secrets,
    )
    return registration.storage_type.from_config(
        validated, secrets=validated_secrets
    )


def build_storage_with_encrypted_secrets(
    config: BaseModel | Mapping[str, object],
    encrypted_secrets: str | None,
) -> DatasetStorage:
    """Construct a backend using credentials encrypted for storage.

    Parameters
    ----------
    config
        Backend configuration containing ``storage_type`` and
        ``schema_version``.
    encrypted_secrets
        Optional Fernet-encrypted JSON credentials from a stored dataset
        storage row.

    Returns
    -------
    DatasetStorage
        Backend instance configured for the requested storage type.

    Raises
    ------
    StorageConfigurationError
        If the type is unknown, fields are missing, or stored credentials are
        invalid.
    """
    secrets = (
        _deserialize_encrypted_secrets(encrypted_secrets)
        if encrypted_secrets is not None
        else None
    )
    return build_storage(config, secrets=secrets)
