"""Load audio through dataset storage bindings."""

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, schemas
from whombat.api.datasets import datasets
from whombat.api.recordings import recordings
from whombat.core import audio as core_audio
from whombat.core.storages import DatasetStorage

__all__ = [
    "load_recording",
    "load_clip",
    "load_dataset_recording",
    "load_recording_bytes",
    "load_clip_bytes",
]


async def _resolve_reader(
    session: AsyncSession,
    recording: schemas.Recording,
    dataset: schemas.Dataset | None,
) -> tuple[DatasetStorage, str]:
    if dataset is None:
        return await recordings.resolve_storage(session, recording)
    locator = await datasets.get_recording_locator(session, dataset, recording)
    return await datasets.get_storage(session, dataset), locator


async def load_recording(
    session: AsyncSession,
    recording: schemas.Recording,
    *,
    dataset: schemas.Dataset | None = None,
    start_time: float = 0,
    end_time: float | None = None,
) -> tuple[np.ndarray, int]:
    """Read recording samples, preferring an explicit dataset when supplied."""
    storage, locator = await _resolve_reader(session, recording, dataset)
    with storage.open_recording(locator) as reader:
        return core_audio.load_audio(
            reader,
            start_time=start_time,
            end_time=end_time,
            time_expansion=recording.time_expansion,
        )


async def load_clip(
    session: AsyncSession,
    clip: schemas.Clip,
    *,
    dataset: schemas.Dataset | None = None,
    start_time: float | None = None,
    end_time: float | None = None,
) -> tuple[np.ndarray, int]:
    """Read a clip interval, optionally narrowed within its bounds."""
    first = clip.start_time if start_time is None else start_time
    last = clip.end_time if end_time is None else end_time
    if first < clip.start_time or last > clip.end_time:
        raise ValueError("Requested interval must be within the clip")
    return await load_recording(
        session,
        clip.recording,
        dataset=dataset,
        start_time=first,
        end_time=last,
    )


async def load_dataset_recording(
    session: AsyncSession,
    dataset: schemas.Dataset,
    locator: str,
    *,
    time_expansion: float | None = None,
    start_time: float = 0,
    end_time: float | None = None,
) -> tuple[np.ndarray, int]:
    """Read a locator, including audio awaiting dataset registration."""
    storage = await datasets.get_storage(session, dataset)
    normalized = storage.normalize_locator(locator)
    if time_expansion is None:
        try:
            recording = await datasets.get_recording(
                session, dataset, normalized
            )
        except exceptions.NotFoundError:
            time_expansion = 1
        else:
            time_expansion = recording.time_expansion
    with storage.open_recording(normalized) as reader:
        return core_audio.load_audio(
            reader,
            start_time=start_time,
            end_time=end_time,
            time_expansion=time_expansion,
        )


async def load_recording_bytes(
    session: AsyncSession,
    recording: schemas.Recording,
    *,
    start_time: float | None = None,
    end_time: float | None = None,
    dataset: schemas.Dataset | None = None,
    start: int = 0,
    frames: int = 8192,
    speed: float = 1,
    bit_depth: int = 16,
) -> tuple[bytes, int, int, int]:
    """Stream a clip as PCM WAV chunks through its storage binding."""
    storage, locator = await _resolve_reader(session, recording, dataset)
    with storage.open_recording(locator) as reader:
        return core_audio.load_audio_bytes(
            reader,
            start=start,
            frames=frames,
            speed=speed,
            time_expansion=recording.time_expansion,
            bit_depth=bit_depth,
            start_time=start_time,
            end_time=end_time,
        )


async def load_clip_bytes(
    session: AsyncSession,
    clip: schemas.Clip,
    *,
    dataset: schemas.Dataset | None = None,
    start: int = 0,
    frames: int = 8192,
    speed: float = 1,
    bit_depth: int = 16,
) -> tuple[bytes, int, int, int]:
    """Stream a clip as PCM WAV chunks through its storage binding."""
    storage, locator = await _resolve_reader(session, clip.recording, dataset)
    with storage.open_recording(locator) as reader:
        return core_audio.load_audio_bytes(
            reader,
            start=start,
            frames=frames,
            speed=speed,
            time_expansion=clip.recording.time_expansion,
            start_time=clip.start_time,
            end_time=clip.end_time,
            bit_depth=bit_depth,
        )
