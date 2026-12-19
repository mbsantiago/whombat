from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from soundevent import data, io, terms
from soundevent.io.aoef import to_aeof
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, filters, models, schemas
from whombat.api.io.aoef.annotation_projects import import_annotation_project
from whombat.core.db import exceptions as db_exceptions
from whombat.core.storages import LocalDatasetStorageConfig


@pytest.fixture
async def sample_dataset_recording(
    audio_dir: Path,
    session: AsyncSession,
    random_wav_factory: Callable[..., Path],
) -> data.Recording:
    path = random_wav_factory()

    recording = data.Recording.from_file(
        path,
        owners=[
            data.User(
                name="Test user",
                username=None,
                email=None,
                institution=None,
            )
        ],
    )

    dataset = data.Dataset(
        name="Test dataset",
        description="Test description",
        recordings=[recording],
    )

    aoef_file = "test_dataset.aoef"
    io.save(dataset, audio_dir / aoef_file, audio_dir=audio_dir)

    report = await api.datasets.import_dataset(
        session,
        audio_dir / aoef_file,
        storage_config=LocalDatasetStorageConfig(base_dir=audio_dir),
    )
    (entry,) = report.entries
    assert entry.recording is not None
    return recording


async def test_can_import_clip_annotation_with_tags(
    audio_dir: Path,
    sample_dataset_recording: data.Recording,
    session: AsyncSession,
    user: schemas.SimpleUser,
):
    clip = data.Clip(
        recording=sample_dataset_recording,
        start_time=0,
        end_time=1,
    )

    clip_annotation = data.ClipAnnotation(
        clip=clip,
        tags=[
            data.Tag(
                term=terms.scientific_name,
                value="Test species",
            )
        ],
    )

    task = data.AnnotationTask(clip=clip)

    annotation_project = data.AnnotationProject(
        name="Test project",
        description="Test description",
        tasks=[task],
        clip_annotations=[clip_annotation],
    )

    aoef_file = "test_annotation_project.aoef"
    io.save(annotation_project, audio_dir / aoef_file, audio_dir=audio_dir)

    imported = await import_annotation_project(
        session,
        audio_dir / aoef_file,
        imported_by=user,
    )

    assert imported.name == annotation_project.name


async def test_can_import_sound_event_annotation_with_tags(
    audio_dir: Path,
    sample_dataset_recording: data.Recording,
    session: AsyncSession,
    user: schemas.SimpleUser,
):
    sound_event = data.SoundEvent(
        recording=sample_dataset_recording,
        geometry=data.BoundingBox(coordinates=[0, 0, 1, 400]),
    )

    sound_event_annotation = data.SoundEventAnnotation(
        sound_event=sound_event,
        tags=[
            data.Tag(
                term=terms.scientific_name,
                value="Test species",
            )
        ],
    )

    clip_annotation = data.ClipAnnotation(
        clip=data.Clip(
            recording=sample_dataset_recording,
            start_time=0,
            end_time=1,
        ),
        sound_events=[sound_event_annotation],
    )

    task = data.AnnotationTask(clip=clip_annotation.clip)

    annotation_project = data.AnnotationProject(
        name="Test project",
        description="Test description",
        tasks=[task],
        clip_annotations=[clip_annotation],
    )

    aoef_file = "test_annotation_project.aoef"
    io.save(annotation_project, audio_dir / aoef_file, audio_dir=audio_dir)

    imported = await import_annotation_project(
        session,
        audio_dir / aoef_file,
        imported_by=user,
    )

    assert imported.name == annotation_project.name


