from dataclasses import MISSING, fields
from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import MappedAsDataclass
from sqlalchemy.sql import ColumnExpressionArgument

A = TypeVar("A", bound=MappedAsDataclass)


def _get_defaults(model: type[A]):
    """Get the default values from a model.

    Parameters
    ----------
    model : type[A]
        The model to get the defaults from.

    Returns
    -------
    dict
        The defaults.
    """
    defaults = {}
    default_factories = {}

    for field in fields(model):
        if field.default is not MISSING:
            defaults[field.name] = field.default

        elif (
            field.default_factory is not MISSING
            and field.default_factory is not list
        ):
            default_factories[field.name] = field.default_factory

    return defaults, default_factories


def _add_defaults(
    data: dict,
    defaults: dict,
    default_factories: dict,
) -> dict:
    """Add default values to a dict.

    Parameters
    ----------
    data : dict
        The dict to add the defaults to.
    model : type[A]
        The model to get the defaults from.

    Returns
    -------
    dict
        The dict with the defaults added.
    """
    for key, value in defaults.items():
        if key not in data:
            data[key] = value

    for key, value in default_factories.items():
        if key not in data:
            data[key] = value()
    return data


def get_values(
    data: BaseModel | dict,
) -> dict[str, Any]:
    """Get the values of a model.

    Parameters
    ----------
    data : BaseModel
        The Pydantic object to get the values from.

    Returns
    -------
    dict[str, Any]
        The values.
    """
    values = dict(data)

    if isinstance(data, BaseModel):
        for key in data.model_computed_fields:
            values[key] = getattr(data, key)

    return values


def get_sort_by_col_from_str(
    model: type[A],
    sort_by: str,
) -> ColumnExpressionArgument:
    """Get a column from a model by name.

    Parameters
    ----------
    model
        The model to get the column from.
    sort_by
        The name of the column. If a "-" is prepended, the column will be
        sorted in descending order.

    Returns
    -------
    ColumnExpressionArgument
        The column.
    """
    descending = sort_by.startswith("-")

    if descending:
        sort_by = sort_by[1:]

    col = getattr(model, sort_by)

    if not col:
        raise ValueError(
            f"The model {model.__name__} does not have a column named"
            f" {sort_by}"
        )

    if descending:
        col = col.desc()

    return col
