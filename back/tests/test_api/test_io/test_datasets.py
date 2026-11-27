from pathlib import Path

from soundevent import data, io
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api
from whombat.core.storages import LocalDatasetStorageConfig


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
