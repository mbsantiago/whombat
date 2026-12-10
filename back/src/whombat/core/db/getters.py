import json
from itertools import batched
from typing import Any, Sequence, TypeVar

from sqlalchemy import Result, Select, any_, cast, func, inspect, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import (
    DeclarativeBase,
    InstrumentedAttribute,
)
from sqlalchemy.sql import ColumnExpressionArgument
from sqlalchemy.sql.base import ExecutableOption
from sqlalchemy.sql.elements import Tuple
from sqlalchemy.sql.expression import ColumnElement

from whombat import exceptions
from whombat.core.db.types import DatabaseModel
from whombat.core.db.utils import get_sort_by_col_from_str
from whombat.filters.base import Filter

__all__ = [
    "find_object",
    "get_object",
    "get_objects",
    "get_objects_by_keys_batched",
    "get_objects_from_query",
    "get_count",
    "select_batched",
]


A = TypeVar("A", bound=DatabaseModel)


async def get_count(
    session: AsyncSession,
    model: type[DeclarativeBase],
    q: Select,
) -> int:
    """Get the count of a query.

    Modified from https://gist.github.com/hest/8798884.
    """
    pk = inspect(model).primary_key[0]
    count_q = q.with_only_columns(func.count(pk)).order_by(None)
    result = await session.execute(count_q)
    count = result.scalar()

    if count is None:
        return 0

    return count


async def get_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    condition: ColumnExpressionArgument,
) -> A:
    """Get an object by some condition.

    Parameters
    ----------
    session : AsyncSession
        The database session.
    model : type[A]
        The model to query.
    condition : ColumnExpressionArgument
        The condition to use.

    Returns
    -------
    A
        The object.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    query = select(model).where(condition)
    result = await session.execute(query)
    obj = result.unique().scalar_one_or_none()

    if obj is None:
        raise exceptions.NotFoundError(
            f"A {model.__name__} with the specified condition was not found"
            f" ({condition})"
        )

    return obj


async def get_objects_from_query(
    session: AsyncSession,
    model: type[A],
    query: Select,
    *,
    limit: int | None = 1000,
    offset: int | None = 0,
    options: Sequence[ExecutableOption] | None = None,
    filters: Sequence[Filter | ColumnExpressionArgument] | None = None,
    sort_by: (
        ColumnExpressionArgument
        | str
        | Sequence[ColumnExpressionArgument]
        | None
    ) = None,
    group_by: ColumnExpressionArgument | None = None,
) -> tuple[Result[Any], int]:
    """Get a list of objects from a query.

    Parameters
    ----------
    session
        The database session to use.
    query
        The query to use to get the objects.
    model
        The model to query.
    limit
        The maximum number of objects to return, by default 1000
    offset
        The offset to use, by default 0
    filters
        A list of filters to apply, by default None
    sort_by
        The column to sort by, by default None. A sequence of column
        expressions sorts by each one in turn.

    Returns
    -------
    list[A]
        The objects.
    count : int
        The total number of objects. This is the number of objects that would
        have been returned if no limit or offset was applied.
    """
    for filter_ in filters or []:
        if isinstance(filter_, Filter):
            query = filter_.filter(query)
        else:
            query = query.where(filter_)

    if options is not None:
        for option in options:
            query = query.options(option)

    if group_by is not None:
        query = query.group_by(group_by)

    count = await get_count(session, model, query)

    if sort_by is not None:
        if isinstance(sort_by, str):
            sort_by = get_sort_by_col_from_str(model, sort_by)
        if isinstance(sort_by, Sequence):
            query = query.order_by(*sort_by)
        else:
            query = query.order_by(sort_by)

    if limit is not None and limit >= 0:
        query = query.limit(limit)

    if offset is not None:
        query = query.offset(offset)

    result = await session.execute(query)
    return result, count


async def get_objects(
    session: AsyncSession,
    model: type[A],
    *,
    limit: int | None = 1000,
    offset: int | None = 0,
    filters: Sequence[Filter | ColumnExpressionArgument] | None = None,
    options: Sequence[ExecutableOption] | None = None,
    sort_by: (
        ColumnExpressionArgument
        | str
        | Sequence[ColumnExpressionArgument]
        | None
    ) = None,
) -> tuple[Sequence[A], int]:
    """Get all objects.

    Parameters
    ----------
    session
        The database session to use.
    model
        The model to query.
    limit
        The maximum number of objects to return, by default 1000
    offset
        The offset to use, by default 0
    filters
        A list of filters to apply, by default None
    sort_by
        The column to sort by, by default None. A sequence of column
        expressions sorts by each one in turn.

    Returns
    -------
    list[A]
        The objects.
    count : int
        The total number of objects. This is the number of objects that would
        have been returned if no limit or offset was applied.
    """
    query = select(model)
    result, count = await get_objects_from_query(
        session,
        model,
        query,
        options=options,
        limit=limit,
        offset=offset,
        filters=filters,
        sort_by=sort_by,
    )
    return result.unique().scalars().all(), count


async def get_objects_by_keys_batched(
    session: AsyncSession,
    model: type[A],
    key_column: ColumnElement | InstrumentedAttribute,
    keys: Sequence[Any],
    batch_size: int = 2000,
) -> list[A]:
    created = []
    dialect_name = session.get_bind().dialect.name
    composite = isinstance(key_column, Tuple)
    if composite and dialect_name == "sqlite":
        batch_size = min(batch_size, max(1, 900 // len(key_column.clauses)))

    for batch in batched(keys, n=batch_size):
        if composite:
            query = select(model).where(key_column.in_(batch))
        elif dialect_name == "sqlite":
            json_keys = func.json_each(
                json.dumps(batch, default=str)
            ).table_valued("value")
            query = select(model).where(
                key_column.in_(select(json_keys.c.value))
            )
        elif dialect_name == "postgresql":
            query = select(model).where(
                key_column == any_(cast(list(batch), ARRAY(key_column.type)))
            )
        else:
            query = select(model).where(key_column.in_(batch))

        result = await session.execute(query)
        created.extend(result.unique().scalars().all())
    return created


async def find_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    filters: Sequence[Filter | ColumnExpressionArgument],
) -> A:
    """Find an object by some filters.

    Raises
    ------
    exceptions.NotFoundError
        If the object was not found.
    """
    query = select(model)
    for filter_ in filters or []:
        if isinstance(filter_, Filter):
            query = filter_.filter(query)
        else:
            query = query.where(filter_)

    result = await session.execute(query)
    obj = result.unique().scalar_one_or_none()

    if obj is None:
        raise exceptions.NotFoundError(
            f"A {model.__name__} with the specified condition was not found"
        )

    return obj


async def select_batched(
    session: AsyncSession,
    statement: Select,
    values: Sequence,
    parameter: str = "values",
    batch_size: int = 200,
) -> list[Any]:
    """Run a statement once per batch of values and collect all rows."""
    rows = []
    for batch in batched(values, n=batch_size):
        results = await session.execute(statement, {parameter: batch})
        rows.extend(results.all())
    return rows
