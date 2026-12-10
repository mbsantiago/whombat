"""Test suite for annotation task filters."""

import datetime

import pytest
import soundevent
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import TaskFactory

from whombat import api, schemas
from whombat.filters.annotation_tasks import AnnotationTaskFilter


async def find(
    session: AsyncSession, **filters
) -> list[schemas.AnnotationTask]:
    tasks, _ = await api.annotation_tasks.get_many(
        session, filters=[AnnotationTaskFilter(**filters)]
    )
    return list(tasks)


class TestClipAnnotationTagFilter:
    async def test_matches_tasks_whose_clip_annotation_has_the_tag(
        self,
        session: AsyncSession,
        make_task: TaskFactory,
        tag: schemas.Tag,
    ):
        tagged = await make_task()
        await make_task()
        clip_annotation = await api.annotation_tasks.get_clip_annotation(
            session, tagged
        )
        await api.clip_annotations.add_tag(session, clip_annotation, tag)
        await session.commit()

        found = await find(session, clip_annotation_tag__key=tag.key)

        assert [t.uuid for t in found] == [tagged.uuid]

    async def test_matches_on_key_and_value_together(
        self,
        session: AsyncSession,
        make_task: TaskFactory,
        tag: schemas.Tag,
    ):
        task = await make_task()
        clip_annotation = await api.annotation_tasks.get_clip_annotation(
            session, task
        )
        await api.clip_annotations.add_tag(session, clip_annotation, tag)
        await session.commit()

        matching = await find(
            session,
            clip_annotation_tag__key=tag.key,
            clip_annotation_tag__value=tag.value,
        )
        other_value = await find(
            session,
            clip_annotation_tag__key=tag.key,
            clip_annotation_tag__value="not-" + tag.value,
        )

        assert [t.uuid for t in matching] == [task.uuid]
        assert other_value == []

    async def test_is_not_applied_without_a_key_or_value(
        self, session: AsyncSession, make_task: TaskFactory
    ):
        await make_task()
        await make_task()

        assert len(await find(session)) == 2


class TestRecordingDateFilter:
    @pytest.fixture
    async def tasks(self, make_task: TaskFactory):
        return {
            "early": await make_task(date=datetime.date(2024, 9, 30)),
            "start": await make_task(date=datetime.date(2024, 10, 1)),
            "end": await make_task(date=datetime.date(2024, 10, 31)),
            "late": await make_task(date=datetime.date(2024, 11, 1)),
            "undated": await make_task(),
        }

    async def test_range_includes_both_bounds(
        self, session: AsyncSession, tasks
    ):
        found = await find(
            session,
            recording_date__ge=datetime.date(2024, 10, 1),
            recording_date__le=datetime.date(2024, 10, 31),
        )

        assert {t.uuid for t in found} == {
            tasks["start"].uuid,
            tasks["end"].uuid,
        }

    async def test_lower_bound_alone(self, session: AsyncSession, tasks):
        found = await find(
            session, recording_date__ge=datetime.date(2024, 10, 31)
        )

        assert {t.uuid for t in found} == {
            tasks["end"].uuid,
            tasks["late"].uuid,
        }

    async def test_upper_bound_alone(self, session: AsyncSession, tasks):
        found = await find(
            session, recording_date__le=datetime.date(2024, 10, 1)
        )

        assert {t.uuid for t in found} == {
            tasks["early"].uuid,
            tasks["start"].uuid,
        }

    async def test_undated_recordings_are_excluded_when_set(
        self, session: AsyncSession, tasks
    ):
        found = await find(
            session, recording_date__ge=datetime.date(2000, 1, 1)
        )

        assert tasks["undated"].uuid not in {t.uuid for t in found}

    async def test_undated_recordings_are_kept_when_unset(
        self, session: AsyncSession, tasks
    ):
        assert len(await find(session)) == 5


class TestRecordingTimeFilter:
    @pytest.fixture
    async def tasks(self, make_task: TaskFactory):
        return {
            "night": await make_task(time=datetime.time(23, 30)),
            "dawn": await make_task(time=datetime.time(2, 0)),
            "noon": await make_task(time=datetime.time(12, 0)),
            "edge": await make_task(time=datetime.time(18, 0)),
            "untimed": await make_task(),
        }

    async def test_range_includes_both_bounds(
        self, session: AsyncSession, tasks
    ):
        found = await find(
            session,
            recording_time__ge=datetime.time(12, 0),
            recording_time__le=datetime.time(18, 0),
        )

        assert {t.uuid for t in found} == {
            tasks["noon"].uuid,
            tasks["edge"].uuid,
        }

    async def test_range_wraps_past_midnight(
        self, session: AsyncSession, tasks
    ):
        found = await find(
            session,
            recording_time__ge=datetime.time(22, 0),
            recording_time__le=datetime.time(4, 0),
        )

        assert {t.uuid for t in found} == {
            tasks["night"].uuid,
            tasks["dawn"].uuid,
        }

    async def test_lower_bound_alone(self, session: AsyncSession, tasks):
        found = await find(session, recording_time__ge=datetime.time(18, 0))

        assert {t.uuid for t in found} == {
            tasks["night"].uuid,
            tasks["edge"].uuid,
        }

    async def test_untimed_recordings_are_excluded_when_set(
        self, session: AsyncSession, tasks
    ):
        found = await find(session, recording_time__ge=datetime.time(0, 0))

        assert tasks["untimed"].uuid not in {t.uuid for t in found}


class TestSoundEventAnnotationTagFilter:
    async def test_ignores_annotations_of_the_same_clip_in_another_project(
        self,
        session: AsyncSession,
        make_task: TaskFactory,
        tag: schemas.Tag,
        user: schemas.SimpleUser,
    ):
        task = await make_task()
        clip = (
            await api.annotation_tasks.get_clip_annotation(session, task)
        ).clip
        other_project = await api.annotation_projects.create(
            session,
            name="other_project",
            description="annotates the same clip",
            annotation_instructions="none",
        )
        other_task = await api.annotation_projects.add_task(
            session, other_project, clip
        )
        sound_event = await api.sound_events.create(
            session,
            recording=clip.recording,
            geometry=soundevent.BoundingBox(coordinates=[0.0, 0.0, 1.0, 1.0]),
        )
        other_clip_annotation = await api.annotation_tasks.get_clip_annotation(
            session, other_task
        )
        annotation = await api.sound_event_annotations.create(
            session,
            clip_annotation=other_clip_annotation,
            sound_event=sound_event,
            created_by=user,
        )
        await api.sound_event_annotations.add_tag(session, annotation, tag)
        await session.commit()

        found = await find(session, sound_event_annotation_tag__key=tag.key)

        assert [t.uuid for t in found] == [other_task.uuid]
