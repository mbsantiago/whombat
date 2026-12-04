"""REST API routes for audio."""

from collections.abc import Generator
from contextlib import contextmanager
from io import BytesIO
from typing import Annotated
from uuid import UUID

import soundfile as sf
from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.responses import StreamingResponse

from whombat import api, schemas
from whombat.core.audio import (
    AudioBuffer,
    ButterworthConfig,
    PreprocessingConfig,
    ResampleConfig,
    preprocess,
)
from whombat.core.storages import (
    RecordingNotFoundError,
    StorageResolutionError,
    StorageUnavailableError,
)
from whombat.routes.dependencies import Session

__all__ = ["audio_router", "audio_storage_errors", "preprocess_audio"]

audio_router = APIRouter()

CHUNK_SIZE = 1024 * 256


@contextmanager
def audio_storage_errors() -> Generator[None]:
    """Translate audio storage failures into HTTP responses."""
    try:
        yield
    except (RecordingNotFoundError, StorageResolutionError) as error:
        raise HTTPException(404, "Recording audio unavailable") from error
    except StorageUnavailableError as error:
        raise HTTPException(503, "Recording storage unavailable") from error


def preprocess_audio(
    audio: AudioBuffer, parameters: schemas.AudioParameters
) -> AudioBuffer:
    """Apply HTTP audio options in resample-then-filter order.

    Parameters
    ----------
    audio : AudioBuffer
        Decoded samples and their current sample rate.
    parameters : AudioParameters
        Resampling and filtering options from the request.

    Returns
    -------
    AudioBuffer
        Processed samples and their current sample rate.
    """
    steps: list[ResampleConfig | ButterworthConfig] = []
    if parameters.resample:
        steps.append(ResampleConfig(target_samplerate=parameters.samplerate))
    if parameters.low_freq is not None or parameters.high_freq is not None:
        steps.append(
            ButterworthConfig(
                low_freq=parameters.low_freq,
                high_freq=parameters.high_freq,
                order=parameters.filter_order,
            )
        )
    return preprocess(audio, PreprocessingConfig(steps=tuple(steps)))


def _wav_download(
    audio: AudioBuffer,
    recording_uuid: UUID,
    parameters: schemas.AudioParameters,
) -> StreamingResponse:
    processed = preprocess_audio(audio, parameters)

    buffer = BytesIO()
    sf.write(buffer, processed.samples, processed.samplerate, format="WAV")
    buffer.seek(0)
    return StreamingResponse(
        content=buffer,
        media_type="audio/wav",
        headers={
            "Content-Disposition": f"attachment; filename={recording_uuid}.wav"
        },
    )


@audio_router.get("/stream/")
async def stream_recording_audio(
    session: Session,
    recording_uuid: UUID,
    start_time: float | None = None,
    end_time: float | None = None,
    speed: float = 1,
    range: str = Header(None),
) -> Response:
    """Stream the audio of a recording.

    Parameters
    ----------
    session
        Database session.
    recording_uuid
        The ID of the recording.

    Returns
    -------
    Response
        The audio file.
    """
    recording = await api.recordings.get(
        session,
        recording_uuid,
    )

    start, _ = range.replace("bytes=", "").split("-")
    start = int(start)

    with audio_storage_errors():
        data, start, end, filesize = await api.audio.load_recording_bytes(
            session,
            recording,
            start=start,
            frames=CHUNK_SIZE,
            speed=speed,
            start_time=start_time,
            end_time=end_time,
        )

    headers = {
        "Content-Range": f"bytes {start}-{end - 1}/{filesize}",
        "Content-Length": f"{len(data)}",
        "Accept-Ranges": "bytes",
    }
    return Response(
        content=data,
        status_code=206,
        media_type="audio/wav",
        headers=headers,
    )


@audio_router.get("/download/")
async def download_recording_audio(
    session: Session,
    recording_uuid: UUID,
    audio_parameters: Annotated[
        schemas.AudioParameters,
        Depends(schemas.AudioParameters),
    ],
    start_time: float | None = None,
    end_time: float | None = None,
) -> StreamingResponse:
    """Get audio for a recording.

    Parameters
    ----------
    session
        Database session.
    recording_uuid
        The UUID of the recording.
    start_time
        The start time of the audio to return, by default None. If None, the
        audio will start at the beginning of the recording.
    end_time
        The end time of the audio to return, by default None. If None, the
        audio will end at the end of the recording.
    audio_parameters
        Audio parameters to use when processing the audio. Includes
        resampling and filtering parameters.

    Returns
    -------
    Response
        The audio file.
    """
    recording = await api.recordings.get(session, recording_uuid)

    with audio_storage_errors():
        audio, samplerate = await api.audio.load_recording(
            session,
            recording,
            start_time=start_time or 0,
            end_time=end_time,
        )
    return _wav_download(
        AudioBuffer(audio, samplerate), recording.uuid, audio_parameters
    )


@audio_router.get(
    "/datasets/{dataset_uuid}/recordings/{recording_uuid}/download/"
)
async def download_dataset_recording_audio(
    dataset_uuid: UUID,
    recording_uuid: UUID,
    session: Session,
    audio_parameters: Annotated[
        schemas.AudioParameters,
        Depends(schemas.AudioParameters),
    ],
    start_time: float | None = None,
    end_time: float | None = None,
) -> StreamingResponse:
    recording = await api.recordings.get(session, recording_uuid)
    dataset = await api.datasets.get(session, dataset_uuid)

    with audio_storage_errors():
        audio, samplerate = await api.audio.load_recording(
            session,
            recording,
            dataset=dataset,
            start_time=start_time or 0,
            end_time=end_time,
        )
    return _wav_download(
        AudioBuffer(audio, samplerate), recording.uuid, audio_parameters
    )


@audio_router.get(
    "/datasets/{dataset_uuid}/recordings/{recording_uuid}/stream/"
)
async def stream_dataset_recording_audio(
    dataset_uuid: UUID,
    recording_uuid: UUID,
    session: Session,
    start_time: float | None = None,
    end_time: float | None = None,
    speed: float = 1,
    range: str = Header(None),
) -> Response:
    recording = await api.recordings.get(session, recording_uuid)
    dataset = await api.datasets.get(session, dataset_uuid)

    start, _ = range.replace("bytes=", "").split("-")
    start = int(start)

    with audio_storage_errors():
        data, start, end, filesize = await api.audio.load_recording_bytes(
            session,
            recording,
            dataset=dataset,
            start=start,
            frames=CHUNK_SIZE,
            speed=speed,
            start_time=start_time,
            end_time=end_time,
        )

    headers = {
        "Content-Range": f"bytes {start}-{end - 1}/{filesize}",
        "Content-Length": f"{len(data)}",
        "Accept-Ranges": "bytes",
    }
    return Response(
        content=data,
        status_code=206,
        media_type="audio/wav",
        headers=headers,
    )
