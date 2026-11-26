"""REST API routes for spectrogram images."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from whombat import api, schemas
from whombat.core import images, spectrograms
from whombat.core.audio import AudioBuffer
from whombat.routes.audio import audio_storage_errors, preprocess_audio
from whombat.routes.dependencies import Session

__all__ = ["spectrograms_router"]

spectrograms_router = APIRouter()


def _spectrogram_response(
    audio: AudioBuffer,
    audio_parameters: schemas.AudioParameters,
    parameters: schemas.SpectrogramParameters,
) -> Response:
    audio = preprocess_audio(audio, audio_parameters)
    grid = spectrograms.compute_spectrogram(
        audio,
        window_size=parameters.window_size,
        overlap=parameters.overlap,
        window=parameters.window,
        channel=parameters.channel,
    )
    steps: list[
        spectrograms.PCENConfig
        | spectrograms.DecibelConfig
        | spectrograms.NormalizationConfig
    ] = []
    if parameters.pcen:
        steps.append(spectrograms.PCENConfig())
    steps.extend(
        [
            spectrograms.DecibelConfig(
                peak_relative=parameters.normalize,
                floor_db=min(-200.0, parameters.min_dB),
            ),
            spectrograms.NormalizationConfig(
                min_value=parameters.min_dB,
                max_value=parameters.max_dB,
            ),
        ]
    )
    rendered = spectrograms.transform_spectrogram(
        grid, spectrograms.SpectrogramTransformConfig(steps=tuple(steps))
    )
    image = images.array_to_image(rendered.values, cmap=parameters.cmap)
    return Response(
        images.image_to_buffer(image).getvalue(), media_type="image/png"
    )


@spectrograms_router.get("/")
async def get_spectrogram(
    session: Session,
    recording_uuid: UUID,
    start_time: float,
    end_time: float,
    audio_parameters: Annotated[
        schemas.AudioParameters, Depends(schemas.AudioParameters)
    ],
    spectrogram_parameters: Annotated[
        schemas.SpectrogramParameters, Depends(schemas.SpectrogramParameters)
    ],
) -> Response:
    """Render a recording clip through an available dataset binding."""
    recording = await api.recordings.get(session, recording_uuid)
    with audio_storage_errors():
        audio = await api.audio.load_recording(
            session, recording, start_time=start_time, end_time=end_time
        )
    return _spectrogram_response(
        AudioBuffer(*audio), audio_parameters, spectrogram_parameters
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
        schemas.SpectrogramParameters, Depends(schemas.SpectrogramParameters)
    ],
) -> Response:
    """Render a recording clip from the selected dataset binding."""
    dataset = await api.datasets.get(session, dataset_uuid)
    recording = await api.recordings.get(session, recording_uuid)
    with audio_storage_errors():
        audio = await api.audio.load_recording(
            session,
            recording,
            dataset=dataset,
            start_time=start_time,
            end_time=end_time,
        )
    return _spectrogram_response(
        AudioBuffer(*audio), audio_parameters, spectrogram_parameters
    )
