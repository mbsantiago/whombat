"""REST API routes for spectrograms."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from whombat import api, schemas
from whombat.core import images
from whombat.routes.dependencies import Session, WhombatSettings

__all__ = ["spectrograms_router"]

spectrograms_router = APIRouter()


@spectrograms_router.get(
    "/",
)
async def get_spectrogram(
    session: Session,
    settings: WhombatSettings,
    recording_uuid: UUID,
    start_time: float,
    end_time: float,
    audio_parameters: Annotated[
        schemas.AudioParameters, Depends(schemas.AudioParameters)
    ],
    spectrogram_parameters: Annotated[
        schemas.SpectrogramParameters,
        Depends(schemas.SpectrogramParameters),
    ],
) -> Response:
    """Get a spectrogram for a recording.

    Parameters
    ----------
    session : Session
        SQLAlchemy session.
    recording_id : int
        Recording ID.
    start_time : float
        Start time in seconds.
    end_time : float
        End time in seconds.
    parameters : SpectrogramParameters
        Spectrogram parameters.

    Returns
    -------
    Response
        Spectrogram image.

    """
    recording = await api.recordings.get(session, recording_uuid)

    data = api.compute_spectrogram(
        recording,
        start_time,
        end_time,
        audio_parameters,
        spectrogram_parameters,
        audio_dir=settings.audio_dir,
    )

    # Normalize.
    if spectrogram_parameters.normalize:
        data_min = data.min()
        data_max = data.max()
        data = data - data_min
        data_range = data_max - data_min
        if data_range > 0:
            data = data / data_range

    image = images.array_to_image(
        data,
        cmap=spectrogram_parameters.cmap,
    )

    buffer = images.image_to_buffer(image)

    return Response(
        content=buffer.read(),
        media_type="image/png",
    )


@spectrograms_router.get(
    "/datasets/{dataset_uuid}/recordings/{recording_uuid}/",
)
async def get_dataset_recording_spectrogram(
    dataset_uuid: UUID,
    recording_uuid: UUID,
    session: Session,
    start_time: float,
    end_time: float,
    audio_parameters: Annotated[
        schemas.AudioParameters, Depends(schemas.AudioParameters)
    ],
    spectrogram_parameters: Annotated[
        schemas.SpectrogramParameters,
        Depends(schemas.SpectrogramParameters),
    ],
) -> Response:
    (
        dataset_recording,
        storage,
    ) = await api.recordings.resolve_recording_storage(
        session,
        recording_uuid,
        dataset_uuid=dataset_uuid,
    )
    recording = schemas.Recording.model_validate(dataset_recording.recording)

    data = api.compute_spectrogram(
        recording,
        start_time,
        end_time,
        audio_parameters,
        spectrogram_parameters,
        path=storage.resolve_path(dataset_recording.path),
    )

    if spectrogram_parameters.normalize:
        data_min = data.min()
        data_max = data.max()
        data = data - data_min
        data_range = data_max - data_min
        if data_range > 0:
            data = data / data_range

    image = images.array_to_image(
        data,
        cmap=spectrogram_parameters.cmap,
    )

    buffer = images.image_to_buffer(image)

    return Response(
        content=buffer.read(),
        media_type="image/png",
    )
