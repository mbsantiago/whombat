"""Test suite for the datasets API module."""

import json
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError
from soundevent import data
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, models, schemas
from whombat.core.db import exceptions as db_exceptions
from whombat.core.encryption import EncryptionConfigurationError, decrypt
from whombat.core.metadata import hash_stream
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageConfigurationError,
    StorageUnavailableError,
)
from whombat.core.storages.filesystem import (
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
)
from whombat.core.storages.s3 import (
    S3DatasetStorage,
    S3DatasetStorageConfig,
    S3DatasetStorageSecrets,
)


def local_storage(base_dir: Path) -> schemas.DatasetStorageCreate:
    return schemas.DatasetStorageCreate(
        config={
            "storage_type": "local",
            "schema_version": 1,
            "base_dir": base_dir,
        },
        secrets=None,
    )


def dataset_base_path(dataset: schemas.Dataset) -> Path:
    assert dataset.storage is not None
    return Path(str(dataset.storage.config["base_dir"]))


def storage_create(config, secrets=None) -> schemas.DatasetStorageCreate:
    return schemas.DatasetStorageCreate(config=config, secrets=secrets)


class TestDatasetStorageConfig:
    def test_create_storage_config_accepts_backend_models(
        self,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        storage = schemas.DatasetStorageCreate(
            config=s3_config,
            secrets=s3_secrets,
        )

        assert storage.config == s3_config.model_dump(mode="json")
        assert storage.secrets == dict(s3_secrets)

    def test_create_storage_config_requires_config(self) -> None:
        with pytest.raises(ValidationError):
            schemas.DatasetStorageCreate.model_validate({})

    def test_create_storage_config_rejects_null_config(self) -> None:
        with pytest.raises(ValidationError):
            schemas.DatasetStorageCreate.model_validate({"config": None})

    def test_create_storage_config_accepts_unavailable_absolute_root(
        self, tmp_path: Path
    ) -> None:
        root = tmp_path / "unmounted"
        request = local_storage(root)

        assert request.config["base_dir"] == str(root)
        assert "storage_type" not in request.model_dump()

    def test_create_storage_config_expands_home_alias(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("USERPROFILE", str(tmp_path))
        request = local_storage(Path("~/audio"))

        assert request.config["base_dir"] == str(tmp_path / "audio")

    def test_create_storage_config_rejects_relative_root(self) -> None:
        with pytest.raises(ValidationError):
            local_storage(Path("relative"))

    def test_create_storage_config_rejects_unsupported_version(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(ValidationError):
            schemas.DatasetStorageCreate(
                config={
                    "storage_type": "local",
                    "schema_version": 2,
                    "base_dir": tmp_path,
                }
            )

    def test_create_storage_config_rejects_outer_storage_type(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(ValidationError):
            schemas.DatasetStorageCreate.model_validate(
                {
                    "storage_type": "local",
                    "config": {
                        "storage_type": "local",
                        "schema_version": 1,
                        "base_dir": tmp_path,
                    },
                }
            )


class TestCreateAndRegisterRecordings:
    async def test_registers_valid_audio_after_an_invalid_file(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "recordings"
        root.mkdir()
        (root / "bad.wav").write_bytes(b"invalid audio")
        random_wav_factory(path=root / "nested" / "good.wav")

        dataset, report = await api.datasets.create_and_register_recordings(
            session, name="scanned", storage=local_storage(root)
        )

        (entry,) = report.registered
        assert entry.locator == "nested/good.wav"
        recordings, count = await api.datasets.get_recordings(session, dataset)
        assert count == 1
        assert recordings[0].uuid == entry.recording.uuid

    async def test_reports_unreadable_audio(
        self,
        session: AsyncSession,
        tmp_path: Path,
    ) -> None:
        (tmp_path / "bad.wav").write_bytes(b"invalid audio")

        _, report = await api.datasets.create_and_register_recordings(
            session, name="scanned", storage=local_storage(tmp_path)
        )

        (failure,) = report.failures
        assert failure.locator == "bad.wav"
        assert failure.code == "unreadable_audio"

    async def test_caller_rollback_undoes_the_workflow(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "recordings"
        random_wav_factory(path=root / "good.wav")
        _, report = await api.datasets.create_and_register_recordings(
            session, name="scanned", storage=local_storage(root)
        )
        assert report.counts.registered == 1

        await session.rollback()

        _, dataset_count = await api.datasets.get_many(session)
        _, recording_count = await api.recordings.get_many(session)
        assert dataset_count == recording_count == 0

    async def test_unavailable_root_leaves_no_dataset(
        self,
        session: AsyncSession,
        tmp_path: Path,
    ) -> None:
        with pytest.raises(StorageUnavailableError):
            await api.datasets.create_and_register_recordings(
                session,
                name="scanned",
                storage=local_storage(tmp_path / "offline"),
            )

        await session.commit()

        _, count = await api.datasets.get_many(session)
        assert count == 0


async def recording_folder_tags(
    session: AsyncSession, recording: schemas.Recording
) -> list[tuple[str, str]]:
    """Return the (key, value) tags attached to a recording."""
    result = await session.execute(
        select(models.Tag.key, models.Tag.value)
        .join(models.RecordingTag, models.RecordingTag.tag_id == models.Tag.id)
        .where(models.RecordingTag.recording_id == recording.id)
        .order_by(models.Tag.key, models.Tag.value)
    )
    return [(key, value) for key, value in result.tuples()]


class TestIncludeSubfolders:
    async def test_can_skip_subfolders(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "recordings"
        random_wav_factory(path=root / "root.wav")
        random_wav_factory(path=root / "nested" / "nested.wav")

        dataset, report = await api.datasets.create_and_register_recordings(
            session,
            name="flat",
            storage=local_storage(root),
            include_subfolders=False,
        )

        (entry,) = report.registered
        assert entry.locator == "root.wav"
        _, count = await api.datasets.get_recordings(session, dataset)
        assert count == 1

    async def test_registers_nested_audio_by_default(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "recordings"
        random_wav_factory(path=root / "root.wav")
        random_wav_factory(path=root / "nested" / "nested.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session, name="recursive", storage=local_storage(root)
        )

        assert {entry.locator for entry in report.registered} == {
            "root.wav",
            "nested/nested.wav",
        }


class TestTagRecordingsByFolder:
    async def test_tags_with_the_first_folder_below_the_root(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "recordings"
        random_wav_factory(path=root / "root.wav")
        random_wav_factory(path=root / "birds" / "one.wav")
        random_wav_factory(path=root / "birds" / "night" / "two.wav")
        random_wav_factory(path=root / "mammals" / "three.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session,
            name="tagged",
            storage=local_storage(root),
            tag_recordings_by_folder=True,
        )

        tags = {
            entry.locator: await recording_folder_tags(
                session, entry.recording
            )
            for entry in report.registered
        }
        assert tags == {
            "root.wav": [],
            "birds/one.wav": [("folder", "birds")],
            "birds/night/two.wav": [("folder", "birds")],
            "mammals/three.wav": [("folder", "mammals")],
        }
        assert report.folder_tag_warning is None

    async def test_does_not_tag_by_default(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "recordings"
        random_wav_factory(path=root / "birds" / "one.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session, name="untagged", storage=local_storage(root)
        )

        (entry,) = report.registered
        assert await recording_folder_tags(session, entry.recording) == []
        assert report.folder_tag_warning is None

    async def test_warns_when_no_recording_is_in_a_subfolder(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "flat"
        random_wav_factory(path=root / "root.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session,
            name="flat",
            storage=local_storage(root),
            tag_recordings_by_folder=True,
        )

        assert report.folder_tag_warning is not None
        assert "No folder tags were added" in report.folder_tag_warning

    async def test_warns_when_every_recording_gets_the_same_tag(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "repository"
        random_wav_factory(path=root / "recordings" / "birds" / "one.wav")
        random_wav_factory(path=root / "recordings" / "mammals" / "two.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session,
            name="too-high",
            storage=local_storage(root),
            tag_recordings_by_folder=True,
        )

        assert report.folder_tag_warning is not None
        assert "folder:recordings" in report.folder_tag_warning

    async def test_skips_content_found_under_different_folders(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "ambiguous"
        original = random_wav_factory(path=root / "first" / "one.wav")
        (root / "second").mkdir()
        shutil.copy(original, root / "second" / "two.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session,
            name="ambiguous",
            storage=local_storage(root),
            tag_recordings_by_folder=True,
        )

        (entry,) = report.registered
        (duplicate,) = report.duplicates
        assert duplicate.retained_locator == entry.locator
        assert await recording_folder_tags(session, entry.recording) == []
        assert report.folder_tag_warning is not None
        assert "different folders" in report.folder_tag_warning

    async def test_tags_content_duplicated_inside_one_folder(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "duplicates"
        original = random_wav_factory(path=root / "birds" / "a.wav")
        shutil.copy(original, root / "birds" / "b.wav")
        random_wav_factory(path=root / "mammals" / "c.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session,
            name="duplicates",
            storage=local_storage(root),
            tag_recordings_by_folder=True,
        )

        assert len(report.duplicates) == 1
        tags = {
            entry.locator: await recording_folder_tags(
                session, entry.recording
            )
            for entry in report.registered
        }
        assert tags == {
            "birds/a.wav": [("folder", "birds")],
            "mammals/c.wav": [("folder", "mammals")],
        }

    async def test_tags_recordings_already_known_from_another_dataset(
        self,
        session: AsyncSession,
        random_wav_factory: Callable[..., Path],
        tmp_path: Path,
    ) -> None:
        first_root = tmp_path / "first"
        original = random_wav_factory(path=first_root / "outside.wav")
        await api.datasets.create_and_register_recordings(
            session, name="first", storage=local_storage(first_root)
        )
        second_root = tmp_path / "second"
        (second_root / "background").mkdir(parents=True)
        shutil.copy(original, second_root / "background" / "copy.wav")

        _, report = await api.datasets.create_and_register_recordings(
            session,
            name="second",
            storage=local_storage(second_root),
            tag_recordings_by_folder=True,
        )

        (entry,) = report.registered
        assert entry.locator == "background/copy.wav"
        assert await recording_folder_tags(session, entry.recording) == [
            ("folder", "background")
        ]


class TestCreate:
    async def test_created_dataset_is_stored_in_the_database(
        self,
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

    async def test_create_empty_dataset(
        self, session: AsyncSession, audio_dir: Path
    ):
        """Test the creation of an empty dataset."""
        dataset_audio_dir = audio_dir / "dataset_audio_dir"
        dataset_audio_dir.mkdir()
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
        self,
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
        with pytest.raises(db_exceptions.DuplicateObjectError):
            # Creation stores metadata only; registration is a separate operation.
            await api.datasets.create(
                session,
                name="test_dataset",
                description="This is a test dataset.",
                storage=local_storage(audio_dir2),
            )

    async def test_create_dataset_does_not_register_existing_recordings(
        self,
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

        def fail_on_scan(_self: LocalFilesystemStorage) -> list[str]:
            raise AssertionError("Dataset creation scanned storage")

        monkeypatch.setattr(
            LocalFilesystemStorage, "list_locators", fail_on_scan
        )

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
        assert dataset.storage is not None
        assert dataset.storage.config["storage_type"] == "local"
        assert (
            Path(str(dataset.storage.config["base_dir"])) == dataset_audio_dir
        )

        dataset_recordings, total = await api.datasets.get_recordings(
            session, dataset
        )
        assert dataset_recordings == []
        assert total == 0
        all_recordings, total = await api.recordings.get_many(session)
        assert all_recordings == []
        assert total == 0

    async def test_create_dataset_with_unavailable_root(
        self, session: AsyncSession, tmp_path: Path
    ) -> None:
        root = tmp_path / "unavailable"

        dataset = await api.datasets.create(
            session, name="unavailable", storage=local_storage(root)
        )

        assert dataset.storage is not None
        assert dataset.storage.config["storage_type"] == "local"
        assert Path(str(dataset.storage.config["base_dir"])) == root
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
        self, session: AsyncSession, tmp_path: Path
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


class TestGet:
    async def test_get_dataset_by_uuid(
        self, session: AsyncSession, dataset: schemas.Dataset
    ):
        """Test getting a dataset by UUID."""
        retrieved_dataset = await api.datasets.get(session, dataset.uuid)
        assert isinstance(retrieved_dataset, schemas.Dataset)
        assert retrieved_dataset.id == dataset.id

    async def test_get_dataset_by_uuid_fails_when_uuid_does_not_exist(
        self,
        session: AsyncSession,
    ):
        """Test that getting a dataset by UUID fails when nonexisting."""
        with pytest.raises(exceptions.NotFoundError):
            await api.datasets.get(session, uuid.uuid4())


class TestGetByName:
    async def test_get_dataset_by_name(
        self, session: AsyncSession, dataset: schemas.Dataset
    ):
        """Test getting a dataset by name."""
        retrieved_dataset = await api.datasets.get_by_name(
            session, dataset.name
        )
        assert isinstance(retrieved_dataset, schemas.Dataset)
        assert retrieved_dataset.id == dataset.id

    async def test_get_dataset_by_name_fails_when_name_does_not_exist(
        self,
        session: AsyncSession,
    ):
        """Test that getting a dataset by name fails when nonexisting."""
        with pytest.raises(exceptions.NotFoundError):
            await api.datasets.get_by_name(
                session,
                name="nonexisting_dataset",
            )


class TestGetMany:
    @pytest.fixture
    async def two_datasets(
        self, session: AsyncSession, audio_dir: Path
    ) -> tuple[schemas.Dataset, schemas.Dataset]:
        first = await api.datasets.create(
            session, name="first", storage=local_storage(audio_dir / "first")
        )
        second = await api.datasets.create(
            session, name="second", storage=local_storage(audio_dir / "second")
        )
        return first, second

    async def test_returns_all_datasets(
        self,
        session: AsyncSession,
        two_datasets: tuple[schemas.Dataset, schemas.Dataset],
    ) -> None:
        retrieved, total = await api.datasets.get_many(session)

        assert total == 2
        assert {item.id for item in retrieved} == {
            dataset.id for dataset in two_datasets
        }

    async def test_limit(
        self,
        session: AsyncSession,
        two_datasets: tuple[schemas.Dataset, schemas.Dataset],
    ) -> None:
        _, second = two_datasets

        retrieved, _ = await api.datasets.get_many(session, limit=1)

        assert [item.id for item in retrieved] == [second.id]

    async def test_offset(
        self,
        session: AsyncSession,
        two_datasets: tuple[schemas.Dataset, schemas.Dataset],
    ) -> None:
        first, _ = two_datasets

        retrieved, _ = await api.datasets.get_many(session, offset=1)

        assert [item.id for item in retrieved] == [first.id]


class TestUpdate:
    async def test_update_dataset_name(
        self, session: AsyncSession, dataset: schemas.Dataset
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
        self,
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
        assert (
            updated_dataset.description == "This is an updated test dataset."
        )


class TestFromSoundevent:
    async def test_imports_soundevent_dataset_into_local_storage(
        self, session: AsyncSession, dataset_dir: Path
    ):
        imported = await api.datasets.from_soundevent(
            session, data.Dataset(name="imported"), dataset_dir
        )

        assert imported.name == "imported"
        assert imported.storage is not None
        assert imported.storage.config["storage_type"] == "local"
        assert Path(str(imported.storage.config["base_dir"])) == dataset_dir


class TestExportDataset:
    async def test_exported_datasets_paths_are_not_absolute(
        self,
        session: AsyncSession,
        example_data_dir: Path,
    ):
        example_dataset = example_data_dir / "example_dataset.json"
        assert example_dataset.is_file()

        audio_dir = example_data_dir / "audio"
        assert audio_dir.is_dir()

        report = await api.datasets.import_dataset(
            session,
            example_dataset,
            storage_config=LocalDatasetStorageConfig(base_dir=audio_dir),
        )
        assert report.dataset is not None
        exported = await api.datasets.export_dataset(session, report.dataset)

        for recording in exported.data.recordings or []:
            # Check that paths are not absolute (full paths)
            assert not recording.path.is_absolute()

            # Check that paths were exported relative to the dataset audio_dir
            assert (audio_dir / recording.path).is_file()


class TestGetState:
    async def test_reports_unregistered_files(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        root = dataset_base_path(dataset)
        (root / "audio_file_1.wav").touch()
        (root / "audio_file_2.wav").touch()

        state = await api.datasets.get_state(session, dataset)

        assert {item.path for item in state} == {
            "audio_file_1.wav",
            "audio_file_2.wav",
        }
        assert all(
            item.state == schemas.FileState.UNREGISTERED for item in state
        )

    async def test_reports_registered_files(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(dataset_base_path(dataset) / "audio_file.wav")
        await api.datasets.register_recording(
            session, dataset, "audio_file.wav"
        )

        state = await api.datasets.get_state(session, dataset)

        assert [(item.path, item.state) for item in state] == [
            ("audio_file.wav", schemas.FileState.REGISTERED)
        ]

    async def test_reports_missing_files(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        path = random_wav_factory(
            dataset_base_path(dataset) / "audio_file.wav"
        )
        await api.datasets.register_recording(
            session, dataset, "audio_file.wav"
        )
        path.unlink()

        state = await api.datasets.get_state(session, dataset)

        assert [(item.path, item.state) for item in state] == [
            ("audio_file.wav", schemas.FileState.MISSING)
        ]

    async def test_uses_configured_storage_root(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        root = tmp_path / "other-root"
        root.mkdir()
        (root / "unregistered.wav").touch()
        await api.datasets.update_storage_config(
            session, dataset, LocalDatasetStorageConfig(base_dir=root)
        )

        state = await api.datasets.get_state(session, dataset)

        assert [(item.path, item.state) for item in state] == [
            ("unregistered.wav", schemas.FileState.UNREGISTERED)
        ]


class TestRegisterRecording:
    async def test_register_recording_creates_dataset_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ):
        random_wav_factory(path=dataset_dir / "audio_file.wav")

        recording = await api.datasets.register_recording(
            session, dataset, "audio_file.wav"
        )

        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "audio_file.wav"
        recordings, count = await api.datasets.get_recordings(session, dataset)
        assert count == 1
        assert recordings[0].id == recording.id

    async def test_reads_from_dataset_storage(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        file = random_wav_factory(path=dataset_dir / "sample.wav")

        recording = await api.datasets.register_recording(
            session, dataset, str(file)
        )

        storage = await api.datasets.get_storage(session, dataset)
        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "sample.wav"
        with storage.open_recording(binding.path) as reader:
            assert hash_stream(reader) == recording.hash

    async def test_same_audio_in_two_datasets_shares_identity(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        first = random_wav_factory(path=dataset_dir / "first.wav")
        second_root = tmp_path / "second-dataset"
        second_root.mkdir()
        shutil.copy(first, second_root / "second.wav")
        other = await api.datasets.create(
            session, name="second", storage=local_storage(second_root)
        )

        first_recording = await api.datasets.register_recording(
            session, dataset, "first.wav"
        )

        second_recording = await api.datasets.register_recording(
            session, other, "second.wav"
        )

        assert first_recording.id == second_recording.id
        bindings = (
            await session.execute(
                select(
                    models.DatasetRecording.dataset_id,
                    models.DatasetRecording.path,
                ).where(
                    models.DatasetRecording.recording_id == first_recording.id
                )
            )
        ).all()
        assert set(bindings) == {
            (dataset.id, "first.wav"),
            (other.id, "second.wav"),
        }

    async def test_retry_keeps_first_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        first = random_wav_factory(path=dataset_dir / "first.wav")
        shutil.copy(first, dataset_dir / "copy.wav")
        recording = await api.datasets.register_recording(
            session, dataset, "first.wav"
        )

        repeated = await api.datasets.register_recording(
            session, dataset, "first.wav"
        )

        assert repeated.id == recording.id
        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.datasets.register_recording(session, dataset, "copy.wav")

    async def test_missing_and_unsafe_locators_raise(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        with pytest.raises(RecordingNotFoundError):
            await api.datasets.register_recording(
                session, dataset, "missing.wav"
            )
        with pytest.raises(InvalidLocatorError):
            await api.datasets.register_recording(
                session, dataset, "../outside.wav"
            )


class TestAddRecording:
    async def test_rejects_file_with_different_content(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        source = random_wav_factory(path=dataset_dir / "source.wav")
        random_wav_factory(path=dataset_dir / "different.wav")
        recording = await api.recordings.create_from_file(session, source)

        with pytest.raises(db_exceptions.DataIntegrityError, match="hash"):
            await api.datasets.add_recording(
                session, dataset, recording, "different.wav"
            )

        assert (
            await session.get(
                models.DatasetRecording, (dataset.id, recording.id)
            )
            is None
        )

    async def test_skips_file_check_when_requested(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        source = random_wav_factory(path=dataset_dir / "source.wav")
        recording = await api.recordings.create_from_file(session, source)

        await api.datasets.add_recording(
            session, dataset, recording, "unavailable.wav", verify=False
        )

        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "unavailable.wav"

    async def test_binds_existing_metadata_at_a_relative_path(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        file = random_wav_factory(path=dataset_dir / "sample.wav")
        recording = await api.recordings.create_from_file(session, file)

        await api.datasets.add_recording(
            session, dataset, recording, str(file)
        )

        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "sample.wav"

    async def test_retry_keeps_path_and_rejects_another(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        file = random_wav_factory(path=dataset_dir / "sample.wav")
        shutil.copy(file, dataset_dir / "copy.wav")
        recording = await api.recordings.create_from_file(session, file)
        await api.datasets.add_recording(
            session, dataset, recording, "sample.wav"
        )

        repeated = await api.datasets.add_recording(
            session, dataset, recording, "sample.wav"
        )
        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.datasets.add_recording(
                session, dataset, recording, "copy.wav"
            )

        assert repeated.id == recording.id
        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "sample.wav"


class TestAddRecordings:
    async def test_binds_trusted_locators_and_classifies_retries(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        first = await api.recordings.create_from_file(
            session, random_wav_factory(path=dataset_dir / "first.wav")
        )
        second = await api.recordings.create_from_file(
            session, random_wav_factory(path=dataset_dir / "second.wav")
        )

        report = await api.datasets.add_recordings(
            session,
            dataset,
            [
                (first, "unavailable.wav"),
                (first, "another.wav"),
                (first, "unavailable.wav"),
                (second, "../outside.wav"),
                (second, "second-unavailable.wav"),
            ],
        )

        assert report.counts == schemas.RegistrationCounts(2, 1, 1, 1)
        assert report.failures[0].code == "invalid_locator"
        assert report.failures[0].stage == "locator"
        assert report.duplicates[0].retained_locator == "unavailable.wav"
        first_binding = await session.get(
            models.DatasetRecording, (dataset.id, first.id)
        )
        second_binding = await session.get(
            models.DatasetRecording, (dataset.id, second.id)
        )
        assert first_binding is not None
        assert first_binding.path == "unavailable.wav"
        assert second_binding is not None
        assert second_binding.path == "second-unavailable.wav"

    async def test_binding_failure_keeps_other_bindings(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        good = await api.recordings.create_from_file(
            session, random_wav_factory(path=dataset_dir / "good.wav")
        )
        bad = await api.recordings.create_from_file(
            session, random_wav_factory(path=dataset_dir / "bad.wav")
        )
        await session.execute(
            text(
                "CREATE TRIGGER reject_binding BEFORE INSERT ON dataset_recording "
                "WHEN NEW.path = 'bad.wav' BEGIN "
                "SELECT RAISE(ABORT, 'injected binding failure'); END"
            )
        )

        report = await api.datasets.add_recordings(
            session, dataset, [(good, "good.wav"), (bad, "bad.wav")]
        )

        assert report.counts == schemas.RegistrationCounts(1, 0, 0, 1)
        assert report.failures[0].stage == "binding"
        assert report.failures[0].code == "data_integrity"
        assert await session.get(models.Recording, bad.id) is not None
        assert (
            await session.get(models.DatasetRecording, (dataset.id, good.id))
            is not None
        )


class TestUpdateRecordingPath:
    async def test_rejects_mismatched_file_without_changing_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "source.wav")
        random_wav_factory(path=dataset_dir / "different.wav")
        recording = await api.datasets.register_recording(
            session, dataset, "source.wav"
        )

        with pytest.raises(db_exceptions.DataIntegrityError, match="hash"):
            await api.datasets.update_recording_path(
                session, dataset, recording, "different.wav"
            )

        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "source.wav"

    async def test_skips_file_check_when_requested(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "source.wav")
        recording = await api.datasets.register_recording(
            session, dataset, "source.wav"
        )

        await api.datasets.update_recording_path(
            session, dataset, recording, "unavailable.wav", verify=False
        )

        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "unavailable.wav"

    async def test_changes_only_the_dataset_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        file = random_wav_factory(path=dataset_dir / "sample.wav")
        shutil.copy(file, dataset_dir / "moved.wav")
        recording = await api.datasets.register_recording(
            session, dataset, "sample.wav"
        )

        await api.datasets.update_recording_path(
            session, dataset, recording, str(dataset_dir / "moved.wav")
        )

        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "moved.wav"
        assert await session.get(models.Recording, recording.id) is not None


class TestRegisterRecordings:
    async def test_register_recordings_reports_duplicate_content_and_retry(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ):
        import shutil

        source = random_wav_factory(path=dataset_dir / "first.wav")
        shutil.copy(source, dataset_dir / "copy.wav")
        report = await api.datasets.register_recordings(
            session, dataset, ["first.wav", "copy.wav", "first.wav"]
        )
        assert report.counts == schemas.RegistrationCounts(1, 1, 1, 0)
        assert report.duplicates[0].retained_locator == "first.wav"
        assert (
            report.already_bound[0].recording == report.registered[0].recording
        )
        binding = await session.get(
            models.DatasetRecording,
            (dataset.id, report.registered[0].recording.id),
        )
        assert binding is not None
        assert binding.path == "first.wav"

    async def test_scan_retains_first_locator_and_reports_retries(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        first = random_wav_factory(path=dataset_dir / "b.wav")
        shutil.copy(first, dataset_dir / "a.wav")
        (dataset_dir / "bad.wav").write_bytes(b"invalid audio")

        initial = await api.datasets.scan_and_register_recordings(
            session, dataset
        )
        assert initial.counts == schemas.RegistrationCounts(1, 0, 1, 1)
        assert initial.registered[0].locator == "a.wav"
        assert initial.duplicates[0].locator == "b.wav"
        assert initial.duplicates[0].retained_locator == "a.wav"
        assert initial.failures[0].code == "unreadable_audio"

        retry = await api.datasets.scan_and_register_recordings(
            session, dataset
        )
        assert retry.counts == schemas.RegistrationCounts(0, 1, 1, 1)
        assert retry.already_bound[0].locator == "a.wav"
        assert retry.duplicates[0].retained_locator == "a.wav"

    async def test_bad_locator_keeps_valid_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "good.wav")

        report = await api.datasets.register_recordings(
            session, dataset, ["../outside.wav", "good.wav", "missing.wav"]
        )

        assert report.counts == schemas.RegistrationCounts(1, 0, 0, 2)
        assert {item.code for item in report.failures} == {
            "invalid_locator",
            "recording_not_found",
        }
        binding = await session.get(
            models.DatasetRecording,
            (dataset.id, report.registered[0].recording.id),
        )
        assert binding is not None
        assert binding.path == "good.wav"

    async def test_reports_failures_by_locator(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        (dataset_dir / "bad.wav").write_bytes(b"not audio")
        random_wav_factory(path=dataset_dir / "good.wav")

        report = await api.datasets.register_recordings(
            session,
            dataset,
            ["missing.wav", "../outside.wav", "bad.wav", "good.wav"],
        )

        assert {item.locator: item.code for item in report.failures} == {
            "missing.wav": "recording_not_found",
            "../outside.wav": "invalid_locator",
            "bad.wav": "unreadable_audio",
        }
        assert {item.locator for item in report.registered} == {"good.wav"}

    async def test_metadata_failure_keeps_other_bindings(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "good.wav")
        bad_file = random_wav_factory(path=dataset_dir / "bad.wav")
        with bad_file.open("rb") as reader:
            bad_hash = hash_stream(reader)
        await session.execute(
            text(
                "CREATE TRIGGER reject_bad_metadata BEFORE INSERT ON recording "
                f"WHEN NEW.hash = '{bad_hash}' BEGIN "
                "SELECT RAISE(ABORT, 'injected metadata failure'); END"
            )
        )

        report = await api.datasets.register_recordings(
            session, dataset, ["good.wav", "bad.wav"]
        )

        assert report.counts == schemas.RegistrationCounts(1, 0, 0, 1)
        assert report.failures[0].stage == "metadata"
        assert report.failures[0].code == "data_integrity"
        assert (
            await session.get(
                models.DatasetRecording,
                (dataset.id, report.registered[0].recording.id),
            )
            is not None
        )

    async def test_binding_failure_retains_global_metadata(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "good.wav")
        bad_file = random_wav_factory(path=dataset_dir / "bad.wav")
        with bad_file.open("rb") as reader:
            bad_hash = hash_stream(reader)
        await session.execute(
            text(
                "CREATE TRIGGER reject_bad_binding BEFORE INSERT ON dataset_recording "
                "WHEN NEW.path = 'bad.wav' BEGIN "
                "SELECT RAISE(ABORT, 'injected binding failure'); END"
            )
        )

        report = await api.datasets.register_recordings(
            session, dataset, ["good.wav", "bad.wav"]
        )

        assert report.counts == schemas.RegistrationCounts(1, 0, 0, 1)
        assert report.failures[0].code == "data_integrity"
        assert report.failures[0].stage == "binding"
        assert (
            await session.scalar(
                select(models.Recording.id).where(
                    models.Recording.hash == bad_hash
                )
            )
            is not None
        )
        assert (
            await session.get(
                models.DatasetRecording,
                (dataset.id, report.registered[0].recording.id),
            )
            is not None
        )

    async def test_caller_controls_transaction(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "sample.wav")
        report = await api.datasets.register_recordings(
            session, dataset, ["sample.wav"]
        )
        recording_id = report.registered[0].recording.id

        await session.rollback()

        assert await session.get(models.Recording, recording_id) is None


class TestGetRecording:
    async def test_finds_metadata_by_bound_locator(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        recording = await api.datasets.get_recording(
            session, dataset, "test_audio.wav"
        )
        assert recording.id == dataset_recording.id

    async def test_reports_unbound_locator(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        with pytest.raises(exceptions.NotFoundError):
            await api.datasets.get_recording(session, dataset, "unbound.wav")


class TestGetRecordingLocator:
    async def test_returns_bound_locator(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        locator = await api.datasets.get_recording_locator(
            session, dataset, dataset_recording
        )
        assert locator == "test_audio.wav"

    async def test_reports_unbound_recording(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        recording: schemas.Recording,
    ) -> None:
        with pytest.raises(exceptions.NotFoundError, match="binding"):
            await api.datasets.get_recording_locator(
                session, dataset, recording
            )


class TestGetStorage:
    async def test_loads_persisted_config(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
    ) -> None:
        storage = await api.datasets.get_storage(session, dataset)

        assert isinstance(storage, LocalFilesystemStorage)
        assert storage.config.base_dir == dataset_dir

    async def test_reports_missing_config(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        await session.delete(row)
        await session.flush()

        with pytest.raises(exceptions.NotFoundError):
            await api.datasets.get_storage(session, dataset)


@pytest.fixture
def encryption_key(monkeypatch: pytest.MonkeyPatch) -> str:
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", f'["{key}"]')
    return key


@pytest.fixture
def s3_config() -> S3DatasetStorageConfig:
    return S3DatasetStorageConfig(bucket="test-bucket", region="us-east-1")


@pytest.fixture
def s3_secrets() -> S3DatasetStorageSecrets:
    return S3DatasetStorageSecrets(
        access_key_id="test-access-key",
        secret_access_key="test-secret-key",
    )


class TestCreateStorageSecrets:
    async def test_create_s3_storage_encrypts_secrets_at_rest(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        row = await session.get(models.DatasetStorage, dataset.id)

        assert row is not None and row.secrets is not None
        assert "test-secret-key" not in row.secrets
        assert json.loads(decrypt(row.secrets)) == {
            "profile": None,
            "access_key_id": "test-access-key",
            "secret_access_key": "test-secret-key",
        }
        assert "test-secret-key" not in repr(dataset)
        assert "secrets" not in dataset.model_dump_json()

    async def test_local_storage_rejects_secrets(
        self, session: AsyncSession, tmp_path: Path
    ) -> None:
        with pytest.raises(ValidationError) as error:
            schemas.DatasetStorageCreate(
                config=local_storage(tmp_path).config,
                secrets={"token": "sensitive-token-value"},
            )

        assert "sensitive-token-value" not in str(error.value)

        _, count = await api.datasets.get_many(session)
        assert count == 0

    async def test_create_local_storage_keeps_secrets_null(
        self, session: AsyncSession, tmp_path: Path
    ) -> None:
        dataset = await api.datasets.create(
            session, name="local dataset", storage=local_storage(tmp_path)
        )
        row = await session.get(models.DatasetStorage, dataset.id)

        assert row is not None and row.secrets is None
        assert isinstance(
            await api.datasets.get_storage(session, dataset),
            LocalFilesystemStorage,
        )

    async def test_invalid_key_fails_before_create_persists(
        self,
        session: AsyncSession,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", "not-json")

        with pytest.raises(EncryptionConfigurationError):
            await api.datasets.create(
                session,
                name="s3 dataset",
                storage=storage_create(s3_config, s3_secrets),
            )

        _, count = await api.datasets.get_many(session)
        assert count == 0


class TestRotateStorageSecrets:
    async def test_key_retirement_and_rerun_use_only_the_primary_key(
        self,
        session: AsyncSession,
        encryption_key: str,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        old_key = Fernet.generate_key().decode()
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS", json.dumps([old_key, encryption_key])
        )
        dataset = await api.datasets.create(
            session, name="rotation", storage=local_storage(tmp_path)
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        row.secrets = (
            Fernet(old_key.encode()).encrypt(b'{"token":"secret"}').decode()
        )
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS", json.dumps([encryption_key, old_key])
        )

        report = await api.datasets.rotate_storage_secrets(session)

        assert report.rotated == 1
        assert report.failures == []
        assert row.secrets is not None
        assert (
            row.secrets
            != Fernet(old_key.encode()).encrypt(b'{"token":"secret"}').decode()
        )
        assert decrypt(row.secrets) == b'{"token":"secret"}'

        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS", json.dumps([encryption_key])
        )
        rerun_report = await api.datasets.rotate_storage_secrets(session)

        assert rerun_report.rotated == 1
        assert rerun_report.failures == []
        assert decrypt(row.secrets) == b'{"token":"secret"}'

    async def test_rotation_preserves_null_rows(
        self,
        session: AsyncSession,
        tmp_path: Path,
    ) -> None:
        dataset = await api.datasets.create(
            session, name="rotation null", storage=local_storage(tmp_path)
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        row.secrets = None

        report = await api.datasets.rotate_storage_secrets(session)

        assert report.rotated == 0
        assert report.skipped_null == 1
        assert report.failures == []
        assert row.secrets is None

    async def test_reports_invalid_ciphertext_without_exposing_it(
        self, session: AsyncSession, encryption_key: str, tmp_path: Path
    ) -> None:
        dataset = await api.datasets.create(
            session, name="rotation invalid", storage=local_storage(tmp_path)
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        row.secrets = "sensitive-ciphertext"

        report = await api.datasets.rotate_storage_secrets(session)

        assert report.rotated == 0
        assert report.failures[0].dataset_id == dataset.id
        assert report.failures[0].code == "rotation_failed"
        assert row.secrets == "sensitive-ciphertext"
        assert "sensitive-ciphertext" not in repr(report)


class TestUpdateStorageSecrets:
    async def test_update_s3_storage_replaces_secrets(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        updated = S3DatasetStorageSecrets(
            access_key_id="new-access-key", secret_access_key="new-secret-key"
        )

        await api.datasets.update_storage_secrets(session, dataset, updated)
        row = await session.get(models.DatasetStorage, dataset.id)

        assert row is not None and row.secrets is not None
        assert json.loads(decrypt(row.secrets)) == {
            "profile": None,
            "access_key_id": "new-access-key",
            "secret_access_key": "new-secret-key",
        }
        loaded = await api.datasets.get_storage(session, dataset)
        assert isinstance(loaded, S3DatasetStorage)

    async def test_update_storage_secrets_can_clear_credentials(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )

        await api.datasets.update_storage_secrets(session, dataset, None)

        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None and row.secrets is None

    async def test_mismatched_stored_type_does_not_replace_ciphertext(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None and row.secrets is not None
        ciphertext = row.secrets
        row.config["storage_type"] = "local"
        updated = S3DatasetStorageSecrets(
            access_key_id="new-access-key", secret_access_key="new-secret-key"
        )

        with pytest.raises(
            StorageConfigurationError,
            match="Stored dataset storage type does not match its config",
        ):
            await api.datasets.update_storage_secrets(
                session, dataset, updated
            )

        assert row.secrets == ciphertext

    async def test_invalid_secrets_do_not_replace_ciphertext(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        ciphertext = row.secrets

        with pytest.raises(StorageConfigurationError):
            await api.datasets.update_storage_secrets(
                session, dataset, {"access_key_id": "partial"}
            )

        assert row.secrets == ciphertext

    async def test_invalid_key_does_not_replace_ciphertext_on_update(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        ciphertext = row.secrets
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", "not-json")

        with pytest.raises(EncryptionConfigurationError):
            await api.datasets.update_storage_secrets(
                session, dataset, s3_secrets
            )

        assert row.secrets == ciphertext


class TestGetStorageSecrets:
    async def test_missing_key_fails_to_load_without_changing_ciphertext(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        ciphertext = row.secrets
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS")
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEY_FILE", "/missing/key")

        with pytest.raises(EncryptionConfigurationError):
            await api.datasets.get_storage(session, dataset)

        assert row.secrets == ciphertext


class TestUpdateStorageConfig:
    async def test_config_update_preserves_secret_ciphertext(
        self,
        session: AsyncSession,
        encryption_key: str,
        s3_config: S3DatasetStorageConfig,
        s3_secrets: S3DatasetStorageSecrets,
    ) -> None:
        dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=storage_create(s3_config, s3_secrets),
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None and row.secrets is not None
        ciphertext = row.secrets
        config = s3_config.model_copy(update={"prefix": "new-prefix"})

        await api.datasets.update_storage_config(session, dataset, config)

        assert row.secrets == ciphertext

    async def test_can_be_rolled_back(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        root = tmp_path / "replacement"
        storage = await api.datasets.update_storage_config(
            session, dataset, LocalDatasetStorageConfig(base_dir=root)
        )
        assert storage.config.base_dir == root
        assert (await api.datasets.get_storage(session, dataset)).config == (
            storage.config
        )

        await session.rollback()

        restored = await api.datasets.get_storage(session, dataset)
        assert dataset.storage is not None
        assert (
            restored.config.model_dump(mode="json") == dataset.storage.config
        )

    async def test_accepts_versioned_mapping(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        root = tmp_path / "mapping-root"
        storage = await api.datasets.update_storage_config(
            session,
            dataset,
            {
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": str(root),
            },
        )

        assert storage.config.base_dir == root
        assert (await api.datasets.get_storage(session, dataset)).config == (
            storage.config
        )

    async def test_keeps_recording_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        tmp_path: Path,
    ) -> None:
        binding = await session.get(
            models.DatasetRecording, (dataset.id, dataset_recording.id)
        )
        assert binding is not None
        path = binding.path

        await api.datasets.update_storage_config(
            session, dataset, LocalDatasetStorageConfig(base_dir=tmp_path)
        )

        await session.refresh(binding)
        assert binding.path == path
        recordings, total = await api.datasets.get_recordings(session, dataset)
        assert total == 1
        assert recordings[0].id == dataset_recording.id

    @pytest.mark.parametrize(
        "invalid_config",
        [
            {"storage_type": "local", "schema_version": 2, "base_dir": "/tmp"},
            {
                "storage_type": "non-existing",
                "schema_version": 1,
                "base_dir": "/tmp",
            },
            {
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": "relative",
            },
        ],
    )
    async def test_rejects_invalid_replacement(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        invalid_config: dict[str, object],
    ) -> None:
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        original = row.config.copy()

        with pytest.raises(StorageConfigurationError):
            await api.datasets.update_storage_config(
                session, dataset, invalid_config
            )

        await session.refresh(row)
        assert row.storage_type == "local"
        assert row.config == original

    async def test_revalidates_model_input(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        unchecked = LocalDatasetStorageConfig.model_construct(
            base_dir=tmp_path, schema_version=2
        )
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        original = row.config.copy()

        with pytest.raises(StorageConfigurationError):
            await api.datasets.update_storage_config(
                session, dataset, unchecked
            )

        assert row.config == original

    async def test_accepts_unavailable_root(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        root = tmp_path / "unavailable"
        storage = await api.datasets.update_storage_config(
            session, dataset, LocalDatasetStorageConfig(base_dir=root)
        )

        assert storage.config.base_dir == root
        assert not storage.check_status().healthy
        assert (await api.datasets.get_storage(session, dataset)).config == (
            storage.config
        )

    async def test_repairs_invalid_config_with_same_type(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        row.config = {"storage_type": "local", "schema_version": 2}
        await session.flush()

        with pytest.raises(StorageConfigurationError):
            await api.datasets.get_storage(session, dataset)

        replacement = LocalDatasetStorageConfig(base_dir=tmp_path)
        await api.datasets.update_storage_config(session, dataset, replacement)

        assert row.storage_type == "local"
        assert (
            await api.datasets.get_storage(session, dataset)
        ).config == replacement

    async def test_repair_preserves_storage_type(
        self, session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
    ) -> None:
        row = await session.get(models.DatasetStorage, dataset.id)
        assert row is not None
        row.storage_type = "remote"
        await session.flush()

        with pytest.raises(StorageConfigurationError):
            await api.datasets.update_storage_config(
                session, dataset, LocalDatasetStorageConfig(base_dir=tmp_path)
            )

        assert row.storage_type == "remote"


class TestRemoveRecording:
    async def test_last_binding_keeps_metadata_and_file(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        audio = random_wav_factory(path=dataset_dir / "sample.wav")
        recording = await api.datasets.register_recording(
            session, dataset, "sample.wav"
        )

        assert await api.datasets.remove_recording(
            session, dataset, "sample.wav"
        )
        assert not await api.datasets.remove_recording(
            session, dataset, "sample.wav"
        )

        assert await session.get(models.Recording, recording.id) is not None
        assert (
            await session.get(
                models.DatasetRecording, (dataset.id, recording.id)
            )
            is None
        )
        assert audio.is_file()

    async def test_dependent_clip_remains_after_removal(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        random_wav_factory(path=dataset_dir / "sample.wav")
        recording = await api.datasets.register_recording(
            session, dataset, "sample.wav"
        )
        clip = models.Clip(
            recording_id=recording.id, start_time=0.0, end_time=0.1
        )
        session.add(clip)
        await session.flush()

        await api.datasets.remove_recording(session, dataset, "sample.wav")

        assert await session.get(models.Recording, recording.id) is not None
        assert await session.get(models.Clip, clip.id) is not None
        assert (
            await session.get(
                models.DatasetRecording, (dataset.id, recording.id)
            )
            is None
        )


class TestDeleteDataset:
    async def test_deletion_removes_storage(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        await api.datasets.delete(session, dataset)

        with pytest.raises(exceptions.NotFoundError):
            await api.datasets.get_storage(session, dataset)

    async def test_deletes_dataset(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        await api.datasets.delete(session, dataset)

        with pytest.raises(exceptions.NotFoundError):
            await api.datasets.get(session, dataset.uuid)

    async def test_deletion_removes_recording_bindings(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        await api.datasets.delete(session, dataset)

        assert (
            await session.get(
                models.DatasetRecording,
                (dataset.id, dataset_recording.id),
            )
            is None
        )

    async def test_metadata_survives_deletion(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        await api.datasets.delete(session, dataset)

        assert (
            await api.recordings.get(session, dataset_recording.uuid)
        ).id == dataset_recording.id

    async def test_deleting_one_dataset_keeps_other_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        audio = random_wav_factory(path=dataset_dir / "sample.wav")
        other_root = tmp_path / "other"
        other_root.mkdir()
        shutil.copy(audio, other_root / "sample.wav")
        other = await api.datasets.create(
            session, name="other", storage=local_storage(other_root)
        )
        recording = await api.datasets.register_recording(
            session, dataset, "sample.wav"
        )
        await api.datasets.register_recording(session, other, "sample.wav")

        await api.datasets.delete(session, dataset)

        assert await session.get(models.Recording, recording.id) is not None
        binding = await session.get(
            models.DatasetRecording, (other.id, recording.id)
        )
        assert binding is not None
        assert binding.path == "sample.wav"
