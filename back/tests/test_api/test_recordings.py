"""Test suite for the notes Python API module."""

import datetime
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, models, schemas
from whombat.core.audio import exceptions as audio_exceptions
from whombat.core.db import exceptions as db_exceptions
from whombat.core.metadata import recording_uuid_from_hash


class TestRecordingCreate:
    hash = "sha256:" + sha256(b"test").hexdigest()
    data = schemas.RecordingCreate(
        uuid=recording_uuid_from_hash(hash),
        hash=hash,
        duration=1,
        samplerate=44100,
        channels=1,
        time_expansion=1.0,
        date=None,
        time=None,
        latitude=None,
        longitude=None,
    )

    async def test_is_stored_in_db(self, session: AsyncSession):
        """Test creating a recording."""
        # Act
        recording = await api.recordings.create(session, self.data)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.hash == self.hash
        assert recording.time_expansion == 1.0
        assert recording.channels == 1
        assert recording.samplerate == 44100
        assert recording.duration == 1
        assert recording.date is None
        assert recording.time is None
        assert recording.latitude is None
        assert recording.longitude is None
        assert recording.tags == []
        assert recording.notes == []
        assert recording.features == []

        # Make sure it is in the database
        result = await session.execute(select(models.Recording))
        db_recording = result.scalars().first()
        assert db_recording is not None
        assert db_recording.channels == 1
        assert db_recording.samplerate == 44100
        assert db_recording.duration == 1
        assert db_recording.date is None
        assert db_recording.time is None
        assert db_recording.latitude is None
        assert db_recording.longitude is None
        assert db_recording.hash == self.hash

    async def test_with_time_expansion(self, session: AsyncSession):
        """Test creating a recording with time expansion."""
        # Arrange
        time_expansion = 10.0
        data = self.data.model_copy(update={"time_expansion": time_expansion})

        # Act
        recording = await api.recordings.create(
            session,
            data,
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.time_expansion == time_expansion

    async def test_fails_if_already_exists(self, session: AsyncSession):
        first = await api.recordings.create(session, self.data)

        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.recordings.create(session, self.data)

        assert await session.get(models.Recording, first.id) is not None

    async def test_metadata_can_remain_unbound(
        self, session: AsyncSession
    ) -> None:
        recording = await api.recordings.create(session, self.data)

        assert await session.get(models.Recording, recording.id) is not None
        assert await session.scalar(select(models.DatasetRecording)) is None

    async def test_create_uses_caller_transaction(
        self, session: AsyncSession
    ) -> None:
        recording = await api.recordings.create(session, self.data)
        await session.rollback()

        assert await session.get(models.Recording, recording.id) is None

    async def test_with_date(self, session: AsyncSession):
        """Test creating a recording with a date."""
        date = datetime.date(2021, 1, 1)
        data = self.data.model_copy(update={"date": date})

        # Act
        recording = await api.recordings.create(session, data)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.date == date

    async def test_with_time(self, session: AsyncSession):
        """Test creating a recording with a time."""
        # Arrange
        time = datetime.time(12, 0, 0)
        data = self.data.model_copy(update={"time": time})

        # Act
        recording = await api.recordings.create(session, data)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.time == time

    async def test_with_coordinates(
        self,
        session: AsyncSession,
    ):
        """Test creating a recording with coordinates."""
        # Arrange
        latitude = 1.0
        longitude = 2.0
        data = self.data.model_copy(
            update={"latitude": latitude, "longitude": longitude}
        )

        # Act
        recording = await api.recordings.create(session, data)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.latitude == latitude
        assert recording.longitude == longitude


class TestRecordingGetOrCreate:
    async def test_creates_missing_recording(
        self, session: AsyncSession, recording_data: schemas.RecordingCreate
    ) -> None:
        recording = await api.recordings.get_or_create(session, recording_data)

        assert recording.hash == recording_data.hash
        assert await session.get(models.Recording, recording.id) is not None

    async def test_reuses_existing_recording(
        self, session: AsyncSession, recording_data: schemas.RecordingCreate
    ) -> None:
        first = await api.recordings.create(session, recording_data)
        repeated = await api.recordings.get_or_create(session, recording_data)

        assert repeated.id == first.id


class TestCreateFromFile:
    duration = 1.0
    samplerate = 8_000
    channels = 1

    @pytest.fixture
    def path(
        self,
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> Path:
        """Create a temporary audio file."""
        return random_wav_factory(
            path=tmp_path / "test.wav",
            duration=self.duration,
            samplerate=self.samplerate,
            channels=self.channels,
        )

    async def test_can_create_from_path(
        self,
        session: AsyncSession,
        path: Path,
    ):
        """Test creating a recording from a file."""
        # Act
        recording = await api.recordings.create_from_file(session, path)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.duration == self.duration
        assert recording.samplerate == self.samplerate
        assert recording.channels == self.channels

    async def test_can_create_from_file(
        self,
        session: AsyncSession,
        path: Path,
    ):
        # Act
        with open(path, "rb") as fp:
            recording = await api.recordings.create_from_file(session, fp)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.duration == self.duration
        assert recording.samplerate == self.samplerate
        assert recording.channels == self.channels

    async def test_rejects_duplicate_file(
        self, session: AsyncSession, path: Path
    ) -> None:
        await api.recordings.create_from_file(session, path)

        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.recordings.create_from_file(session, path)

    async def test_file_metadata_can_remain_unbound(
        self, session: AsyncSession, path: Path
    ) -> None:
        recording = await api.recordings.create_from_file(session, path)

        assert await session.get(models.Recording, recording.id) is not None
        assert await session.scalar(select(models.DatasetRecording)) is None

    async def test_with_date(self, session: AsyncSession, path: Path):
        """Test creating a recording from a file with a date."""
        # Arrange
        date = datetime.date(2021, 1, 1)

        # Act
        recording = await api.recordings.create_from_file(
            session, path, date=date
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.date == date

    async def test_with_time(self, session: AsyncSession, path: Path):
        """Test creating a recording from a file with a time."""
        # Arrange
        time = datetime.time(12, 0, 0)

        # Act
        recording = await api.recordings.create_from_file(
            session, path, time=time
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.time == time

    async def test_with_coordinates(self, session: AsyncSession, path: Path):
        """Test creating a recording from a file with coordinates."""
        # Arrange
        latitude = 1.0
        longitude = 2.0

        # Act
        recording = await api.recordings.create_from_file(
            session,
            path,
            latitude=latitude,
            longitude=longitude,
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.latitude == latitude
        assert recording.longitude == longitude

    async def test_with_time_expansion(
        self, session: AsyncSession, path: Path
    ):
        """Test creating a recording from a file with time expansion."""
        # Arrange
        time_expansion = 10.0

        # Act
        recording = await api.recordings.create_from_file(
            session, path, time_expansion=time_expansion
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert recording.time_expansion == time_expansion
        assert recording.duration == self.duration / time_expansion
        assert recording.samplerate == self.samplerate * time_expansion

    async def test_fails_if_path_does_not_exist(
        self,
        session: AsyncSession,
    ):
        """Test creating a recording fails if the path does not exist."""
        # Arrange
        path = Path("does_not_exist.wav")

        # Act/Assert
        with pytest.raises(FileNotFoundError):
            await api.recordings.create_from_file(session, path)

    async def test_fails_if_not_audio_file(
        self,
        session: AsyncSession,
        tmp_path: Path,
    ):
        """Test creating a recording fails if the file is not an audio file."""
        # Arrange
        path = tmp_path / "not_audio.txt"
        path.write_text("not an audio file")

        # Act/Assert
        with pytest.raises(audio_exceptions.InvalidAudioFileError):
            await api.recordings.create_from_file(session, path)

    async def test_fails_if_invalid_coordinates(
        self,
        session: AsyncSession,
        path: Path,
    ):
        """Test creating a recording with bad coordinates fails."""
        # Arrange
        latitude = 91.0
        longitude = 2.0

        # Act/Assert
        with pytest.raises(ValidationError):
            await api.recordings.create_from_file(
                session,
                path,
                latitude=latitude,
                longitude=longitude,
            )

        latitude = 1.0
        longitude = 181.0

        # Act/Assert
        with pytest.raises(ValidationError):
            await api.recordings.create_from_file(
                session,
                path,
                latitude=latitude,
                longitude=longitude,
            )


class TestGetByHash:
    async def test_happy_path(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test getting a recording by its hash."""
        # Act
        retrieved = await api.recordings.get_by_hash(session, recording.hash)

        # Assert
        assert isinstance(retrieved, schemas.Recording)
        assert recording.hash == retrieved.hash

    async def test_fails_if_not_found(
        self,
        session: AsyncSession,
    ):
        """Test getting a recording by its hash fails if not found."""
        # Arrange
        hash = "does_not_exist"

        # Act/Assert
        with pytest.raises(exceptions.NotFoundError):
            await api.recordings.get_by_hash(session, hash)


class TestUpdate:
    async def test_update_recording_date(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test updating a recording's date."""
        # Arrange
        date = datetime.date(2021, 1, 1)
        assert recording.date is None

        # Act
        updated_recording = await api.recordings.update(
            session,
            recording,
            data=schemas.RecordingUpdate(date=date),
        )

        # Assert
        assert updated_recording.date == date
        assert recording.time is None
        assert recording.latitude is None
        assert recording.longitude is None

    async def test_update_recording_time(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test updating a recording's time."""
        # Arrange
        time = datetime.time(12, 0, 0)
        assert recording.time is None

        # Act
        updated_recording = await api.recordings.update(
            session,
            recording,
            data=schemas.RecordingUpdate(time=time),
        )

        # Assert
        assert updated_recording.time == time
        assert recording.date is None
        assert recording.latitude is None
        assert recording.longitude is None

    async def test_update_recording_coordinates(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test updating a recording's coordinates."""
        # Arrange
        latitude = 1.0
        longitude = 2.0
        assert recording.latitude is None
        assert recording.longitude is None

        # Act
        updated_recording = await api.recordings.update(
            session,
            recording,
            data=schemas.RecordingUpdate(
                latitude=latitude,
                longitude=longitude,
            ),
        )

        # Assert
        assert updated_recording.latitude == latitude
        assert updated_recording.longitude == longitude
        assert recording.date is None
        assert recording.time is None

    async def test_update_recording_fails_with_bad_coordinates(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test updating a recording's coordinates fails with bad coordinates."""
        # Arrange
        latitude = 91.0
        longitude = 2.0

        # Act/Assert
        with pytest.raises(ValidationError):
            await api.recordings.update(
                session,
                recording,
                data=schemas.RecordingUpdate(
                    latitude=latitude,
                    longitude=longitude,
                ),
            )

        latitude = 1.0
        longitude = 181.0

        # Act/Assert
        with pytest.raises(ValidationError):
            await api.recordings.update(
                session,
                recording,
                data=schemas.RecordingUpdate(
                    latitude=latitude,
                    longitude=longitude,
                ),
            )

    async def test_update_recording_time_expansion(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test updating a recording's time expands the recording."""
        # Act
        updated_recording = await api.recordings.update(
            session,
            recording,
            data=schemas.RecordingUpdate(time_expansion=10),
        )

        # Assert
        assert updated_recording.duration == recording.duration / 10
        assert updated_recording.samplerate == recording.samplerate * 10
        assert updated_recording.time_expansion == 10


class TestDelete:
    async def test_delete_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ):
        """Test deleting a recording."""
        # Act
        await api.recordings.delete(session, recording)

        # Assert
        with pytest.raises(exceptions.NotFoundError):
            await api.recordings.get_by_hash(session, recording.hash)


class TestRecordingNotes:
    async def test_add_note_to_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        note: schemas.Note,
    ):
        """Test adding a note to a recording."""
        # Act
        recording = await api.recordings.add_note(session, recording, note)

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert note in recording.notes

    async def test_add_existing_note_fails(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        note: schemas.Note,
    ):
        """Test adding a note to a recording is idempotent."""
        # Arrange
        recording = await api.recordings.add_note(session, recording, note)
        assert len(recording.notes) == 1

        # Act
        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.recordings.add_note(session, recording, note)

    async def test_remove_note_from_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        note: schemas.Note,
    ):
        """Test removing a note from a recording."""
        # Arrange
        recording = await api.recordings.add_note(
            session,
            recording,
            note,
        )

        # Act
        recording = await api.recordings.remove_note(
            session,
            recording,
            note,
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert note not in recording.notes

    async def test_remove_non_existing_note_fails(
        self,
        session: AsyncSession,
        note: schemas.Note,
        recording: schemas.Recording,
    ):
        """Test removing a note from a recording is idempotent."""
        # Act
        with pytest.raises(exceptions.NotFoundError):
            await api.recordings.remove_note(
                session,
                recording,
                note,
            )


class TestRecordingTags:
    async def test_add_tag_to_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        tag: schemas.Tag,
    ):
        """Test adding a tag to a recording."""
        # Act
        recording = await api.recordings.add_tag(session, recording, tag)

        # Assert
        assert tag in recording.tags
        assert isinstance(recording, schemas.Recording)

        # Get the recording again to make sure the tag was added
        recording = await api.recordings.get_by_hash(session, recording.hash)
        assert tag in recording.tags

    async def test_add_existing_tag_to_recording_fails(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        tag: schemas.Tag,
    ):
        """Test adding a tag to a recording is idempotent."""
        recording = await api.recordings.add_tag(session, recording, tag)

        # Act
        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.recordings.add_tag(session, recording, tag)

    async def test_remove_tag_from_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        tag: schemas.Tag,
    ):
        """Test removing a tag from a recording."""
        # Arrange
        recording = await api.recordings.add_tag(
            session,
            recording,
            tag,
        )

        # Make sure the tag was added
        assert tag in recording.tags

        # Act
        recording = await api.recordings.remove_tag(  # noqa: F821
            session,
            recording,
            tag,
        )

        # Assert
        assert tag not in recording.tags

    async def test_remove_non_existing_tag_fails(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        tag: schemas.Tag,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await api.recordings.remove_tag(
                session,
                recording,
                tag,
            )


class TestRecordingFeatures:
    async def test_add_feature_to_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        feature: schemas.Feature,
    ):
        """Test adding a feature to a recording."""
        # Act
        recording = await api.recordings.add_feature(
            session,
            recording,
            feature,
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert len(recording.features) == 1
        feat = recording.features[0]
        assert feat.name == feature.name
        assert feat.value == feature.value

    async def test_add_existing_feature_fails(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        feature: schemas.Feature,
    ):
        """Test adding a feature to a recording is idempotent."""
        # Arrange
        recording = await api.recordings.add_feature(
            session,
            recording,
            feature,
        )
        assert len(recording.features) == 1

        # Act
        with pytest.raises(db_exceptions.DuplicateObjectError):
            await api.recordings.add_feature(
                session,
                recording,
                feature,
            )

    async def test_remove_feature_from_recording(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        feature: schemas.Feature,
    ):
        """Test removing a feature from a recording."""
        recording = await api.recordings.add_feature(
            session,
            recording,
            feature,
        )

        # Act
        recording = await api.recordings.remove_feature(
            session, recording, feature
        )

        # Assert
        assert isinstance(recording, schemas.Recording)
        assert len(recording.features) == 0

    async def test_remove_non_existing_feature_fails(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
        feature: schemas.Feature,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await api.recordings.remove_feature(
                session,
                recording,
                feature,
            )


class TestGetMany:
    @pytest.fixture(autouse=True)
    async def set_up_recordings(self, session: AsyncSession):
        hash1 = "sha256:" + sha256(b"test1").hexdigest()
        self.recording1 = await api.recordings.create(
            session,
            schemas.RecordingCreate(
                uuid=recording_uuid_from_hash(hash1),
                hash=hash1,
                duration=1,
                samplerate=44100,
                channels=1,
                time_expansion=1.0,
            ),
        )

        hash2 = "sha256:" + sha256(b"test2").hexdigest()
        self.recording2 = await api.recordings.create(
            session,
            schemas.RecordingCreate(
                uuid=recording_uuid_from_hash(hash2),
                hash=hash2,
                duration=1,
                samplerate=44100,
                channels=1,
                time_expansion=1.0,
            ),
        )

    async def test_get_all(self, session: AsyncSession):
        """Test getting all recordings."""
        # Act
        recording_list, _ = await api.recordings.get_many(session)  # noqa: F821

        # Assert
        assert isinstance(recording_list, list)
        assert len(recording_list) == 2
        assert isinstance(recording_list[0], schemas.Recording)
        assert recording_list[0].hash == self.recording2.hash
        assert isinstance(recording_list[1], schemas.Recording)
        assert recording_list[1].hash == self.recording1.hash

    async def test_with_limit(self, session: AsyncSession):
        """Test getting all recordings with a limit."""
        # Act
        recording_list, _ = await api.recordings.get_many(session, limit=1)

        # Assert
        assert isinstance(recording_list, list)
        assert len(recording_list) == 1
        assert isinstance(recording_list[0], schemas.Recording)
        assert recording_list[0].hash == self.recording2.hash

        # Act
        recording_list, _ = await api.recordings.get_many(session, limit=2)

        # Assert
        assert isinstance(recording_list, list)
        assert len(recording_list) == 2
        assert isinstance(recording_list[0], schemas.Recording)
        assert recording_list[0].hash == self.recording2.hash
        assert isinstance(recording_list[1], schemas.Recording)
        assert recording_list[1].hash == self.recording1.hash

    async def test_get_recordings_with_offset(self, session: AsyncSession):
        """Test getting all recordings with an offset."""
        # Act
        recording_list, _ = await api.recordings.get_many(session, offset=1)

        # Assert
        assert isinstance(recording_list, list)
        assert len(recording_list) == 1
        assert isinstance(recording_list[0], schemas.Recording)
        assert recording_list[0].hash == self.recording1.hash

        # Act
        recording_list, _ = await api.recordings.get_many(session, offset=2)

        # Assert
        assert isinstance(recording_list, list)
        assert len(recording_list) == 0


class TestCreateMany:
    hash1 = "sha256:" + sha256(b"test1").hexdigest()
    recording_data1 = schemas.RecordingCreate(
        uuid=recording_uuid_from_hash(hash1),
        hash=hash1,
        duration=1,
        samplerate=44100,
        channels=1,
        time_expansion=1.0,
    )

    hash2 = "sha256:" + sha256(b"test2").hexdigest()
    recording_data2 = schemas.RecordingCreate(
        uuid=recording_uuid_from_hash(hash2),
        hash=hash2,
        duration=1,
        samplerate=44100,
        channels=1,
        time_expansion=1.0,
    )

    async def test_create_recordings(self, session: AsyncSession):
        """Test creating multiple recordings."""
        # Act
        report = await api.recordings.create_many(
            session,
            [
                self.recording_data1.model_dump(),
                self.recording_data2.model_dump(),
            ],
        )

        assert {item.key for item in report.created} == {
            self.hash1,
            self.hash2,
        }
        assert all(
            isinstance(item.obj, schemas.Recording)
            and item.obj.hash == item.key
            for item in report.outcomes
        )
        assert await session.scalar(select(models.DatasetRecording)) is None

    async def test_create_recordings_ignores_files_already_in_the_dataset(
        self, session: AsyncSession
    ):
        """Test creating multiple recordings ignores existing ones."""
        # Arrange
        await api.recordings.create(session, self.recording_data1)

        # Act
        report = await api.recordings.create_many(
            session,
            [
                self.recording_data1.model_dump(),
                self.recording_data2.model_dump(),
            ],
        )

        assert {item.key for item in report.existing} == {self.hash1}
        assert {item.key for item in report.created} == {self.hash2}
        all_recordings, _ = await api.recordings.get_many(session, limit=-1)
        assert len(all_recordings) == 2

    async def test_create_recordings_removes_hash_duplicates(
        self,
        session: AsyncSession,
    ):
        """Test creating multiple recordings avoids hash duplication.

        Make sure that if two provided files have the same hash, only one is
        registered.
        """
        # Act
        report = await api.recordings.create_many(
            session,
            [
                self.recording_data1.model_dump(),
                self.recording_data1.model_dump(),
            ],
        )

        assert len(report.created) == len(report.duplicates) == 1
        assert report.created[0].obj == report.duplicates[0].obj

    async def test_one_invalid_row_keeps_successful_outcomes(
        self, session: AsyncSession
    ) -> None:
        conflict = self.recording_data2.model_dump()
        conflict["uuid"] = self.recording_data1.uuid

        report = await api.recordings.create_many(
            session,
            [self.recording_data1.model_dump(), conflict, conflict],
        )

        assert {item.key for item in report.created} == {self.hash1}
        assert {item.key for item in report.failures} == {self.hash2}
        assert {item.key for item in report.duplicates} == {self.hash2}
        assert report.failures[0].error is report.duplicates[0].error
        assert report.duplicates[0].obj is None
        assert (
            await api.recordings.get_by_hash(session, self.hash1)
        ).hash == self.hash1

    async def test_create_recordings_with_time_expansion(
        self,
        session: AsyncSession,
    ):
        """Test creating multiple recordings with time expansion."""
        time_expansion = 5

        # Act
        report = await api.recordings.create_many(
            session,
            [
                self.recording_data1.model_copy(
                    update={"time_expansion": time_expansion}
                ).model_dump()
            ],
        )

        assert len(report.created) == 1
        recording = report.created[0].obj
        assert recording is not None
        assert recording.time_expansion == 5
