from collections.abc import Callable
from itertools import batched
from typing import Any, Sequence

from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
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
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = (
            pg_insert(model)
            .values(value)
            .on_conflict_do_nothing(index_elements=[key_column])
            .returning(model)
        )
    elif dialect == "sqlite":
        stmt = (
            sqlite_insert(model)
            .values(value)
            .on_conflict_do_nothing(index_elements=[key_column])
            .returning(model)
        )
    else:
        stmt = insert(model).values(value).returning(model)

    created = await session.scalar(stmt)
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
    results: list[CreateOutcome[A]] = []

    try:
        async with session.begin_nested():
            stmt = insert(model).returning(model, sort_by_parameter_order=True)
            result = await session.scalars(stmt, values)
    except IntegrityError:
        for value in values:
            item_key = key(value)
            option = await get_or_create_object(
                session, model, value, item_key, key_column
            )
            results.append(option)
    else:
        results.extend(
            CreateOutcome(
                key=key(obj.__dict__),
                obj=obj,
                status="created",
                values=value,
            )
            for obj, value in zip(result.unique().all(), values, strict=True)
        )

    return results


async def create_objects_without_duplicates[A: DatabaseModel](
    session: AsyncSession,
    model: type[A],
    data: Sequence[dict],
    key: Callable[[dict], Any],
    key_column: ColumnElement | InstrumentedAttribute,
    *,
    rows_batch: int = 200,
) -> list[CreateOutcome[A]]:
    """Bulk-insert unique keys, falling back to isolated writes on failure."""
    if rows_batch < 1:
        raise ValueError("rows_batch must be positive")

    unique = {}
    duplicated = []
    for value in data:
        item_key = key(value)

        if item_key in unique:
            duplicated.append((item_key, value))
            continue

        unique[key(value)] = value

    keys = list(unique)
    found = await get_objects_by_keys_batched(session, model, key_column, keys)

    existing = {key(obj.__dict__): obj for obj in found}
    missing = [
        (item_key, unique[item_key])
        for item_key in keys
        if item_key not in existing
    ]

    outcomes: list[CreateOutcome[A]] = []

    defaults, factories = _get_defaults(model)

    missing_values = [
        _add_defaults(get_values(value), defaults, factories)
        for _, value in missing
    ]

    for values in batched(missing_values, n=rows_batch):
        outcomes.extend(
            await get_or_create_objects(
                session,
                model,
                values,
                key,
                key_column,
            )
        )

    seen: dict[Any, CreateOutcome[A]] = {
        outcome.key: outcome for outcome in outcomes
    }

    for item_key, value in duplicated:
        if item_key not in seen:
            raise ValueError(
                f"Duplicate key {item_key} was not found in the outcomes"
            )

        obj = seen[item_key].obj
        outcomes.append(
            CreateOutcome(
                key=item_key,
                obj=obj,
                status="duplicate",
                values=value,
            )
        )

    return outcomes
