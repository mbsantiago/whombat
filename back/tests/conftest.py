"""Common fixtures for Whombat tests."""

import datetime
import logging
import os
import random
import shutil
import string
from collections.abc import Awaitable, Callable, Iterator
from hashlib import sha256
from pathlib import Path
from typing import AsyncGenerator, Optional

import numpy as np
import pytest
import soundevent
import soundfile as sf
from botocore.config import Config
from s3fs import S3FileSystem
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession

from tests.test_database.fixtures.isolated_settings import (
    temporary_whombat_settings,
)

from src.whombat.core.metadata import recording_uuid_from_hash
from whombat import api, cache, schemas
from whombat.system import get_database_url, init_database
from whombat.system.settings import Settings

# Avoid noisy logging during tests.
logging.getLogger("aiosqlite").setLevel(logging.WARNING)
logging.getLogger("asyncio").setLevel(logging.WARNING)
logging.getLogger("passlib").setLevel(logging.WARNING)


@pytest.fixture
def s3_client_timeouts(monkeypatch: pytest.MonkeyPatch) -> Config:
    """Bound S3 network attempts to keep failed tests from hanging."""
    connect_timeout = 2
    read_timeout = 5
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setenv("AWS_MAX_ATTEMPTS", "1")
    monkeypatch.setattr(S3FileSystem, "connect_timeout", connect_timeout)
    monkeypatch.setattr(S3FileSystem, "read_timeout", read_timeout)
    monkeypatch.setattr(S3FileSystem, "retries", 1)
    return Config(
        connect_timeout=connect_timeout,
        read_timeout=read_timeout,
        retries={"total_max_attempts": 1},
    )


@pytest.fixture
def repo_root() -> Path:
    return Path(__file__).parent.parent.parent


@pytest.fixture
def example_data_dir(repo_root: Path) -> Path:
    return repo_root / "example_data"


@pytest.fixture
def data_dir() -> Path:
    """Return the path to the data directory."""
    return Path(__file__).parent / "data"


@pytest.fixture(autouse=True)
def clear_api_cache() -> None:
    """Clear the api cache before each test."""
    api.users._cache.clear()
    api.notes._cache.clear()
    api.tags._cache.clear()
    api.features._cache.clear()
    api.recordings._cache.clear()
    api.datasets._cache.clear()
    api.sound_events._cache.clear()
    api.clips._cache.clear()
    api.sound_event_annotations._cache.clear()
    api.clip_annotations._cache.clear()
    api.annotation_tasks._cache.clear()
    api.annotation_projects._cache.clear()
    api.sound_event_predictions._cache.clear()
    api.clip_predictions._cache.clear()
    api.model_runs._cache.clear()
    api.user_runs._cache.clear()
    api.evaluations._cache.clear()
    api.clip_evaluations._cache.clear()
    api.sound_event_evaluations._cache.clear()
    api.evaluation_sets._cache.clear()


@pytest.fixture
def isolated_whombat_settings_dir(tmp_path: Path) -> Iterator[Path]:
    """Provide a temporary settings directory with an isolated audio root."""
    with temporary_whombat_settings(parent_dir=tmp_path) as settings_dir:
        yield settings_dir


