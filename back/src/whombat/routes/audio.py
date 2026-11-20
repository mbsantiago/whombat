"""REST API routes for audio."""

from io import BytesIO
from pathlib import Path
from typing import Annotated
from uuid import UUID

import soundfile as sf
from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.routes.dependencies import Session, WhombatSettings

__all__ = ["audio_router"]

audio_router = APIRouter()

CHUNK_SIZE = 1024 * 256


async def _resolve_dataset_recording_path(
    session: AsyncSession,
    dataset_uuid: UUID,
    recording_uuid: UUID,
) -> tuple[schemas.Recording, Path]:
    (
        dataset_recording,
        storage,
    ) = await api.recordings.resolve_recording_storage(
        session,
        recording_uuid,
        dataset_uuid=dataset_uuid,
    )
    recording = schemas.Recording.model_validate(dataset_recording.recording)
    return recording, storage.resolve_path(dataset_recording.path)


@audio_router.get("/stream/")
async def stream_recording_audio(
    session: Session,
    settings: WhombatSettings,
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
    settings
        Whombat settings.
    recording_uuid
        The ID of the recording.

    Returns
    -------
    Response
        The audio file.
    """
    audio_dir = settings.audio_dir
    recording = await api.recordings.get(
        session,
        recording_uuid,
    )

    start, _ = range.replace("bytes=", "").split("-")
    start = int(start)

    if start_time is not None:
        start_time = start_time * recording.time_expansion

    if end_time is not None:
        end_time = end_time * recording.time_expansion

    if recording.path is None:
        raise HTTPException(
            status_code=404, detail="Recording audio unavailable"
        )

    data, start, end, filesize = api.load_clip_bytes(
        path=audio_dir / recording.path,
        start=start,
        frames=CHUNK_SIZE,
        speed=speed * recording.time_expansion,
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
    settings: WhombatSettings,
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
    settings
        Whombat settings.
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

    audio = api.load_audio(
        recording,
        start_time=start_time,
        end_time=end_time,
        audio_parameters=audio_parameters,
        audio_dir=settings.audio_dir,
    )

    # Get the samplerate and recording ID.
    samplerate = int(1 / audio.time.attrs["step"])
    id = audio.attrs["recording_id"]

    # Write the audio to a buffer.
    buffer = BytesIO()
    sf.write(buffer, audio.data, samplerate, format="WAV")
    buffer.seek(0)

    # Return the audio.
    return StreamingResponse(
        content=buffer,
        media_type="audio/wav",
        headers={"Content-Disposition": f"attachment; filename={id}.wav"},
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
    recording, path = await _resolve_dataset_recording_path(
        session,
        dataset_uuid,
        recording_uuid,
    )

    audio = api.load_audio(
        recording,
        start_time=start_time,
        end_time=end_time,
        audio_parameters=audio_parameters,
        path=path,
    )

    samplerate = int(1 / audio.time.attrs["step"])
    id = audio.attrs["recording_id"]

    buffer = BytesIO()
    sf.write(buffer, audio.data, samplerate, format="WAV")
    buffer.seek(0)

    return StreamingResponse(
        content=buffer,
        media_type="audio/wav",
        headers={"Content-Disposition": f"attachment; filename={id}.wav"},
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
    recording, path = await _resolve_dataset_recording_path(
        session,
        dataset_uuid,
        recording_uuid,
    )

    start, _ = range.replace("bytes=", "").split("-")
    start = int(start)

    if start_time is not None:
        start_time = start_time * recording.time_expansion

    if end_time is not None:
        end_time = end_time * recording.time_expansion

    data, start, end, filesize = api.load_clip_bytes(
        path=path,
        start=start,
        frames=CHUNK_SIZE,
        speed=speed * recording.time_expansion,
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
