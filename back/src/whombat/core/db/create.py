from collections.abc import Callable
from itertools import batched
from typing import Any, Sequence

from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import Tuple
from sqlalchemy.sql.expression import ColumnElement

from whombat.core.db.getters import get_object, get_objects_by_keys_batched
from whombat.core.db.types import CreateOutcome, DatabaseModel
from whombat.core.db.utils import _add_defaults, _get_defaults, get_values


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