class TestImportMissingRecording:
    @staticmethod
    def _save_project(recording: data.Recording, path: Path) -> None:
        clip = data.Clip(recording=recording, start_time=0, end_time=0.1)
        project = data.AnnotationProject(
            name="Test project", tasks=[data.AnnotationTask(clip=clip)]
        )
        io.save(project, path)

    async def test_missing_hash_does_not_fall_back_to_current_uuid(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        user: schemas.SimpleUser,
        tmp_path: Path,
    ) -> None:
        source = api.recordings.to_soundevent(
            dataset_recording, path=Path("test_audio.wav")
        ).model_copy(update={"hash": f"sha256:{'0' * 64}"})
        path = tmp_path / "project.aoef"
        self._save_project(source, path)

        with pytest.raises(exceptions.NotFoundError, match=str(source.uuid)):
            await import_annotation_project(
                session, path, imported_by=user, dataset=dataset
            )

        _, count = await api.annotation_projects.get_many(session)
        assert count == 0

    async def test_import_report_points_to_removed_binding(
        self,
        session: AsyncSession,
        audio_dir: Path,
        random_wav_factory: Callable[..., Path],
        user: schemas.SimpleUser,
    ) -> None:
        source = data.Recording.from_file(random_wav_factory())
        dataset_path = audio_dir / "test_dataset.aoef"
        io.save(
            data.Dataset(name="Test dataset", recordings=[source]),
            dataset_path,
            audio_dir=audio_dir,
        )
        report = await api.datasets.import_dataset(
            session,
            dataset_path,
            storage_config=LocalDatasetStorageConfig(base_dir=audio_dir),
        )
        assert report.dataset is not None
        (entry,) = report.entries
        assert entry.recording is not None
        assert entry.recording.uuid != source.uuid
        assert await api.datasets.remove_recording(
            session, report.dataset, entry.locator
        )

        project_path = audio_dir / "project.aoef"
        self._save_project(
            source.model_copy(update={"hash": None}), project_path
        )

        with pytest.raises(exceptions.NotFoundError, match=str(source.uuid)):
            await import_annotation_project(
                session, project_path, imported_by=user, dataset_import=report
            )

        _, count = await api.annotation_projects.get_many(session)
        assert count == 0


async def test_exports_annotation_tags(
    annotation_project: schemas.AnnotationProject,
    tag_factory: Callable[..., Awaitable[schemas.Tag]],
    session: AsyncSession,
) -> None:
    tags = [
        await tag_factory(key="key1", value="value1"),
        await tag_factory(key="key2", value="value2"),
    ]

    annotation_project = await api.annotation_projects.add_tag(
        session,
        annotation_project,
        tags[0],
    )
    annotation_project = await api.annotation_projects.add_tag(
        session,
        annotation_project,
        tags[1],
    )

    assert len(annotation_project.tags) == 2

    converted = await api.annotation_projects.to_soundevent(
        session,
        annotation_project,
    )

    assert len(converted.annotation_tags) == 2
    assert converted.annotation_tags[0].key == "key1"
    assert converted.annotation_tags[0].value == "value1"

    assert converted.annotation_tags[1].key == "key2"
    assert converted.annotation_tags[1].value == "value2"

    obj = to_aeof(converted)
    assert obj.data is not None
    assert len(obj.data.project_tags or []) == 2  # type: ignore


async def test_can_export_clip_notes(
    annotation_project: schemas.AnnotationProject,
    dataset_recording: schemas.Recording,
    session: AsyncSession,
):
    clip = await api.clips.create(
        session, recording=dataset_recording, start_time=0, end_time=0.1
    )
    clip_annotation = await api.clip_annotations.create(session, clip=clip)
    note = await api.notes.create(session, "Test note")
    clip_annotation = await api.clip_annotations.add_note(
        session,
        clip_annotation,
        note,
    )

    assert len(clip_annotation.notes) == 1

    await api.annotation_tasks.create(
        session,
        annotation_project,
        clip_annotation.clip,
        clip_annotation_id=clip_annotation.id,
    )

    converted = await api.annotation_projects.to_soundevent(
        session,
        annotation_project,
    )

    assert len(converted.tasks) == 1
    assert len(converted.clip_annotations) == 1
    assert len(converted.clip_annotations[0].notes) == 1


async def test_project_export_uses_selected_dataset_locator(
    session: AsyncSession,
    annotation_project: schemas.AnnotationProject,
    dataset: schemas.Dataset,
    dataset_recording: schemas.Recording,
    dataset_dir: Path,
    tmp_path: Path,
) -> None:
    alternate_root = tmp_path / "alternate"
    alternate_root.mkdir()
    (alternate_root / "renamed.wav").write_bytes(
        (dataset_dir / "test_audio.wav").read_bytes()
    )
    alternate = await api.datasets.create(
        session,
        name="Alternate dataset",
        storage=schemas.DatasetStorageCreate(
            config={
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": alternate_root,
            },
        ),
    )
    await api.datasets.add_recording(
        session, alternate, dataset_recording, "renamed.wav"
    )
    clip = await api.clips.create(
        session, recording=dataset_recording, start_time=0, end_time=0.1
    )
    await api.annotation_tasks.create(
        session, annotation_project, clip, clip_annotation_id=None
    )

    for selected, expected in (
        (None, "test_audio.wav"),
        (dataset, "test_audio.wav"),
        (alternate, "renamed.wav"),
    ):
        converted = await api.annotation_projects.to_soundevent(
            session, annotation_project, dataset=selected
        )
        assert converted.tasks[0].clip.recording.path == Path(expected)


