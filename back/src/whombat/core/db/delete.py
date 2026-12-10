"""Caller-transaction-owned database deletion."""

from sqlalchemy import delete, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnExpressionArgument

from whombat.core.db.exceptions import DataIntegrityError
from whombat.core.db.getters import get_object
from whombat.core.db.types import DatabaseModel


async def delete_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
) -> bool:
    """Delete matching rows in one statement within the caller's transaction."""
    await session.flush()
    try:
        async with session.begin_nested():
            result = await session.execute(
                delete(model)
                .where(condition)
                .returning(*inspect(model).primary_key)
            )
            return result.first() is not None
    except IntegrityError as error:
        raise DataIntegrityError(
            f"Could not delete {model.__name__}"
        ) from error


async def delete_existing_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
) -> A:
    """Load and delete one object through the ORM, then return it.

    Unlike `delete_object`, this goes through the session, so relationship
    cascades run. The delete is flushed but never committed.

    Raises
    ------
    whombat.exceptions.NotFoundError
        If no object matches the condition.
    """
    obj = await get_object(session, model, condition)
    await session.delete(obj)
    await session.flush()
    return obj
