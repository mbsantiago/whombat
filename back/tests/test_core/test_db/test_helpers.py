"""Tests for the generic database helpers in `whombat.core.db`."""

from datetime import datetime

import pytest
from sqlalchemy import bindparam, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models
from whombat.core.db import exceptions as db_exceptions
from whombat.core.db.create import (
    create_missing_objects,
    create_object,
    create_objects,
    insert_batched,
)
from whombat.core.db.delete import delete_existing_object
from whombat.core.db.getters import find_object, select_batched
from whombat.core.db.update import update_object


def feature_row(i: int) -> dict:
    return {"name": str(i), "created_on": datetime.now()}


async def count_features(session: AsyncSession) -> int:
    result = await session.execute(select(func.count(models.FeatureName.id)))
    return result.scalar_one()


class TestCreateObject:
    async def test_creates_and_flushes(self, session: AsyncSession) -> None:
        obj = await create_object(session, models.FeatureName, name="a")

        assert obj.id is not None
        assert obj.name == "a"

    async def test_accepts_dict_data(self, session: AsyncSession) -> None:
        obj = await create_object(session, models.FeatureName, {"name": "b"})
        assert obj.name == "b"

    async def test_duplicate_raises_and_keeps_earlier_writes(
        self, session: AsyncSession
    ) -> None:
        await create_object(session, models.FeatureName, name="first")
        await create_object(session, models.FeatureName, name="dup")

        with pytest.raises(db_exceptions.DuplicateObjectError):
            await create_object(session, models.FeatureName, name="dup")

        # The caller's transaction is intact: earlier writes are still there
        # and the session is still usable.
        assert await count_features(session) == 2
        await create_object(session, models.FeatureName, name="after")
        assert await count_features(session) == 3


class TestUpdateObject:
    async def test_updates_fields(self, session: AsyncSession) -> None:
        obj = await create_object(session, models.FeatureName, name="old")

        updated = await update_object(
            session,
            models.FeatureName,
            models.FeatureName.id == obj.id,
            name="new",
        )

        assert updated.name == "new"

    async def test_missing_object_raises_not_found(
        self, session: AsyncSession
    ) -> None:
        with pytest.raises(exceptions.NotFoundError):
            await update_object(
                session,
                models.FeatureName,
                models.FeatureName.id == 999,
                name="x",
            )

    async def test_duplicate_raises_and_keeps_earlier_writes(
        self, session: AsyncSession
    ) -> None:
        await create_object(session, models.FeatureName, name="taken")
        other = await create_object(session, models.FeatureName, name="other")
        await create_object(session, models.FeatureName, name="earlier")

        with pytest.raises(db_exceptions.DuplicateObjectError):
            await update_object(
                session,
                models.FeatureName,
                models.FeatureName.id == other.id,
                name="taken",
            )

        assert await count_features(session) == 3
        await session.refresh(other)
        assert other.name == "other"


class TestCreateMissingObjects:
    @staticmethod
    async def create(
        session: AsyncSession, names: list[str], **kwargs
    ) -> list[models.FeatureName]:
        return await create_missing_objects(
            session,
            models.FeatureName,
            [{"name": name} for name in names],
            key=lambda value: value["name"],
            key_column=models.FeatureName.name,
            **kwargs,
        )

    async def test_returns_only_created_by_default(
        self, session: AsyncSession
    ) -> None:
        await self.create(session, ["a"])

        created = await self.create(session, ["a", "b", "b"])

        assert [obj.name for obj in created] == ["b"]
        assert await count_features(session) == 2

    async def test_return_all_includes_existing(
        self, session: AsyncSession
    ) -> None:
        await self.create(session, ["a"])

        objs = await self.create(session, ["a", "b"], return_all=True)

        assert sorted(obj.name for obj in objs) == ["a", "b"]

    async def test_nothing_missing_returns_empty(
        self, session: AsyncSession
    ) -> None:
        await self.create(session, ["a"])
        assert await self.create(session, ["a"]) == []


class TestBulkInsert:
    async def test_create_objects(self, session: AsyncSession) -> None:
        await create_objects(
            session, models.FeatureName, [{"name": "x"}, {"name": "y"}]
        )
        assert await count_features(session) == 2

    async def test_insert_batched(self, session: AsyncSession) -> None:
        await insert_batched(
            session,
            models.FeatureName,
            [feature_row(i) for i in range(5)],
            batch_size=2,
        )
        assert await count_features(session) == 5


class TestGetters:
    async def test_find_object(self, session: AsyncSession) -> None:
        obj = await create_object(session, models.FeatureName, name="f")

        found = await find_object(
            session, models.FeatureName, [models.FeatureName.name == "f"]
        )
        assert found.id == obj.id

        with pytest.raises(exceptions.NotFoundError):
            await find_object(
                session, models.FeatureName, [models.FeatureName.name == "no"]
            )

    async def test_select_batched_collects_all_batches(
        self, session: AsyncSession
    ) -> None:
        await insert_batched(
            session,
            models.FeatureName,
            [feature_row(i) for i in range(5)],
        )
        statement = select(models.FeatureName.name).where(
            models.FeatureName.name.in_(bindparam("v"))
        )

        rows = await select_batched(
            session,
            statement,
            values=["0", "2", "4", "missing"],
            parameter="v",
            batch_size=2,
        )

        assert sorted(row[0] for row in rows) == ["0", "2", "4"]


class TestDeleteExistingObject:
    async def test_deletes_and_returns_object(
        self, session: AsyncSession
    ) -> None:
        obj = await create_object(session, models.FeatureName, name="gone")

        deleted = await delete_existing_object(
            session, models.FeatureName, models.FeatureName.id == obj.id
        )

        assert deleted.name == "gone"
        assert await count_features(session) == 0

    async def test_missing_raises_not_found(
        self, session: AsyncSession
    ) -> None:
        with pytest.raises(exceptions.NotFoundError):
            await delete_existing_object(
                session, models.FeatureName, models.FeatureName.id == 1
            )