@pytest.fixture
def audio_dir(tmp_path: Path):
    """Fixture to create a temporary audio directory."""
    path = tmp_path / "audio"
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture(scope="session")
async def database_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a database template for testing."""
    tmp_path = tmp_path_factory.mktemp("template")
    db_path = tmp_path / "template.db"
    settings = Settings(
        db_dialect="sqlite",
        db_name=str(db_path),
        audio_dir=tmp_path / "audio",
    )
    await init_database(settings)
    return db_path


@pytest.fixture
def database_path(tmp_path: Path, database_template: Path) -> Path:
    """Create a database for testing.

    Copies the database template to a temporary location.
    """
    path = tmp_path / "test.db"
    shutil.copy(database_template, path)
    return path


@pytest.fixture(autouse=True)
def settings(
    audio_dir: Path,
    database_path: Path,
) -> Settings:
    """Fixture to return the settings."""
    return Settings(
        db_dialect="sqlite",
        db_name=str(database_path),
        audio_dir=audio_dir,
        open_on_startup=False,
        log_to_file=False,
        log_to_stdout=True,
    )


@pytest.fixture
def database_url(settings: Settings) -> URL:
    """Fixture to return the database url."""
    return get_database_url(settings)


@pytest.fixture(autouse=True)
async def clear_cache():
    """Clear the cache before each test."""
    cache.clear_all_caches()
    yield


def random_string():
    """Generate a random string of fixed length."""
    options = string.ascii_uppercase + string.digits
    return "".join(random.choice(options) for _ in range(10))


def write_random_wave(
    path: Path,
    samplerate: int = 22100,
    duration: float = 0.1,
    channels: int = 1,
    fmt: str = "WAV",
    subtype: Optional[str] = None,
):
    """Write a random wave file to disk."""
    frames = int(samplerate * duration)
    shape = (frames, channels)
    wav = np.random.random(size=shape)
    sf.write(path, wav, samplerate, format=fmt, subtype=subtype)


@pytest.fixture
def random_wav_factory(audio_dir: Path):
    """Produce a random wav file."""

    def wav_factory(
        path: Optional[Path] = None,
        samplerate: int = 22100,
        duration: float = 0.1,
        channels: int = 1,
        bit_depth: Optional[int] = None,
        fmt: str = "WAV",
        subtype: Optional[str] = None,
    ) -> Path:
        if path is None:
            path = audio_dir / (random_string() + ".wav")

        dirname = os.path.dirname(path)
        if not os.path.exists(dirname):
            os.makedirs(dirname)

        if bit_depth is not None:
            fmt = "WAV"
            subtype = f"PCM_{bit_depth}"

        write_random_wave(
            path=path,
            samplerate=samplerate,
            duration=duration,
            channels=channels,
            fmt=fmt,
            subtype=subtype,
        )

        return path

    return wav_factory


@pytest.fixture
async def session(
    database_url: URL,
) -> AsyncGenerator[AsyncSession, None]:
    """Create a session that uses an in-memory database."""
    async with api.create_session(db_url=database_url) as sess:
        yield sess


@pytest.fixture
async def user(session: AsyncSession) -> schemas.SimpleUser:
    """Create a user for tests."""
    user = await api.users.create(
        session,
        username="test",
        password="password",
        email="test@whombat.com",
        is_active=True,
    )
    await session.commit()
    return user


@pytest.fixture
async def tag(session: AsyncSession) -> schemas.Tag:
    """Create a tag for testing."""
    return await api.tags.create(
        session,
        key="test_key",
        value="test_value",
    )


@pytest.fixture
async def tag_factory(
    session: AsyncSession,
) -> Callable[[str, str], Awaitable[schemas.Tag]]:
    async def create_tag(key: str, value: str) -> schemas.Tag:
        return await api.tags.create(session, key=key, value=value)

    return create_tag


@pytest.fixture
async def feature_name(session: AsyncSession) -> schemas.FeatureName:
    """Create a feature for testing."""
    return await api.features.create(session, name="test_feature")


@pytest.fixture
def feature(feature_name: schemas.FeatureName) -> schemas.Feature:
    """Create a feature for testing."""
    return schemas.Feature(name=feature_name.name, value=0.5)


@pytest.fixture
async def note(
    session: AsyncSession,
    user: schemas.SimpleUser,
) -> schemas.Note:
    """Create a note for testing."""
    note = await api.notes.create(
        session,
        message="test_message",
        created_by=user,
    )
    return note


@pytest.fixture
async def recording_data() -> schemas.RecordingCreate:
    """Create a recording data for testing."""
    hash = f"sha256:{sha256(b'test').hexdigest()}"
    return schemas.RecordingCreate(
        uuid=recording_uuid_from_hash(hash),
        hash=hash,
        duration=1.0,
        samplerate=44100,
        channels=1,
        time_expansion=1.0,
    )


@pytest.fixture
async def recording(
    session: AsyncSession,
    recording_data: schemas.RecordingCreate,
) -> schemas.Recording:
    """Create a recording for testing."""
    recording = await api.recordings.create(session, recording_data)
    await session.commit()
    return recording


@pytest.fixture
async def clip(
    session: AsyncSession,
    recording: schemas.Recording,
) -> schemas.Clip:
    """Create a clip for testing."""
    clip = await api.clips.create(
        session,
        recording=recording,
        start_time=0.1,
        end_time=0.2,
    )
    await session.commit()
    return clip


@pytest.fixture
async def sound_event(
    session: AsyncSession,
    recording: schemas.Recording,
) -> schemas.SoundEvent:
    """Create a sound event for testing."""
    geometry = soundevent.Polygon(
        coordinates=[
            [
                [0.0, 0.0],
                [0.0, 1.0],
                [1.0, 1.0],
                [1.0, 0.0],
            ]
        ]
    )
    sound_event = await api.sound_events.create(
        session,
        recording=recording,
        geometry=geometry,
    )
    await session.commit()
    return sound_event


@pytest.fixture
async def dataset_dir(audio_dir: Path) -> Path:
    dataset_dir = audio_dir / "test_dataset" / "audio"
    dataset_dir.mkdir(parents=True, exist_ok=True)
    return dataset_dir


@pytest.fixture
async def dataset(
    session: AsyncSession, audio_dir: Path, dataset_dir: Path
) -> schemas.Dataset:
    """Create a dataset for testing."""
    # Creation stores metadata only; dataset_recording registers files explicitly.
    dataset = await api.datasets.create(
        session,
        name="test_dataset",
        description="test_description",
        storage=schemas.DatasetStorageCreate(
            config={
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": dataset_dir,
            },
        ),
    )
    await session.commit()
    return await api.datasets.get(session, dataset.uuid)


@pytest.fixture
async def dataset_recording(
    session: AsyncSession,
    dataset: schemas.Dataset,
    audio_dir: Path,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
):
    random_wav_factory(path=dataset_dir / "test_audio.wav")
    recording = await api.datasets.register_recording(
        session, dataset, "test_audio.wav"
    )
    await session.commit()
    return recording


@pytest.fixture
async def clip_annotation(
    session: AsyncSession,
    clip: schemas.Clip,
) -> schemas.ClipAnnotation:
    """Create a clip annotation for testing."""
    ann = await api.clip_annotations.create(
        session,
        clip=clip,
    )
    await session.commit()
    return ann


@pytest.fixture
async def sound_event_annotation(
    session: AsyncSession,
    clip_annotation: schemas.ClipAnnotation,
    sound_event: schemas.SoundEvent,
    user: schemas.SimpleUser,
) -> schemas.SoundEventAnnotation:
    """Create a sound event annotation for testing."""
    sound_event_annotation = await api.sound_event_annotations.create(
        session,
        clip_annotation=clip_annotation,
        sound_event=sound_event,
        created_by=user,
    )
    await session.commit()
    return sound_event_annotation


@pytest.fixture
async def annotation_project(
    session: AsyncSession,
) -> schemas.AnnotationProject:
    """Create an annotation project for testing."""
    annotation_project = await api.annotation_projects.create(
        session,
        name="test_annotation_project",
        description="test_description",
        annotation_instructions="test_instructions",
    )
    await session.commit()
    return annotation_project


@pytest.fixture
async def annotation_task(
    session: AsyncSession,
    annotation_project: schemas.AnnotationProject,
    clip: schemas.Clip,
    clip_annotation: schemas.ClipAnnotation,
) -> schemas.AnnotationTask:
    """Create a task for testing."""
    annotation_task = await api.annotation_tasks.create(
        session,
        annotation_project=annotation_project,
        clip=clip,
        clip_annotation_id=clip_annotation.id,
    )
    await session.commit()
    return annotation_task


@pytest.fixture
async def clip_prediction(
    session: AsyncSession,
    clip: schemas.Clip,
) -> schemas.ClipPrediction:
    """Create a clip prediction for testing."""
    clip_prediction = await api.clip_predictions.create(
        session,
        clip=clip,
    )
    await session.commit()
    return clip_prediction


@pytest.fixture
async def sound_event_prediction(
    session: AsyncSession,
    sound_event: schemas.SoundEvent,
    clip_prediction: schemas.ClipPrediction,
) -> schemas.SoundEventPrediction:
    """Create a sound event prediction for testing."""
    sound_event_prediction = await api.sound_event_predictions.create(
        session,
        clip_prediction=clip_prediction,
        sound_event=sound_event,
        score=0.5,
        id=1,
    )
    await session.commit()
    return sound_event_prediction


@pytest.fixture
async def model_run(
    session: AsyncSession,
) -> schemas.ModelRun:
    """Create a model run for testing."""
    model_run = await api.model_runs.create(
        session,
        name="test_model",
        version="0.0.0",
        description="test_description",
    )
    await session.commit()
    return model_run


@pytest.fixture
async def user_run(
    session: AsyncSession,
    user: schemas.SimpleUser,
) -> schemas.UserRun:
    """Create a user run for testing."""
    user_run = await api.user_runs.create(
        session,
        user=user,
    )
    await session.commit()
    return user_run


@pytest.fixture
async def evaluation(
    session: AsyncSession,
) -> schemas.Evaluation:
    """Create an evaluation for testing."""
    evaluation = await api.evaluations.create(
        session,
        score=0.5,
        task="clip_classification",
    )
    await session.commit()
    return evaluation


@pytest.fixture
async def clip_evaluation(
    session: AsyncSession,
    evaluation: schemas.Evaluation,
    clip_prediction: schemas.ClipPrediction,
    clip_annotation: schemas.ClipAnnotation,
) -> schemas.ClipEvaluation:
    """Create a clip evaluation for testing."""
    clip_evaluation = await api.clip_evaluations.create(
        session,
        evaluation=evaluation,
        clip_prediction=clip_prediction,
        clip_annotation=clip_annotation,
        score=0.7,
    )
    await session.commit()
    return clip_evaluation


@pytest.fixture
async def sound_event_evaluation(
    session: AsyncSession,
    clip_evaluation: schemas.ClipEvaluation,
    sound_event_prediction: schemas.SoundEventPrediction,
    sound_event_annotation: schemas.SoundEventAnnotation,
) -> schemas.SoundEventEvaluation:
    """Create a sound event evaluation for testing."""
    sound_event_evaluation = await api.sound_event_evaluations.create(
        session,
        clip_evaluation=clip_evaluation,
        source=sound_event_prediction,
        target=sound_event_annotation,
        affinity=1,
        score=0.7,
    )
    await session.commit()
    return sound_event_evaluation


@pytest.fixture
async def evaluation_set(
    session: AsyncSession,
) -> schemas.EvaluationSet:
    """Create an evaluation set for testing."""
    evaluation_set = await api.evaluation_sets.create(
        session,
        name="test_evaluation_set",
        description="test_description",
    )
    await session.commit()
    return evaluation_set


TaskFactory = Callable[..., Awaitable[schemas.AnnotationTask]]
"""Creates tasks on new recordings with a given date and time."""


@pytest.fixture
async def make_task(
    session: AsyncSession,
    annotation_project: schemas.AnnotationProject,
) -> TaskFactory:
    """Create a task on a new recording with the given date and time."""

    async def factory(
        date: datetime.date | None = None,
        time: datetime.time | None = None,
    ) -> schemas.AnnotationTask:
        hash = "sha256:" + sha256(random.randbytes(16)).hexdigest()
        recording = await api.recordings.create(
            session,
            schemas.RecordingCreate(
                uuid=recording_uuid_from_hash(hash),
                hash=hash,
                duration=1.0,
                samplerate=44100,
                channels=1,
                date=date,
                time=time,
            ),
        )
        clip = await api.clips.create(
            session, recording=recording, start_time=0.1, end_time=0.2
        )
        task = await api.annotation_projects.add_task(
            session, annotation_project, clip
        )
        await session.commit()
        return task

    return factory
