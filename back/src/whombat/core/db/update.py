"""Caller-transaction-owned database updates."""

from typing import Any

from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnExpressionArgument

from whombat.core.db.exceptions import DuplicateObjectError
from whombat.core.db.getters import get_object
from whombat.core.db.types import DatabaseModel

__all__ = ["update_object"]


async def update_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
    data: BaseModel | None = None,
    **kwargs: Any,
) -> A:
    """Update an object based on some condition.

    The write is flushed inside a savepoint. A constraint violation rolls back
    only that savepoint, so earlier uncommitted work in the caller's
    transaction is kept. Committing is left to the caller.

    Parameters
    ----------
    session
        The database session to use.
    model
        The model of the object to update.
    condition
        The condition that selects the object.
    data
        The data to use for the update. Only the fields that were set are
        applied.
    **kwargs
        Extra values to set. They take precedence over `data`.

    Returns
    -------
    A
        The updated object.

    Raises
    ------
    whombat.exceptions.NotFoundError
        If the object was not found.
    DuplicateObjectError
        If the update violates a constraint, most likely a unique one.
    """
    obj = await get_object(session, model, condition)

    update_with: dict[str, Any] = {}
    if data is not None:
        update_with.update(
            {key: getattr(data, key) for key in data.model_fields_set}
        )
    update_with.update(kwargs)

    try:
        async with session.begin_nested():
            for key, value in update_with.items():
                setattr(obj, key, value)
            await session.flush()
    except IntegrityError as error:
        raise DuplicateObjectError(
            f"A {model.__name__} could not be updated due to a duplicate"
            " object error. This is likely due to a unique constraint"
            f" violation. Data: {data}"
        ) from error

    await session.refresh(obj)
    return obj