async def test_project_export_reports_missing_binding(
    session: AsyncSession,
    annotation_project: schemas.AnnotationProject,
    clip: schemas.Clip,
) -> None:
    await api.annotation_tasks.create(
        session, annotation_project, clip, clip_annotation_id=None
    )

    with pytest.raises(
        exceptions.NotFoundError, match="require local dataset bindings"
    ):
        await api.annotation_projects.to_soundevent(
            session, annotation_project
        )


async def test_project_export_reports_recordings_with_colliding_locators(
    session: AsyncSession,
    annotation_project: schemas.AnnotationProject,
    dataset_recording: schemas.Recording,
    recording: schemas.Recording,
    tmp_path: Path,
) -> None:
    alternate = await api.datasets.create(
        session,
        name="Alternate dataset",
        storage=schemas.DatasetStorageCreate(
            config={
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": tmp_path,
            },
        ),
    )
    await api.datasets.add_recording(
        session, alternate, recording, "test_audio.wav", verify=False
    )
    for item in (dataset_recording, recording):
        clip = await api.clips.create(
            session, recording=item, start_time=0, end_time=0.1
        )
        await api.annotation_tasks.create(
            session, annotation_project, clip, clip_annotation_id=None
        )

    with pytest.raises(db_exceptions.DataIntegrityError) as error:
        await api.annotation_projects.to_soundevent(
            session, annotation_project
        )
    assert str(error.value) == (
        f"Recordings {dataset_recording.id} and {recording.id} "
        "share export locator 'test_audio.wav'"
    )


@pytest.mark.parametrize("restore_sources", [False, True])
async def test_can_import_example_annotation_project(
    session: AsyncSession,
    example_dataset_path: Path,
    example_audio_dir: Path,
    example_annotation_project_path: Path,
    user: schemas.SimpleUser,
    restore_sources: bool,
):
    report = await api.datasets.import_dataset(
        session,
        example_dataset_path,
        storage_config=LocalDatasetStorageConfig(base_dir=example_audio_dir),
    )
    assert report.dataset is not None
    if restore_sources:
        # Simulate a dataset imported before source IDs were persisted.
        await session.execute(
            delete(models.DatasetRecordingSource).where(
                models.DatasetRecordingSource.dataset_id == report.dataset.id
            )
        )
        with pytest.raises(
            exceptions.NotFoundError, match="include the original dataset AOEF"
        ):
            await import_annotation_project(
                session,
                example_annotation_project_path,
                imported_by=user,
                dataset=report.dataset,
            )
        _, count = await api.annotation_projects.get_many(session)
        assert count == 0
        restored = await api.datasets.restore_recording_sources(
            session, example_dataset_path
        )
        assert restored.uuid == report.dataset.uuid

    db_project = await import_annotation_project(
        session,
        example_annotation_project_path,
        imported_by=user,
    )

    project = await api.annotation_projects.get(session, db_project.uuid)

    # Has the correct number of annotation tags
    assert len(project.tags) == 11

    # Has the correct number of clip annotation notes
    _, count = await api.notes.get_sound_event_annotation_notes(
        session,
        limit=0,
        filters=[
            filters.SoundEventAnnotationNoteFilter.model_validate(
                dict(annotation_project=dict(eq=project.uuid))
            )
        ],
    )
    assert count == 4

    # Has the correct number of sound event annotation notes
    _, count = await api.notes.get_clip_annotation_notes(
        session,
        limit=0,
        filters=[
            filters.ClipAnnotationNoteFilter.model_validate(
                dict(annotation_project=dict(eq=project.uuid))
            )
        ],
    )
    assert count == 3
