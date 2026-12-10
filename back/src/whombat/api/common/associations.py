"""Helpers that attach notes, tags and features to API objects.

These depend on the naming of specific association models, so they live in the
API layer rather than in `whombat.core.db`. Like all database helpers they
flush but never commit.
"""

import re
from typing import TypeVar

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnExpressionArgument

from whombat import models
from whombat.core.db.getters import get_object

__all__ = [
    "add_feature_to_object",
    "add_note_to_object",
    "add_tag_to_object",
    "remove_feature_from_object",
    "remove_note_from_object",
    "remove_tag_from_object",
    "update_feature_on_object",
]

A = TypeVar("A", bound=models.Base)

pattern = re.compile(r"(?<!^)(?=[A-Z])")


def _to_snake_case(name: str) -> str:
    """Convert a CamelCase model name to snake case."""
    return pattern.sub("_", name).lower()


async def add_note_to_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    note_id: int,
) -> A:
    """Add a note to an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    note_id : int
        The id of the note to add.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    if any(note.id == note_id for note in obj.notes):  # type: ignore
        return obj

    note = await get_object(session, models.Note, models.Note.id == note_id)

    # NOTE: This is a bit hacky. Here we assume that the note
    # association models and the relation fields are named in a
    # certain way. This is not ideal, but it works for now.
    name = _to_snake_case(model.__name__)
    foreign_key = f"{name}_id"
    relation_field_name = f"{name}_notes"
    association_model_name = f"{model.__name__}Note"

    # Get the association model
    association_model = getattr(models, association_model_name)

    object_tag = association_model(
        **{
            "note_id": note.id,
            foreign_key: obj.id,  # type: ignore
        }
    )
    getattr(obj, relation_field_name).append(object_tag)
    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj


async def add_tag_to_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    tag_id: int,
) -> A:
    """Add a tag to an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    tag_id : int
        The id of the tag to add.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    # If the tag is already present, do nothing and return the object
    if any(tag.id == tag_id for tag in obj.tags):  # type: ignore
        return obj

    # Check if the tag exists
    tag = await get_object(session, models.Tag, models.Tag.id == tag_id)

    # NOTE: This is a bit hacky. Here we assume that the tag association models
    # and the relation fields are named in a certain way. This is not ideal,
    # but it works for now.
    name = _to_snake_case(model.__name__)
    foreign_key = f"{name}_id"
    relation_field_name = f"{name}_tags"
    association_model_name = f"{model.__name__}Tag"

    # Get the association model
    association_model = getattr(models, association_model_name)
    data = {
        "tag_id": tag.id,
        foreign_key: obj.id,  # type: ignore
    }
    object_tag = association_model(**data)
    getattr(obj, relation_field_name).append(object_tag)
    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj


async def add_feature_to_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    feature_name_id: int,
    value: float,
) -> A:
    """Add a feature to an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    feature_name_id : int
        The id of the feature name to add.

    value : float
        The value of the feature to add.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    if any(
        feature.feature_name_id == feature_name_id
        for feature in obj.features  # type: ignore
    ):
        return obj

    feature_name = await get_object(
        session,
        models.FeatureName,
        models.FeatureName.id == feature_name_id,
    )

    name = _to_snake_case(model.__name__)
    feature_model_name = f"{model.__name__}Feature"
    foreign_key = f"{name}_id"
    association_model = getattr(models, feature_model_name)

    feature = association_model(
        **{
            foreign_key: obj.id,  # type: ignore
            "feature_name_id": feature_name.id,
            "value": value,
        }
    )
    obj.features.append(feature)  # type: ignore
    await session.flush()
    await session.refresh(obj)
    return obj


async def update_feature_on_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    feature_name_id: int,
    value: float,
) -> A:
    """Update a feature on an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    feature_name_id : int
        The id of the feature name to update.

    value : float
        The value of the feature to update.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    feature = next(
        (
            feature
            for feature in obj.features  # type: ignore
            if feature.feature_name_id == feature_name_id
        ),
        None,
    )

    if feature is None:
        return await add_feature_to_object(
            session, model, condition, feature_name_id, value
        )

    feature.value = value

    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj


async def remove_tag_from_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    tag_id: int,
) -> A:
    """Remove a tag from an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    tag_id : int
        The id of the tag to remove.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    name = _to_snake_case(model.__name__)
    relation_field_name = f"{name}_tags"

    tag = next(
        (
            tag
            for tag in getattr(obj, relation_field_name)
            if tag.tag.id == tag_id
        ),
        None,
    )

    if tag is None:
        return obj

    getattr(obj, relation_field_name).remove(tag)
    await session.flush()
    await session.refresh(obj)
    return obj


async def remove_note_from_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    note_id: int,
) -> A:
    """Remove a note from an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    note_id : int
        The id of the note to remove.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    name = _to_snake_case(model.__name__)
    relation_field = f"{name}_notes"

    note = next(
        (
            note
            for note in getattr(obj, relation_field)
            if note.note.id == note_id
        ),
        None,
    )

    if note is None:
        return obj

    getattr(obj, relation_field).remove(note)
    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj


async def remove_feature_from_object(
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    feature_name_id: int,
) -> A:
    """Remove a feature from an object.

    Parameters
    ----------
    session : AsyncSession
        The database session to use.

    model : type[A]
        The model of the object to update.

    condition : ColumnExpressionArgument
        The condition to use.

    feature_name_id : int
        The id of the feature name to remove.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    obj = await get_object(session, model, condition)

    feature = next(
        (
            feature
            for feature in obj.features  # type: ignore
            if feature.feature_name_id == feature_name_id
        ),
        None,
    )

    if feature is None:
        return obj

    obj.features.remove(feature)  # type: ignore
    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj
