from collections.abc import Callable
from itertools import batched
from typing import Any, Sequence

from pydantic import BaseModel
from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import Tuple
from sqlalchemy.sql.expression import ColumnElement

from whombat.core.common import remove_duplicates
from whombat.core.db.exceptions import DuplicateObjectError
from whombat.core.db.getters import get_object, get_objects_by_keys_batched
from whombat.core.db.types import CreateOutcome, DatabaseModel
from whombat.core.db.utils import _add_defaults, _get_defaults, get_values


async def create_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    data: BaseModel | dict | None = None,
    **kwargs: Any,
) -> A:
    """Create one object and flush it within the caller's transaction.

    The insert runs inside a savepoint. A constraint violation rolls back only
    that savepoint, so earlier uncommitted work in the session is kept.
    Committing is left to the caller.

    Raises
    ------
    DuplicateObjectError
        If the insert violates a constraint, most likely a unique one.
    """
    args: dict[str, Any] = {}
    if data is not None:
        args.update(get_values(data))
    args.update(kwargs)

    obj = model(**args)
    try:
        async with session.begin_nested():
            session.add(obj)
            await session.flush()
    except IntegrityError as error:
        raise DuplicateObjectError(
            f"A {model.__name__} could not be created due to a duplicate"
            " object error. This is likely due to a unique constraint"
            f" violation. Data: {data} {kwargs}"
        ) from error

    await session.refresh(obj)
    return obj


async def create_objects[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    data: Sequence[BaseModel] | Sequence[dict],
) -> None:
    """Insert many rows with one statement.

    Duplicates are not checked and the created objects are not returned. Use
    `create_objects_without_duplicates` for that. Nothing is committed.
    """
    defaults, factories = _get_defaults(model)
    values = [
        _add_defaults(get_values(obj), defaults, factories) for obj in data
    ]
    await session.execute(insert(model).values(values))


async def insert_batched[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    values: Sequence,
    batch_size: int = 200,
) -> None:
    """Insert rows in batches, one statement per batch."""
    for batch in batched(values, n=batch_size):
        await session.execute(insert(model).values(batch))


async def get_or_create_object[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    value: dict,
    key: Any,
    key_column: ColumnElement | InstrumentedAttribute,
) -> CreateOutcome[A]:
    defaults, factories = _get_defaults(model)
    value = _add_defaults(get_values(value), defaults, factories)
    dialect = session.get_bind().dialect.name
    index_elements = (
        list(key_column.clauses)
        if isinstance(key_column, Tuple)
        else [key_column]
    )
    if dialect == "postgresql":
        stmt = (
            pg_insert(model)
            .values(value)
            .on_conflict_do_nothing(index_elements=index_elements)
            .returning(model)
        )
    elif dialect == "sqlite":
        stmt = (
            sqlite_insert(model)
            .values(value)
            .on_conflict_do_nothing(index_elements=index_elements)
            .returning(model)
        )
    else:
        stmt = insert(model).values(value).returning(model)

    try:
        async with session.begin_nested():
            created = await session.scalar(stmt)
    except IntegrityError as error:
        return CreateOutcome(
            key=key,
            status="failed",
            values=value,
            error=error,
        )

    if created is not None:
        return CreateOutcome(
            key=key,
            obj=created,
            status="created",
            values=value,
        )

    try:
        matched = await get_object(session, model, key_column == key)
        return CreateOutcome(
            key=key,
            obj=matched,
            status="existing",
            values=value,
        )
    except Exception as error:
        return CreateOutcome(
            key=key,
            status="failed",
            values=value,
            error=error,
        )


async def get_or_create_objects[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    values: Sequence[dict],
    key: Callable[[dict], Any],
    key_column: ColumnElement | InstrumentedAttribute,
) -> list[CreateOutcome[A]]:
    """Insert a batch and match returned objects to their input keys."""
    if not values:
        return []

    dialect = session.get_bind().dialect.name
    index_elements = (
        list(key_column.clauses)
        if isinstance(key_column, Tuple)
        else [key_column]
    )
    if dialect == "postgresql":
        stmt = pg_insert(model).on_conflict_do_nothing(
            index_elements=index_elements
        )
    elif dialect == "sqlite":
        stmt = sqlite_insert(model).on_conflict_do_nothing(
            index_elements=index_elements
        )
    else:
        stmt = insert(model)

    results: list[CreateOutcome[A]] = []
    try:
        async with session.begin_nested():
            result = await session.scalars(stmt.returning(model), values)
    except IntegrityError:
        if len(values) == 1:
            value = values[0]
            return [
                await get_or_create_object(
                    session, model, value, key(value), key_column
                )
            ]
        midpoint = len(values) // 2
        first = await get_or_create_objects(
            session, model, values[:midpoint], key, key_column
        )
        second = await get_or_create_objects(
            session, model, values[midpoint:], key, key_column
        )
        return [*first, *second]
    else:
        created = {
            key(dict(obj.__dict__)): obj for obj in result.unique().all()
        }
        skipped_keys = {key(value) for value in values} - created.keys()
        existing = {
            key(dict(obj.__dict__)): obj
            for obj in await get_objects_by_keys_batched(
                session, model, key_column, list(skipped_keys)
            )
        }
        seen = set()
        for value in values:
            item_key = key(value)
            if item_key in created:
                obj = created[item_key]
                status = "existing" if item_key in seen else "created"
                error = None
            elif item_key in existing:
                obj = existing[item_key]
                status = "existing"
                error = None
            else:
                obj = None
                status = "failed"
                error = LookupError(
                    f"No row found for key {item_key!r} after insert"
                )
            results.append(
                CreateOutcome(
                    key=item_key,
                    obj=obj,
                    status=status,
                    values=value,
                    error=error,
                )
            )
            seen.add(item_key)

    return results


async def create_objects_without_duplicates[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    data: Sequence[dict],
    key: Callable[[dict], Any],
    key_column: ColumnElement | InstrumentedAttribute,
    *,
    rows_batch: int = 1000,
) -> list[CreateOutcome[A]]:
    """Bulk-insert unique keys, falling back to isolated writes on failure.

    Each outcome carries its input key and values for matching.
    """
    if rows_batch < 1:
        raise ValueError("rows_batch must be positive")

    unique = {}
    for value in data:
        item_key = key(value)
        unique.setdefault(item_key, value)

    keys = list(unique)
    found = await get_objects_by_keys_batched(session, model, key_column, keys)

    existing = {key(dict(obj.__dict__)): obj for obj in found}
    missing = [
        (item_key, unique[item_key])
        for item_key in keys
        if item_key not in existing
    ]

    inserted: list[CreateOutcome[A]] = []

    defaults, factories = _get_defaults(model)

    missing_values = [
        _add_defaults(get_values(value), defaults, factories)
        for _, value in missing
    ]

    for values in batched(missing_values, n=rows_batch):
        inserted.extend(
            await get_or_create_objects(
                session,
                model,
                values,
                key,
                key_column,
            )
        )

    resolved = {outcome.key: outcome for outcome in inserted}
    resolved.update(
        {
            item_key: CreateOutcome(
                key=item_key,
                obj=obj,
                status="existing",
                values=unique[item_key],
            )
            for item_key, obj in existing.items()
        }
    )

    outcomes: list[CreateOutcome[A]] = []
    seen = set()
    for value in data:
        item_key = key(value)
        outcome = resolved[item_key]
        status = outcome.status
        if item_key in seen:
            status = "duplicate"
        seen.add(item_key)
        outcomes.append(
            CreateOutcome(
                key=item_key,
                obj=outcome.obj,
                status=status,
                values=value,
                error=outcome.error,
            )
        )

    return outcomes


async def create_missing_objects[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    data: Sequence[dict],
    key: Callable[[dict], Any],
    key_column: ColumnElement | InstrumentedAttribute,
    *,
    return_all: bool = False,
    rows_batch: int = 200,
) -> list[A]:
    """Insert the rows whose key is not in the database yet.

    Existing keys are found with a select first, so unlike
    `create_objects_without_duplicates` this does not need a unique constraint
    on the key columns. Repeated keys in `data` are created once. Rows are
    flushed but never committed. Concurrent writers can still race between the
    select and the insert; use `create_objects_without_duplicates` where the
    key is backed by a unique constraint and that matters.

    Parameters
    ----------
    key
        Returns the identity of a row. Rows sharing a key are created once.
    key_column
        Column, or tuple of columns, that the key maps onto.
    return_all
        Return the existing objects as well as the created ones.

    Returns
    -------
    list[A]
        The created objects, or all matching objects with `return_all`.
    """
    data = remove_duplicates(list(data), key=key)
    all_keys = [key(row) for row in data]

    existing = await get_objects_by_keys_batched(
        session, model, key_column, all_keys
    )
    existing_keys = {key(dict(obj.__dict__)) for obj in existing}

    missing = [row for row in data if key(row) not in existing_keys]
    if not missing:
        return list(existing) if return_all else []

    defaults, factories = _get_defaults(model)
    values = [
        _add_defaults(get_values(row), defaults, factories) for row in missing
    ]
    for batch in batched(values, n=rows_batch):
        await session.execute(insert(model).values(batch))
        await session.flush()

    return await get_objects_by_keys_batched(
        session,
        model,
        key_column,
        all_keys if return_all else [key(row) for row in missing],
    )
