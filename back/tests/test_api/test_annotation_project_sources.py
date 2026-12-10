"""Tests for recording sources pinned by annotation projects."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, schemas
from whombat.core.db import exceptions as db_exceptions


async def _add_task(
    session: AsyncSession,
    project: schemas.AnnotationProject,
    recording: schemas.Recording,
    *,
    start: float = 0,
    dataset: schemas.Dataset | None = None,
) -> schemas.AnnotationTask:
    clip = await api.clips.create(
        session, recording=recording, start_time=start, end_time=start + 0.1
    )
    return await api.annotation_projects.add_task(
        session, project, clip, dataset=dataset
    )


async def _dataset_uuids(
    session: AsyncSession, project: schemas.AnnotationProject
) -> dict:
    sources = await api.annotation_projects.get_recording_sources(
        session, project
    )
    return {s.recording_uuid: s.dataset_uuid for s in sources}


class TestPinningOnAddTask:
    async def test_pins_the_lowest_dataset_binding_by_default(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        assert await _dataset_uuids(session, annotation_project) == {
            dataset_recording.uuid: dataset.uuid
        }

    async def test_pins_the_requested_dataset(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ):
        await _add_task(
            session,
            annotation_project,
            dataset_recording,
            dataset=alternate_recording_dataset,
        )

        sources = await api.annotation_projects.get_recording_sources(
            session, annotation_project
        )
        assert [(s.dataset_uuid, s.path) for s in sources] == [
            (alternate_recording_dataset.uuid, "other_audio.wav")
        ]

    async def test_reuses_the_existing_source_for_later_tasks(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ):
        await _add_task(
            session,
            annotation_project,
            dataset_recording,
            dataset=alternate_recording_dataset,
        )

        await _add_task(
            session, annotation_project, dataset_recording, start=1
        )

        assert await _dataset_uuids(session, annotation_project) == {
            dataset_recording.uuid: alternate_recording_dataset.uuid
        }

    async def test_rejects_a_dataset_that_conflicts_with_the_source(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        with pytest.raises(db_exceptions.DataIntegrityError):
            await _add_task(
                session,
                annotation_project,
                dataset_recording,
                start=1,
                dataset=alternate_recording_dataset,
            )

    async def test_rejects_a_dataset_that_does_not_bind_the_recording(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
        recording: schemas.Recording,
        dataset: schemas.Dataset,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await _add_task(
                session, annotation_project, recording, dataset=dataset
            )

    async def test_keeps_the_task_when_the_recording_has_no_binding(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        recording: schemas.Recording,
    ):
        task = await _add_task(session, annotation_project, recording)

        assert task.uuid is not None
        assert await _dataset_uuids(session, annotation_project) == {}
        assert await api.annotation_projects.get_missing_recording_sources(
            session, annotation_project
        ) == [recording.uuid]


class TestAssignRecordingSource:
    async def test_fills_a_missing_source(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ):
        # Simulate work created before the recording was bound.
        await api.datasets.remove_recording(session, dataset, "test_audio.wav")
        task = await _add_task(session, annotation_project, dataset_recording)
        await api.datasets.add_recording(
            session, dataset, dataset_recording, "test_audio.wav"
        )

        source = await api.annotation_projects.assign_recording_source(
            session, annotation_project, dataset_recording, dataset
        )

        assert source.dataset_uuid == dataset.uuid
        assert task is not None
        assert (
            await api.annotation_projects.get_missing_recording_sources(
                session, annotation_project
            )
            == []
        )

    async def test_cannot_replace_an_existing_source(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        with pytest.raises(db_exceptions.DataIntegrityError):
            await api.annotation_projects.assign_recording_source(
                session,
                annotation_project,
                dataset_recording,
                alternate_recording_dataset,
            )

    async def test_rejects_recordings_the_project_does_not_use(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await api.annotation_projects.assign_recording_source(
                session, annotation_project, dataset_recording, dataset
            )


class TestSourceLifecycle:
    async def test_binding_cannot_be_removed_while_pinned(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        with pytest.raises(db_exceptions.DataIntegrityError):
            await api.datasets.remove_recording(
                session, dataset, "test_audio.wav"
            )

    async def test_dataset_cannot_be_deleted_while_pinned(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        with pytest.raises(db_exceptions.DataIntegrityError) as error:
            await api.datasets.delete(session, dataset)
        assert annotation_project.name in str(error.value)

    async def test_unpinned_bindings_of_other_datasets_stay_removable(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        assert await api.datasets.remove_recording(
            session, alternate_recording_dataset, "other_audio.wav"
        )

    async def test_source_is_kept_until_the_last_task_is_removed(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ):
        first = await _add_task(session, annotation_project, dataset_recording)
        second = await _add_task(
            session, annotation_project, dataset_recording, start=1
        )

        await api.annotation_tasks.delete(session, first)
        assert await _dataset_uuids(session, annotation_project) == {
            dataset_recording.uuid: dataset.uuid
        }

        await api.annotation_tasks.delete(session, second)
        assert await _dataset_uuids(session, annotation_project) == {}
        assert await api.datasets.remove_recording(
            session, dataset, "test_audio.wav"
        )

    async def test_deleting_the_project_releases_its_sources(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ):
        await _add_task(session, annotation_project, dataset_recording)

        await api.annotation_projects.delete(session, annotation_project)

        assert await api.datasets.remove_recording(
            session, dataset, "test_audio.wav"
        )

    async def test_moving_a_file_updates_the_pinned_locator(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        dataset_dir,
    ):
        await _add_task(session, annotation_project, dataset_recording)
        (dataset_dir / "test_audio.wav").rename(dataset_dir / "moved.wav")

        await api.datasets.update_recording_path(
            session, dataset, dataset_recording, "moved.wav"
        )

        sources = await api.annotation_projects.get_recording_sources(
            session, annotation_project
        )
        assert [(s.dataset_uuid, s.path) for s in sources] == [
            (dataset.uuid, "moved.wav")
        ]
