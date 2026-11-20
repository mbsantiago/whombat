"""Recordings remain reachable through a dataset while Whombat owns them."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, models, schemas


async def test_remove_last_binding_prunes_unreferenced_recording(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    audio = random_wav_factory(path=dataset_dir / "sample.wav")
    recording = await api.datasets.register_recording(
        session, dataset, "sample.wav"
    )

    await api.datasets.remove_recording(session, dataset, "sample.wav")

    assert await session.get(models.Recording, recording.id) is None
    assert audio.is_file()


async def test_remove_last_binding_preserves_clip_and_dataset(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    random_wav_factory(path=dataset_dir / "sample.wav")
    recording = await api.datasets.register_recording(
        session, dataset, "sample.wav"
    )
    clip = models.Clip(recording_id=recording.id, start_time=0.0, end_time=0.1)
    session.add(clip)
    await session.flush()

    with pytest.raises(exceptions.DataIntegrityError, match="clip"):
        await api.datasets.remove_recording(session, dataset, "sample.wav")
    with pytest.raises(exceptions.DataIntegrityError, match="clip"):
        await api.datasets.delete(session, dataset)

    assert await session.get(models.Dataset, dataset.id) is not None
    assert await session.get(models.Clip, clip.id) is not None
    binding = await session.scalar(
        select(models.DatasetRecording).where(
            models.DatasetRecording.dataset_id == dataset.id,
            models.DatasetRecording.recording_id == recording.id,
        )
    )
    assert binding is not None


async def test_deleting_one_dataset_keeps_recordings_bound_elsewhere(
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
        session,
        name="other",
        storage=schemas.DatasetStorageCreate(
            config=schemas.LocalDatasetStorageConfigCreate(base_dir=other_root)
        ),
    )
    recording = await api.datasets.register_recording(
        session, dataset, "sample.wav"
    )
    await api.datasets.register_recording(session, other, "sample.wav")

    await api.datasets.delete(session, dataset)

    assert await session.get(models.Recording, recording.id) is not None
    binding, _ = await api.recordings.resolve_recording_storage(
        session, recording.uuid, other.uuid
    )
    assert binding.path == Path("sample.wav")


async def test_deleting_dataset_prunes_unreferenced_global_recording(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    random_wav_factory(path=dataset_dir / "sample.wav")
    recording = await api.datasets.register_recording(
        session, dataset, "sample.wav"
    )

    await api.datasets.delete(session, dataset)

    assert await session.get(models.Dataset, dataset.id) is None
    assert await session.get(models.Recording, recording.id) is None
