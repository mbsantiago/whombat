"""Caller-transaction-owned database deletion."""

from sqlalchemy import delete, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnExpressionArgument

from whombat.core.db.exceptions import DataIntegrityError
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
