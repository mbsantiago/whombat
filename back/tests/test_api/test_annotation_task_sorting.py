"""Test suite for sorting annotation tasks."""

import datetime

import pytest
from soundevent import data
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import TaskFactory

from whombat import api, models, schemas
from whombat.api.annotation_tasks import get_task_sort_expressions
from whombat.filters.annotation_tasks import AnnotationTaskFilter


async def order(
    session: AsyncSession,
    sort_by: str,
    seed: int = 0,
) -> list[schemas.AnnotationTask]:
    tasks, _ = await api.annotation_tasks.get_many(
        session, sort_by=sort_by, seed=seed
    )
    return list(tasks)


def uuids(tasks: list[schemas.AnnotationTask]) -> list:
    return [t.uuid for t in tasks]


class TestSortByCreation:
    async def test_ascending_follows_creation_order(
        self, session: AsyncSession, make_task: TaskFactory
    ):
        first = await make_task()
        second = await make_task()
        third = await make_task()

        assert uuids(await order(session, "created_on")) == [
            first.uuid,
            second.uuid,
            third.uuid,
        ]

    async def test_descending_reverses_it(
        self, session: AsyncSession, make_task: TaskFactory
    ):
        first = await make_task()
        second = await make_task()

        assert uuids(await order(session, "-created_on")) == [
            second.uuid,
            first.uuid,
        ]


class TestSortByRecordingDate:
    @pytest.fixture
    async def tasks(self, make_task: TaskFactory):
        return {
            "late_morning": await make_task(
                date=datetime.date(2024, 10, 2), time=datetime.time(10, 0)
            ),
            "undated": await make_task(),
            "early": await make_task(
                date=datetime.date(2024, 10, 1), time=datetime.time(23, 0)
            ),
            "early_morning": await make_task(
                date=datetime.date(2024, 10, 2), time=datetime.time(6, 0)
            ),
        }

    async def test_ascending_orders_by_date_then_time(
        self, session: AsyncSession, tasks
    ):
        found = await order(session, "recording_date")

        assert uuids(found)[:3] == [
            tasks["early"].uuid,
            tasks["early_morning"].uuid,
            tasks["late_morning"].uuid,
        ]

    async def test_descending_reverses_dated_tasks(
        self, session: AsyncSession, tasks
    ):
        found = await order(session, "-recording_date")

        assert uuids(found)[:3] == [
            tasks["late_morning"].uuid,
            tasks["early_morning"].uuid,
            tasks["early"].uuid,
        ]

    @pytest.mark.parametrize("sort_by", ["recording_date", "-recording_date"])
    async def test_undated_tasks_go_last(
        self, session: AsyncSession, tasks, sort_by: str
    ):
        found = await order(session, sort_by)

        assert found[-1].uuid == tasks["undated"].uuid


class TestSortByCompletion:
    @pytest.fixture
    async def tasks(
        self,
        session: AsyncSession,
        make_task: TaskFactory,
        user: schemas.SimpleUser,
    ):
        first = await make_task()
        second = await make_task()
        pending = await make_task()
        # The second task is completed before the first one.
        await api.annotation_tasks.add_status_badge(
            session, second, data.AnnotationState.completed, user
        )
        await session.commit()
        await api.annotation_tasks.add_status_badge(
            session, first, data.AnnotationState.completed, user
        )
        await session.commit()
        return {"first": first, "second": second, "pending": pending}

    async def test_ascending_orders_by_completion(
        self, session: AsyncSession, tasks
    ):
        found = await order(session, "completed_on")

        assert uuids(found) == [
            tasks["second"].uuid,
            tasks["first"].uuid,
            tasks["pending"].uuid,
        ]

    async def test_descending_still_puts_unfinished_tasks_last(
        self, session: AsyncSession, tasks
    ):
        found = await order(session, "-completed_on")

        assert uuids(found) == [
            tasks["first"].uuid,
            tasks["second"].uuid,
            tasks["pending"].uuid,
        ]


class TestSortRandomly:
    @pytest.fixture
    async def tasks(self, make_task: TaskFactory):
        return [await make_task() for _ in range(12)]

    async def test_same_seed_gives_the_same_order(
        self, session: AsyncSession, tasks
    ):
        assert uuids(await order(session, "random", seed=7)) == uuids(
            await order(session, "random", seed=7)
        )

    async def test_other_seeds_give_other_orders(
        self, session: AsyncSession, tasks
    ):
        orders = {
            tuple(uuids(await order(session, "random", seed=seed)))
            for seed in range(5)
        }

        assert len(orders) > 1

    async def test_order_is_not_creation_order(
        self, session: AsyncSession, tasks
    ):
        creation = uuids(await order(session, "created_on"))

        assert uuids(await order(session, "random", seed=3)) != creation

    async def test_keeps_every_task_once(self, session: AsyncSession, tasks):
        found = uuids(await order(session, "random", seed=3))

        assert sorted(found) == sorted(t.uuid for t in tasks)

    async def test_pages_of_one_seed_do_not_overlap(
        self, session: AsyncSession, tasks
    ):
        pages = []
        for offset in (0, 4, 8):
            page, _ = await api.annotation_tasks.get_many(
                session, sort_by="random", seed=3, limit=4, offset=offset
            )
            pages.extend(uuids(list(page)))

        assert sorted(pages) == sorted(t.uuid for t in tasks)


class TestSortAlongsideFilters:
    """Filters join tables that the sort subqueries select from too."""

    async def test_recording_date_sort_with_a_recording_tag_filter(
        self,
        session: AsyncSession,
        make_task: TaskFactory,
        tag: schemas.Tag,
    ):
        later = await make_task(date=datetime.date(2024, 10, 2))
        earlier = await make_task(date=datetime.date(2024, 10, 1))
        for task in (later, earlier):
            clip_annotation = await api.annotation_tasks.get_clip_annotation(
                session, task
            )
            await api.recordings.add_tag(
                session, clip_annotation.clip.recording, tag
            )
        await session.commit()

        tasks, _ = await api.annotation_tasks.get_many(
            session,
            filters=[AnnotationTaskFilter(**{"recording_tag__key": tag.key})],
            sort_by="recording_date",
        )

        assert uuids(list(tasks)) == [earlier.uuid, later.uuid]


class TestRandomSort:
    def test_does_not_overflow_32_bit_integers(self):
        query = select(models.AnnotationTask.id).order_by(
            *get_task_sort_expressions("random", seed=0)
        )

        sql = str(query.compile(dialect=postgresql.dialect()))

        # PostgreSQL integers are 32 bits wide: the arithmetic must be wider.
        assert "BIGINT" in sql
