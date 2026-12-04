"""Apply ordered preprocessing steps to decoded audio samples."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Annotated, Literal, Self

import numpy as np
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveFloat,
    PositiveInt,
    model_validator,
)
from scipy import signal

from whombat.core.audio.exceptions import PreprocessingStepError

__all__ = [
    "AudioBuffer",
    "ButterworthConfig",
    "PreprocessingConfig",
    "PreprocessingStepError",
    "ResampleConfig",
    "build_preprocess_step",
    "filter_audio",
    "preprocess",
    "resample_audio",
]


@dataclass(frozen=True)
class AudioBuffer:
    """Decoded samples shaped as (frames, channels) and their rate in Hz."""

    samples: np.ndarray
    samplerate: int

    def __iter__(self):
        """Iterate over the samples and samplerate."""
        yield self.samples
        yield self.samplerate


class ResampleConfig(BaseModel):
    """Change the sample rate using Fourier resampling."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["resample"] = "resample"
    target_samplerate: PositiveInt


class ButterworthConfig(BaseModel):
    """Select a zero-phase Butterworth filter with cutoffs in Hz."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    kind: Literal["butterworth"] = "butterworth"
    low_freq: PositiveFloat | None = None
    high_freq: PositiveFloat | None = None
    order: PositiveInt = 5

    @model_validator(mode="after")
    def validate_cutoffs(self) -> Self:
        """Require at least one cutoff and order the band-pass cutoffs."""
        if self.low_freq is None and self.high_freq is None:
            raise ValueError("At least one cutoff is required")
        if (
            self.low_freq is not None
            and self.high_freq is not None
            and self.low_freq >= self.high_freq
        ):
            raise ValueError("low_freq must be less than high_freq")
        return self


StepConfig = Annotated[
    ResampleConfig | ButterworthConfig, Field(discriminator="kind")
]


class PreprocessingConfig(BaseModel):
    """The steps to apply in order to a decoded clip or recording."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    steps: tuple[StepConfig, ...] = ()


def build_preprocess_step(
    step: StepConfig,
) -> Callable[[AudioBuffer], AudioBuffer]:
    """Build an audio transformation from a validated step.

    Parameters
    ----------
    step : StepConfig
        Configuration for one preprocessing operation.

    Returns
    -------
    Callable[[AudioBuffer], AudioBuffer]
        Transformation that uses the sample rate of the supplied buffer.
    """
    if isinstance(step, ResampleConfig):
        return partial(
            _resample_buffer, target_samplerate=step.target_samplerate
        )
    return partial(
        _filter_buffer,
        low_freq=step.low_freq,
        high_freq=step.high_freq,
        order=step.order,
    )


def _resample_buffer(
    audio: AudioBuffer, *, target_samplerate: int
) -> AudioBuffer:
    samples = resample_audio(
        audio.samples, audio.samplerate, target_samplerate
    )
    return (
        audio
        if samples is audio.samples
        else AudioBuffer(samples, target_samplerate)
    )


def _filter_buffer(
    audio: AudioBuffer,
    *,
    low_freq: float | None,
    high_freq: float | None,
    order: int,
) -> AudioBuffer:
    samples = filter_audio(
        audio.samples,
        audio.samplerate,
        low_freq=low_freq,
        high_freq=high_freq,
        order=order,
    )
    return AudioBuffer(samples, audio.samplerate)


def preprocess(audio: AudioBuffer, config: PreprocessingConfig) -> AudioBuffer:
    """Run configured steps in order, leaving input samples unchanged.

    Parameters
    ----------
    audio : AudioBuffer
        Decoded clip or recording and its current sample rate.
    config : PreprocessingConfig
        Ordered preprocessing steps.

    Returns
    -------
    AudioBuffer
        Processed samples and their current sample rate. An empty pipeline
        or same-rate resampling step can reuse its input buffer.

    Raises
    ------
    PreprocessingStepError
        The first step that fails to build or run, chained from its cause.
    """
    for index, step in enumerate(config.steps):
        try:
            audio = build_preprocess_step(step)(audio)
        except Exception as error:
            raise PreprocessingStepError(index, step.kind, error) from error
    return audio


def resample_audio(
    samples: np.ndarray, samplerate: int, target_samplerate: int
) -> np.ndarray:
    """Resample along the frame axis using Fourier resampling.

    Parameters
    ----------
    samples : numpy.ndarray
        Audio samples shaped as ``(frames, channels)``.
    samplerate : int
        Input sample rate in Hz.
    target_samplerate : int
        Output sample rate in Hz.

    Returns
    -------
    numpy.ndarray
        Samples at the target rate, with the output frame count rounded down.

    Raises
    ------
    ValueError
        Either sample rate is nonpositive.
    """
    if samplerate <= 0 or target_samplerate <= 0:
        raise ValueError("Sample rates must be positive")
    if samplerate == target_samplerate:
        return samples
    frames = len(samples) * target_samplerate // samplerate
    if frames == 0:
        return samples[:0]
    return np.asarray(signal.resample(samples, frames, axis=0))


def filter_audio(
    samples: np.ndarray,
    samplerate: int,
    *,
    low_freq: float | None = None,
    high_freq: float | None = None,
    order: int = 5,
) -> np.ndarray:
    """Apply a zero-phase Butterworth filter along the frame axis.

    Parameters
    ----------
    samples : numpy.ndarray
        Audio samples shaped as ``(frames, channels)``.
    samplerate : int
        Sample rate in Hz.
    low_freq : float, optional
        Lower cutoff in Hz for high-pass or band-pass filtering.
    high_freq : float, optional
        Upper cutoff in Hz for low-pass or band-pass filtering.
    order : int, default=5
        Butterworth filter order.

    Returns
    -------
    numpy.ndarray
        Filtered samples, or the input samples when both cutoffs are omitted.

    Raises
    ------
    ValueError
        The filter parameters are invalid or the audio is too short for
        forward-backward padding.
    """
    if low_freq is None:
        if high_freq is None:
            return samples
        cutoff = high_freq
        kind = "lowpass"
    elif high_freq is None:
        cutoff = low_freq
        kind = "highpass"
    else:
        cutoff = [low_freq, high_freq]
        kind = "bandpass"

    sos = signal.butter(order, cutoff, btype=kind, fs=samplerate, output="sos")
    return signal.sosfiltfilt(sos, samples, axis=0)
