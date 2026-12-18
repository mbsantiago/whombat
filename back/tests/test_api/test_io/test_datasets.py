import json
from pathlib import Path

from soundevent import data, io
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, models
from whombat.core.storages import (
    InvalidLocatorError,
    LocalDatasetStorageConfig,
    RecordingNotFoundError,
)


async def test_can_import_a_dataset_with_user_without_email(
    audio_dir: Path,
    random_wav_factory,
    session: AsyncSession,
):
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

    assert report.dataset is not None
    assert report.dataset.name == dataset.name
    (imported,) = report.entries
    assert imported.recording is not None
    (owner,) = imported.recording.owners
    assert owner.name == "Test user"


async def test_can_import_example_dataset(
    session: AsyncSession,
    example_dataset_path: Path,
    example_audio_dir: Path,
):
    report = await api.datasets.import_dataset(
        session,
        example_dataset_path,
        storage_config=LocalDatasetStorageConfig(base_dir=example_audio_dir),
    )
    assert report.dataset is not None
    assert report.dataset.name == "Example Dataset"
    assert report.entries
    assert all(entry.error is None for entry in report.entries)


async def test_can_import_dataset_with_missing_hashes(
    session: AsyncSession,
    random_wav_factory,
    audio_dir: Path,
):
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

    # Remove the hash
    recording.hash = None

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

    assert report.dataset is not None
    assert report.dataset.name == dataset.name
    (imported,) = report.entries
    assert imported.recording is not None
    assert imported.recording.hash.startswith("sha256:")


async def test_import_from_the_wrong_audio_folder_creates_no_dataset(
    session: AsyncSession,
    audio_dir: Path,
    random_wav_factory,
):
    recordings_dir = audio_dir / "recordings"
    recordings_dir.mkdir()
    path = random_wav_factory(recordings_dir / "recording.wav")
    dataset = data.Dataset(
        name="Wrong folder", recordings=[data.Recording.from_file(path)]
    )
    aoef_file = audio_dir / "dataset.json"
    io.save(dataset, aoef_file, audio_dir=recordings_dir)

    report = await api.datasets.import_dataset(
        session,
        aoef_file,
        storage_config=LocalDatasetStorageConfig(base_dir=audio_dir),
    )

    assert report.dataset is None
    (entry,) = report.entries
    assert isinstance(entry.error, RecordingNotFoundError)
    assert entry.outcome == "failed"
    assert (
        await session.scalar(select(func.count()).select_from(models.Dataset))
        == 0
    )


async def test_import_rejects_recording_path_outside_the_storage_root(
    session: AsyncSession,
    audio_dir: Path,
    random_wav_factory,
):
    recordings_dir = audio_dir / "recordings"
    recordings_dir.mkdir()
    path = random_wav_factory(audio_dir / "outside.wav")
    dataset = data.Dataset(
        name="Escaping path", recordings=[data.Recording.from_file(path)]
    )
    aoef_file = audio_dir / "dataset.json"
    io.save(dataset, aoef_file, audio_dir=audio_dir)
    payload = json.loads(aoef_file.read_text())
    payload["data"]["recordings"][0]["path"] = "../outside.wav"
    aoef_file.write_text(json.dumps(payload))

    report = await api.datasets.import_dataset(
        session,
        aoef_file,
        storage_config=LocalDatasetStorageConfig(base_dir=recordings_dir),
    )

    assert report.dataset is None
    (entry,) = report.entries
    assert isinstance(entry.error, InvalidLocatorError)
    assert (
        await session.scalar(select(func.count()).select_from(models.Dataset))
        == 0
    )
