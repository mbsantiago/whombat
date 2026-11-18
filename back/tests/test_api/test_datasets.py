"""Test suite for the datasets API module."""

import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, models, schemas
from whombat.core.storages.filesystem import LocalFilesystemStorage


def local_storage(base_dir: Path) -> schemas.DatasetStorageCreate:
    return schemas.DatasetStorageCreate(
        storage_type="local",
        config=schemas.LocalDatasetStorageConfigCreate(base_dir=base_dir),
    )


def test_create_storage_config_accepts_unavailable_absolute_root(
    tmp_path: Path,
) -> None:
    root = tmp_path / "unmounted"
    request = schemas.DatasetStorageCreate(
        config=schemas.LocalDatasetStorageConfigCreate(base_dir=root)
    )

    assert request.config.base_dir == root
    assert request.to_config().model_dump(mode="json") == {
        "storage_type": "local",
        "schema_version": 1,
        "base_dir": str(root),
    }


def test_create_storage_config_expands_home_alias(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    request = schemas.LocalDatasetStorageConfigCreate(base_dir=Path("~/audio"))

    assert request.base_dir == tmp_path / "audio"


def test_create_storage_config_rejects_relative_root() -> None:
    with pytest.raises(ValidationError):
        schemas.LocalDatasetStorageConfigCreate(base_dir=Path("relative"))


def test_create_storage_config_rejects_unsupported_version(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValidationError):
        schemas.LocalDatasetStorageConfigCreate.model_validate(
            {"base_dir": str(tmp_path), "schema_version": 2}
        )


def test_create_storage_config_rejects_mismatched_type(tmp_path: Path) -> None:
    config = schemas.LocalDatasetStorageConfigCreate(base_dir=tmp_path)
    with pytest.raises(ValidationError):
        schemas.DatasetStorageCreate.model_validate(
            {"storage_type": "remote", "config": config.model_dump()}
        )


def dataset_base_path(dataset: schemas.Dataset) -> Path:
    assert dataset.storage is not None
    return Path(dataset.storage.config.base_dir)


async def test_created_dataset_is_stored_in_the_database(
    session: AsyncSession,
    dataset: schemas.Dataset,
):
    """Test that a created dataset is stored in the database."""
    stmt = select(models.Dataset).where(models.Dataset.id == dataset.id)
    result = await session.execute(stmt)
    retrieved_dataset = result.unique().scalar_one_or_none()
    assert retrieved_dataset is not None
    assert retrieved_dataset.id == dataset.id
    assert retrieved_dataset.name == dataset.name
    assert retrieved_dataset.description == dataset.description


async def test_dataset_is_stored_with_relative_audio_dir(
    session: AsyncSession,
    audio_dir: Path,
):
    """Test that a dataset is stored with a relative audio dir."""
    dataset_audio_dir = audio_dir / "dataset_audio_dir"
    dataset_audio_dir.mkdir()
    # Creation stores metadata only; registration is a separate operation.
    dataset = await api.datasets.create(
        session,
        name="test_dataset",
        description="This is a test dataset.",
        storage=local_storage(dataset_audio_dir),
    )
    # Make sure the audio dir is stored as a relative path
    stmt = select(models.Dataset).where(models.Dataset.id == dataset.id)
    result = await session.execute(stmt)
    retrieved_dataset = result.unique().scalar_one_or_none()
    assert retrieved_dataset is not None
    assert retrieved_dataset.audio_dir == Path()


async def test_create_empty_dataset(session: AsyncSession, audio_dir: Path):
    """Test the creation of an empty dataset."""
    dataset_audio_dir = audio_dir / "dataset_audio_dir"
    dataset_audio_dir.mkdir()
    # Creation stores metadata only; registration is a separate operation.
    dataset = await api.datasets.create(
        session,
        name="test_dataset",
        description="This is a test dataset.",
        storage=local_storage(dataset_audio_dir),
    )
    assert isinstance(dataset, schemas.Dataset)
    assert dataset.name == "test_dataset"
    assert dataset.description == "This is a test dataset."


async def test_create_dataset_fails_if_name_is_not_unique(
    session: AsyncSession,
    audio_dir: Path,
):
    """Test that creating a dataset fails if the name is not unique."""
    audio_dir1 = audio_dir / "audio1"
    audio_dir2 = audio_dir / "audio2"
    audio_dir1.mkdir()
    audio_dir2.mkdir()
    # Creation stores metadata only; registration is a separate operation.
    await api.datasets.create(
        session,
        name="test_dataset",
        description="This is a test dataset.",
        storage=local_storage(audio_dir1),
    )
    with pytest.raises(exceptions.DuplicateObjectError):
        # Creation stores metadata only; registration is a separate operation.
        await api.datasets.create(
            session,
            name="test_dataset",
            description="This is a test dataset.",
            storage=local_storage(audio_dir2),
        )


async def test_get_dataset_by_uuid(
    session: AsyncSession, dataset: schemas.Dataset
):
    """Test getting a dataset by UUID."""
    retrieved_dataset = await api.datasets.get(session, dataset.uuid)
    assert isinstance(retrieved_dataset, schemas.Dataset)
    assert retrieved_dataset.id == dataset.id


async def test_get_dataset_by_uuid_fails_when_uuid_does_not_exist(
    session: AsyncSession,
):
    """Test that getting a dataset by UUID fails when nonexisting."""
    with pytest.raises(exceptions.NotFoundError):
        await api.datasets.get(session, uuid.uuid4())


async def test_get_dataset_by_name(
    session: AsyncSession, dataset: schemas.Dataset
):
    """Test getting a dataset by name."""
    retrieved_dataset = await api.datasets.get_by_name(session, dataset.name)
    assert isinstance(retrieved_dataset, schemas.Dataset)
    assert retrieved_dataset.id == dataset.id


async def test_get_dataset_by_name_fails_when_name_does_not_exist(
    session: AsyncSession,
):
    """Test that getting a dataset by name fails when nonexisting."""
    with pytest.raises(exceptions.NotFoundError):
        await api.datasets.get_by_name(
            session,
            name="nonexisting_dataset",
        )


async def test_get_dataset_by_audio_dir(
    session: AsyncSession, dataset: schemas.Dataset
):
    """Test getting a dataset by audio directory."""
    retrieved_dataset = await api.datasets.get_by_audio_dir(
        session, dataset.audio_dir
    )
    assert isinstance(retrieved_dataset, schemas.Dataset)
    assert retrieved_dataset.id == dataset.id


async def test_get_dataset_by_audio_dir_fails_when_audio_dir_does_not_exist(
    session: AsyncSession,
    audio_dir: Path,
):
    """Test getting a dataset by audio_dir fails if does not exist."""
    with pytest.raises(exceptions.NotFoundError):
        await api.datasets.get_by_audio_dir(
            session,
            audio_dir=Path("nonexisting_audio_dir"),
        )


async def test_get_datasets(session: AsyncSession, audio_dir: Path):
    """Test getting all datasets."""
    # Arrange
    audio_dir_1 = audio_dir / "audio_1"
    audio_dir_1.mkdir()
    # Creation stores metadata only; registration is a separate operation.
    dataset1 = await api.datasets.create(
        session,
        name="test_dataset_1",
        description="This is a test dataset.",
        storage=local_storage(audio_dir_1),
    )
    audio_dir_2 = audio_dir / "audio_2"
    audio_dir_2.mkdir()
    # Creation stores metadata only; registration is a separate operation.
    dataset2 = await api.datasets.create(
        session,
        name="test_dataset_2",
        description="This is a test dataset.",
        storage=local_storage(audio_dir_2),
    )

    # Act
    retrieved_datasets, _ = await api.datasets.get_many(session)

    # Assert
    assert isinstance(retrieved_datasets, list)
    assert len(retrieved_datasets) == 2
    assert {dataset.id for dataset in retrieved_datasets} == {
        dataset1.id,
        dataset2.id,
    }

    # Act (with limit)
    retrieved_datasets, _ = await api.datasets.get_many(session, limit=1)

    # Assert
    assert isinstance(retrieved_datasets, list)
    assert len(retrieved_datasets) == 1
    assert dataset2 in retrieved_datasets

    # Act (with offset)
    retrieved_datasets, _ = await api.datasets.get_many(session, offset=1)
    assert isinstance(retrieved_datasets, list)
    assert len(retrieved_datasets) == 1
    assert dataset1 in retrieved_datasets


async def test_update_dataset_name(
    session: AsyncSession, dataset: schemas.Dataset
):
    """Test updating a dataset's name."""
    assert dataset.name != "updated_dataset"
    updated_dataset = await api.datasets.update(
        session,
        dataset,
        data=schemas.DatasetUpdate(name="updated_dataset"),
    )
    assert isinstance(updated_dataset, schemas.Dataset)
    assert updated_dataset.name == "updated_dataset"


async def test_update_dataset_description(
    session: AsyncSession,
    dataset: schemas.Dataset,
):
    """Test updating a dataset's description."""
    updated_dataset = await api.datasets.update(
        session,
        dataset,
        data=schemas.DatasetUpdate(
            description="This is an updated test dataset."
        ),
    )
    assert isinstance(updated_dataset, schemas.Dataset)
    assert updated_dataset.description == "This is an updated test dataset."


async def test_delete_dataset(session: AsyncSession, dataset: schemas.Dataset):
    """Test deleting a dataset."""
    await api.datasets.delete(session, dataset)
    with pytest.raises(exceptions.NotFoundError):
        await api.datasets.get(session, dataset.uuid)


async def test_get_dataset_files(
    session: AsyncSession,
    dataset: schemas.Dataset,
    audio_dir: Path,
):
    """Test getting a dataset's files."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)

    audio_file_1 = dataset_audio_dir / "audio_file_1.wav"
    audio_file_1.touch()
    audio_file_2 = dataset_audio_dir / "audio_file_2.wav"
    audio_file_2.touch()

    # Act
    retrieved_files = await api.datasets.get_state(
        session,
        dataset,
        audio_dir=dataset_audio_dir,
    )

    # Assert
    assert isinstance(retrieved_files, list)
    assert len(retrieved_files) == 2

    assert {audio_file.path for audio_file in retrieved_files} == {
        Path("audio_file_1.wav"),
        Path("audio_file_2.wav"),
    }


async def test_get_dataset_files_with_existing_files(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test getting a dataset's files when some files already exist."""
    dataset_audio_dir = dataset_base_path(dataset)
    path = random_wav_factory(dataset_audio_dir / "audio_file.wav")
    recording = await api.recordings.create(
        session,
        path=path,
        audio_dir=dataset_audio_dir,
    )

    await api.datasets.add_recording(
        session,
        dataset,
        recording,
    )

    retrieved_files = await api.datasets.get_state(
        session,
        dataset,
        audio_dir=dataset_audio_dir,
    )

    assert len(retrieved_files) == 1
    assert retrieved_files[0].state == schemas.FileState.REGISTERED


async def test_get_dataset_files_with_missing_files(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test getting a dataset's files when some files are missing."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path = random_wav_factory(dataset_audio_dir / "audio_file.wav")

    recording = await api.recordings.create(
        session,
        path=path,
        audio_dir=dataset_audio_dir,
    )

    # add the recording to the dataset
    await api.datasets.add_recording(
        session,
        dataset,
        recording,
    )

    # delete the file
    path.unlink()

    # Act
    retrieved_files = await api.datasets.get_state(
        session,
        dataset,
        audio_dir=dataset_audio_dir,
    )

    assert isinstance(retrieved_files, list)
    assert len(retrieved_files) == 1
    assert retrieved_files[0].state == schemas.FileState.MISSING


async def test_add_recording_to_dataset(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding a recording to a dataset."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    audio_file = random_wav_factory(path=dataset_audio_dir / "audio_file.wav")

    recording = await api.recordings.create(
        session,
        path=audio_file,
        audio_dir=dataset_audio_dir,
    )

    # Act
    await api.datasets.add_recording(session, dataset, recording)

    # Assert
    # Make sure the recording was added to the dataset
    query = select(models.DatasetRecording).where(
        models.DatasetRecording.dataset_id == dataset.id,
        models.DatasetRecording.recording_id == recording.id,
    )
    result = await session.execute(query)
    dataset_recording = result.unique().scalar_one_or_none()
    assert dataset_recording is not None


async def test_get_dataset_recordings(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test getting a dataset's recordings."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path_1 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_1.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_1 = await api.recordings.create(
        session,
        path=path_1,
        audio_dir=dataset_audio_dir,
    )

    path_2 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_2.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_2 = await api.recordings.create(
        session,
        path=path_2,
        audio_dir=dataset_audio_dir,
    )

    await api.datasets.add_recording(session, dataset, recording_1)
    await api.datasets.add_recording(session, dataset, recording_2)

    # Act
    retrieved_recordings, _ = await api.datasets.get_recordings(
        session, dataset
    )

    # Assert
    assert isinstance(retrieved_recordings, list)
    assert len(retrieved_recordings) == 2
    assert isinstance(retrieved_recordings[0], schemas.Recording)
    assert isinstance(retrieved_recordings[1], schemas.Recording)
    assert retrieved_recordings[0].path == recording_2.path
    assert retrieved_recordings[1].path == recording_1.path


async def test_add_file_to_dataset(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding a file to a dataset."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path = random_wav_factory(
        path=dataset_audio_dir / "audio_file.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )

    # Act
    await api.datasets.add_file(
        session,
        dataset,
        path=path,
        audio_dir=dataset_audio_dir,
    )

    # Assert
    # Make sure the recording was created
    query = select(models.Recording).where(
        models.Recording.path == str(path.relative_to(dataset_audio_dir)),
    )
    result = await session.execute(query)
    assert result.scalars().first() is not None

    # Make sure the recording was added to the dataset
    recording_list, _ = await api.datasets.get_recordings(session, dataset)

    assert len(recording_list) == 1
    assert recording_list[0].path == path.relative_to(dataset_audio_dir)


async def test_add_file_to_dataset_fails_if_file_not_in_audio_dir(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding a file to a dataset fails if not in audio dir."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    other_dir = dataset_audio_dir.parent / "other_dir"
    other_dir.mkdir()
    path = random_wav_factory(
        path=other_dir / "audio_file.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )

    # Act
    with pytest.raises(ValueError):
        await api.datasets.add_file(
            session,
            dataset,
            path=path,
            audio_dir=dataset_audio_dir,
        )


async def test_add_file_to_dataset_with_existing_recording(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding a file to a dataset that already exists in the dataset."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path = random_wav_factory(
        path=dataset_audio_dir / "audio_file.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )

    await api.recordings.create(
        session, path=path, audio_dir=dataset_audio_dir
    )

    # Act
    await api.datasets.add_file(
        session,
        dataset,
        path=path,
        audio_dir=dataset_audio_dir,
    )

    # Assert
    recording_list, _ = await api.datasets.get_recordings(session, dataset)

    assert len(recording_list) == 1
    assert recording_list[0].path == path.relative_to(dataset_audio_dir)


async def test_add_recordings_to_dataset(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding multiple recordings to a dataset."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path_1 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_1.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_1 = await api.recordings.create(
        session,
        path=path_1,
        audio_dir=dataset_audio_dir,
    )

    path_2 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_2.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_2 = await api.recordings.create(
        session,
        path=path_2,
        audio_dir=dataset_audio_dir,
    )

    # Act
    added_paths = await api.datasets.add_recordings(
        session,
        dataset,
        [recording_1, recording_2],
    )

    # Assert
    assert len(added_paths) == 2
    assert added_paths[0].path == path_1.relative_to(dataset_audio_dir)
    assert added_paths[1].path == path_2.relative_to(dataset_audio_dir)


async def test_add_recordings_to_dataset_ignores_files_not_in_audio_dir(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding recordings to a dataset ignores files not in audio dir."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    other_dir = dataset_audio_dir.parent / "other_dir"
    other_dir.mkdir()

    path_1 = random_wav_factory(path=dataset_audio_dir / "audio_file_1.wav")
    recording_1 = await api.recordings.create(
        session,
        path=path_1,
        audio_dir=dataset_audio_dir,
    )

    path_2 = random_wav_factory(path=other_dir / "audio_file_2.wav")
    recording_2 = await api.recordings.create(
        session,
        path=path_2,
        audio_dir=other_dir,
    )

    # Act
    added_paths = await api.datasets.add_recordings(
        session,
        dataset,
        [recording_1, recording_2],
    )

    # Assert
    assert len(added_paths) == 1
    assert added_paths[0].path == path_1.relative_to(dataset_audio_dir)


async def test_add_recordings_to_dataset_ignores_duplicate_recordings(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding recordings to a dataset ignores duplicate recordings."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path_1 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_1.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_1 = await api.recordings.create(
        session,
        path=path_1,
        audio_dir=dataset_audio_dir,
    )

    path_2 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_2.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_2 = await api.recordings.create(
        session,
        path=path_2,
        audio_dir=dataset_audio_dir,
    )

    # Act
    added_paths = await api.datasets.add_recordings(
        session,
        dataset,
        [recording_1, recording_2, recording_1],
    )

    # Assert
    assert len(added_paths) == 2
    assert added_paths[0].path == path_1.relative_to(dataset_audio_dir)
    assert added_paths[1].path == path_2.relative_to(dataset_audio_dir)


async def test_add_recordings_to_dataset_ignores_recordings_already_in_dataset(
    session: AsyncSession,
    dataset: schemas.Dataset,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
):
    """Test adding multiple recordings ignores already in dataset."""
    # Arrange
    dataset_audio_dir = dataset_base_path(dataset)
    path_1 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_1.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_1 = await api.recordings.create(
        session,
        path=path_1,
        audio_dir=dataset_audio_dir,
    )

    path_2 = random_wav_factory(
        path=dataset_audio_dir / "audio_file_2.wav",
        duration=1,
        samplerate=8000,
        channels=1,
    )
    recording_2 = await api.recordings.create(
        session,
        path=path_2,
        audio_dir=dataset_audio_dir,
    )

    await api.datasets.add_recording(
        session,
        dataset,
        recording_2,
    )

    # Act
    added_paths = await api.datasets.add_recordings(
        session,
        dataset,
        [recording_1, recording_2],
    )

    # Assert
    assert len(added_paths) == 1
    assert added_paths[0].path == path_1.relative_to(dataset_audio_dir)


async def test_create_dataset_does_not_register_existing_recordings(
    session: AsyncSession,
    random_wav_factory: Callable[..., Path],
    audio_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """Dataset creation persists storage without scanning existing files."""
    dataset_audio_dir = audio_dir / "audio"

    if dataset_audio_dir.exists():
        dataset_audio_dir.rmdir()

    dataset_audio_dir.mkdir()
    random_wav_factory(path=dataset_audio_dir / "audio_file_1.wav")

    subdirectory = dataset_audio_dir / "subdirectory"
    subdirectory.mkdir()
    random_wav_factory(path=subdirectory / "audio_file_2.wav")
    (dataset_audio_dir / "text_file.txt").touch()

    def fail_on_scan(self: LocalFilesystemStorage) -> list[str]:
        raise AssertionError("Dataset creation scanned storage")

    monkeypatch.setattr(LocalFilesystemStorage, "list_locators", fail_on_scan)

    # Creation stores metadata only; registration is a separate operation.
    dataset = await api.datasets.create(
        session,
        name="test_dataset",
        description="This is a test dataset.",
        storage=local_storage(dataset_audio_dir),
    )

    assert isinstance(dataset, schemas.Dataset)
    assert dataset.audio_dir == Path()
    assert dataset.name == "test_dataset"
    assert dataset.description == "This is a test dataset."
    assert dataset.storage is not None
    assert dataset.storage.config.base_dir == dataset_audio_dir

    dataset_recordings, total = await api.datasets.get_recordings(
        session, dataset
    )
    assert dataset_recordings == []
    assert total == 0
    all_recordings, total = await api.recordings.get_many(session)
    assert all_recordings == []
    assert total == 0


async def test_create_dataset_with_unavailable_root(
    session: AsyncSession, tmp_path: Path
) -> None:
    root = tmp_path / "unavailable"

    # Creation stores metadata only; registration is a separate operation.
    dataset = await api.datasets.create(
        session, name="unavailable", storage=local_storage(root)
    )

    assert dataset.storage is not None
    assert dataset.storage.config.base_dir == root
    stmt = select(models.DatasetStorage).where(
        models.DatasetStorage.dataset_id == dataset.id
    )
    result = await session.execute(stmt)
    stored = result.scalar_one()
    assert stored.config == {
        "storage_type": "local",
        "schema_version": 1,
        "base_dir": str(root),
    }


async def test_create_dataset_remains_in_caller_transaction(
    session: AsyncSession, tmp_path: Path
) -> None:
    # Creation stores metadata only; registration is a separate operation.
    dataset = await api.datasets.create(
        session, name="rollback", storage=local_storage(tmp_path)
    )
    assert session.in_transaction()

    await session.rollback()

    dataset_result = await session.execute(
        select(models.Dataset).where(models.Dataset.id == dataset.id)
    )
    storage_result = await session.execute(
        select(models.DatasetStorage).where(
            models.DatasetStorage.dataset_id == dataset.id
        )
    )
    assert dataset_result.scalar_one_or_none() is None
    assert storage_result.scalar_one_or_none() is None


async def test_exported_datasets_paths_are_not_absolute(
    session: AsyncSession,
    example_data_dir: Path,
):
    example_dataset = example_data_dir / "example_dataset.json"
    assert example_dataset.is_file()

    audio_dir = example_data_dir / "audio"
    assert audio_dir.is_dir()

    whombat_dataset = await api.datasets.import_dataset(
        session,
        example_dataset,
        dataset_audio_dir=audio_dir,
        audio_dir=example_data_dir,
    )
    exported = await api.datasets.export_dataset(session, whombat_dataset)

    for recording in exported.data.recordings or []:
        # Check that paths are not absolute (full paths)
        assert not recording.path.is_absolute()

        # Check that paths were exported relative to the dataset audio_dir
        assert (audio_dir / recording.path).is_file()


async def test_recording_is_deleted_if_it_does_not_belong_to_a_dataset(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_recording: schemas.Recording,
):
    await api.recordings.get(session, dataset_recording.uuid)

    await api.datasets.delete(session, dataset)

    with pytest.raises(exceptions.NotFoundError):
        await api.recordings.get(session, dataset_recording.uuid)


async def test_recordings_belonging_to_multiple_datastes_are_not_deleted(
    session: AsyncSession,
    dataset_recording: schemas.Recording,
    audio_dir: Path,
    dataset_dir: Path,
):
    await api.recordings.get(session, dataset_recording.uuid)

    # Creation stores metadata only; registration is a separate operation.
    dataset2 = await api.datasets.create(
        session,
        name="other_dataset",
        description="other dataset",
        storage=local_storage(dataset_dir),
    )

    await api.datasets.add_recording(session, dataset2, dataset_recording)

    await api.recordings.get(session, dataset_recording.uuid)
