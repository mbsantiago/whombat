"""Validation shared by storage factories and configuration updates."""

from collections.abc import Mapping
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from whombat.core.storages.exceptions import StorageConfigurationError

ConfigT = TypeVar("ConfigT", bound=BaseModel)


def validate_schema_input(
    data: BaseModel | Mapping[str, object], schema: type[ConfigT]
) -> ConfigT:
    """Validate a complete storage config, including existing Pydantic objects.

    Parameters
    ----------
    data
        A config model or a mapping of its persisted fields. Model instances
        are serialized first so unchecked ``model_construct`` and
        ``model_copy(update=...)`` values undergo schema validation.
    schema
        Backend-specific Pydantic configuration class.

    Returns
    -------
    ConfigT
        A newly validated configuration instance.

    Raises
    ------
    StorageConfigurationError
        If the input type or any config value is invalid.
    """
    if isinstance(data, BaseModel):
        values = data.model_dump()
    elif isinstance(data, Mapping):
        values = dict(data)
    else:
        raise StorageConfigurationError("Expected a config object or mapping")
    try:
        return schema.model_validate(values)
    except ValidationError as exc:
        raise StorageConfigurationError(
            "Invalid storage configuration"
        ) from exc
