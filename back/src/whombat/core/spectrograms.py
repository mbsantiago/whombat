"""Compute and transform NumPy time–frequency grids."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Annotated, Literal, Self

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator
from scipy import signal

from whombat.core.audio import AudioBuffer
from whombat.exceptions import WhombatError

__all__ = [
    "DecibelConfig",
    "NormalizationConfig",
    "PCENConfig",
    "Spectrogram",
    "SpectrogramTransformConfig",
    "SpectrogramTransformError",
    "build_spectrogram_transform",
    "compute_spectrogram",
    "normalize_spectrogram",
    "pcen",
    "to_decibels",
    "transform_spectrogram",
]


DEFAULT_PCEN_SMOOTH = 0.025
DEFAULT_PCEN_GAIN = 0.98
DEFAULT_PCEN_BIAS = 2.0
DEFAULT_PCEN_POWER = 0.5
DEFAULT_PCEN_EPS = 1e-6


@dataclass(frozen=True)
class Spectrogram:
    """Values indexed by frequency then time, with explicit axis coordinates."""

    values: np.ndarray
    frequencies_hz: np.ndarray
    times_seconds: np.ndarray


class PCENConfig(BaseModel):
    """Configure PCEN smoothing, gain control, and compression."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    kind: Literal["pcen"] = "pcen"
    smooth: Annotated[float, Field(gt=0, le=1)] = DEFAULT_PCEN_SMOOTH
    gain: Annotated[float, Field(ge=0)] = DEFAULT_PCEN_GAIN
    bias: Annotated[float, Field(gt=0)] = DEFAULT_PCEN_BIAS
    power: Annotated[float, Field(gt=0)] = DEFAULT_PCEN_POWER
    eps: Annotated[float, Field(gt=0)] = DEFAULT_PCEN_EPS


class DecibelConfig(BaseModel):
    """Convert amplitude ratios to decibels."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["decibels"] = "decibels"
    peak_relative: bool = False
    floor_db: Annotated[FiniteFloat, Field(le=0)] = -200.0


class NormalizationConfig(BaseModel):
    """Map input values between two bounds to the range [0, 1]."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["normalize"] = "normalize"
    min_value: FiniteFloat
    max_value: FiniteFloat

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        """Require ordered normalization bounds."""
        if self.min_value > self.max_value:
            raise ValueError("Normalization bounds must be ordered")
        return self


_Padding = Literal["zeros", "edge", "even", "odd"]


TransformStepConfig = Annotated[
    PCENConfig | DecibelConfig | NormalizationConfig,
    Field(discriminator="kind"),
]


class SpectrogramTransformConfig(BaseModel):
    """Ordered transformations of spectrogram values."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    steps: tuple[TransformStepConfig, ...] = ()


class SpectrogramTransformError(ValueError, WhombatError):
    """Identify a failed transform by its zero-based index and kind."""

    def __init__(self, step_index: int, kind: str, cause: Exception) -> None:
        self.step_index = step_index
        self.kind = kind
        super().__init__(
            f"Spectrogram transform {step_index} ({kind}): {cause}"
        )


def compute_spectrogram(
    audio: AudioBuffer,
    *,
    window_size: float = 0.025,
    overlap: float = 0.5,
    window: str | tuple[str, float] = "hann",
    channel: int = 0,
    n_window: int | None = None,
    n_fft: int | None = None,
    padding: _Padding = "zeros",
    pad_end: bool = True,
    detrend: Literal["constant", "linear"] | None = None,
) -> Spectrogram:
    """Compute a linear-magnitude spectrogram from a selected channel.

    Parameters
    ----------
    audio : AudioBuffer
        Decoded recording or clip, with samples indexed by frame and channel.
    window_size : float, default=0.025
        Window length in seconds.
    overlap : float, default=0.5
        Fraction of the window shared by adjacent frames.
    window : str or tuple, default="hann"
        SciPy window name or a name with its parameter. Bare Kaiser uses beta 14.
    channel : int, default=0
        Zero-based audio channel.
    n_window : int, optional
        Window length in samples, overriding ``window_size``.
    n_fft : int, optional
        FFT length in samples; defaults to the effective window length.
    padding : {"zeros", "edge", "even", "odd"}, default="zeros"
        Boundary extension for ordinary clips.
    pad_end : bool, default=True
        Round the trailing frame grid up to a whole hop when the final
        window overlaps the clip.
    detrend : {"constant", "linear"}, optional
        Trend to remove from each window. The default preserves the input.

    Returns
    -------
    Spectrogram
        Magnitude values and window centers relative to the input start.
        A clip shorter than one window yields one zero-padded frame.

    Raises
    ------
    ValueError
        Audio is empty or has an invalid rate, channel, window, or hop.

    Notes
    -----
    Uses SciPy's one-sided `ShortTimeFFT <https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.ShortTimeFFT.html>`_
    for real audio. Coordinates identify the centers of the analysis windows
    and the frequencies of their FFT bins.
    """
    if audio.samples.ndim != 2 or not len(audio.samples):
        raise ValueError("Expected nonempty audio with frame and channel axes")
    if not 0 <= channel < audio.samples.shape[1]:
        raise ValueError("Channel is outside the audio channel range")
    if audio.samplerate <= 0 or (
        n_window is None and (not np.isfinite(window_size) or window_size <= 0)
    ):
        raise ValueError(
            "Sample rate and window size must be positive and finite"
        )
    if not 0 <= overlap < 1:
        raise ValueError("Overlap must be at least zero and less than one")

    rate = audio.samplerate
    if n_window is None:
        frames = int(window_size * rate)
        hop_size = (1 - overlap) * window_size
        overlap_frames = int((window_size - hop_size) * rate)
    else:
        frames = n_window
        overlap_frames = int(frames * overlap)
    hop = frames - overlap_frames
    if frames <= 0 or hop <= 0:
        raise ValueError("Window and overlap must give a positive sample hop")
    if n_fft is not None and n_fft < frames:
        raise ValueError("FFT length must be at least the window length")

    window_spec = ("kaiser", 14) if window == "kaiser" else window
    window_samples = np.asarray(signal.get_window(window_spec, frames))
    stft = signal.ShortTimeFFT(
        window_samples,
        hop,
        rate,
        mfft=n_fft,
        fft_mode="onesided",
        scale_to="magnitude",
    )
    samples = audio.samples[:, channel]
    if len(samples) < frames:
        samples = np.pad(samples, (0, frames - len(samples)))
        offset = stft.m_num_mid
        coefficients = stft.stft_detrend(
            samples, detrend, p0=0, p1=1, k_offset=offset
        )
        times = stft.t(len(samples), p0=0, p1=1, k_offset=offset)
        return Spectrogram(np.abs(coefficients), stft.f, times)

    # The legacy grid starts at zero and extends to the final complete hop
    # after boundary extension. Odd windows extend by one fewer sample.
    span = len(samples) - frames % 2
    last_frame = (span + (hop - 1 if pad_end else 0)) // hop
    # A frame starting at or after the clip end contains only padding.
    overlap_stop = (len(samples) + stft.m_num_mid - 1) // hop + 1
    stop = min(last_frame + 1, overlap_stop, stft.p_max(len(samples)))
    coefficients = stft.stft_detrend(
        samples, detrend, p0=0, p1=stop, padding=padding
    )
    times = stft.t(len(samples), p0=0, p1=stop)
    return Spectrogram(np.abs(coefficients), stft.f, times)


def pcen(
    spectrogram: Spectrogram,
    *,
    smooth: float = DEFAULT_PCEN_SMOOTH,
    gain: float = DEFAULT_PCEN_GAIN,
    bias: float = DEFAULT_PCEN_BIAS,
    power: float = DEFAULT_PCEN_POWER,
    eps: float = DEFAULT_PCEN_EPS,
) -> Spectrogram:
    """Apply per-channel energy normalization along the time axis.

    Parameters
    ----------
    spectrogram : Spectrogram
        Finite, nonnegative two-dimensional grid to smooth and compress.
    smooth : float, default=0.025
        Smoothing coefficient per time bin, in (0, 1].
    gain : float, default=0.98
        Nonnegative gain-control exponent.
    bias : float, default=2.0
        Positive compression offset.
    power : float, default=0.5
        Positive compression exponent.
    eps : float, default=1e-6
        Positive stabilizer for the gain denominator.

    Returns
    -------
    Spectrogram
        PCEN values on the original grid.

    Raises
    ------
    ValueError
        Input values are negative or nonfinite, or a parameter is invalid.
    """
    values = spectrogram.values
    if not np.all(np.isfinite(values)) or np.any(values < 0):
        raise ValueError("PCEN requires finite, nonnegative values")
    if not (
        np.isfinite([smooth, gain, bias, power, eps]).all()
        and 0 < smooth <= 1
        and gain >= 0
        and min(bias, power, eps) > 0
    ):
        raise ValueError("Invalid PCEN parameters")
    smoothed = np.asarray(
        signal.lfilter([smooth], [1, smooth - 1], values, axis=-1)
    )
    compressed = bias**power * np.expm1(
        power * np.log1p(values / ((eps + smoothed) ** gain * bias))
    )
    return replace(spectrogram, values=compressed)


def to_decibels(
    spectrogram: Spectrogram,
    *,
    peak_relative: bool = False,
    floor_db: float = -200.0,
) -> Spectrogram:
    """Convert amplitude ratios to finite decibel values.

    Parameters
    ----------
    spectrogram : Spectrogram
        Nonnegative amplitude-like values in any units.
    peak_relative : bool, default=False
        Use a positive grid peak as reference. Fixed-reference and silent
        grids use a reference of 1.0.
    floor_db : float, default=-200.0
        Finite lower bound for the output, including zero-valued bins.

    Returns
    -------
    Spectrogram
        Amplitude decibels on the original grid.
    """
    if not np.isfinite(floor_db) or floor_db > 0:
        raise ValueError("Decibel floor must be finite and nonpositive")
    values = spectrogram.values
    reference = float(values.max()) if peak_relative else 1.0
    reference = reference if reference > 0 else 1.0
    # Work in log space to avoid overflow or underflow in values / reference.
    db = np.full(values.shape, -np.inf, dtype=float)
    np.log10(values, out=db, where=values > 0)
    db = np.maximum(20 * (db - np.log10(reference)), floor_db)
    return replace(spectrogram, values=db)


def normalize_spectrogram(
    spectrogram: Spectrogram, *, min_value: float, max_value: float
) -> Spectrogram:
    """Map values between the configured bounds to [0, 1].

    Parameters
    ----------
    spectrogram : Spectrogram
        Input time–frequency grid in any units.
    min_value : float
        Input value mapped to zero.
    max_value : float
        Input value mapped to one. Equal bounds yield zeros.

    Returns
    -------
    Spectrogram
        Normalized values saturated to the range [0, 1].
    """
    if not (
        np.isfinite(min_value)
        and np.isfinite(max_value)
        and min_value <= max_value
    ):
        raise ValueError("Normalization bounds must be finite and ordered")
    if min_value == max_value:
        values = np.zeros_like(spectrogram.values, dtype=float)
    else:
        clipped = np.clip(spectrogram.values, min_value, max_value)
        values = (clipped - min_value) / (max_value - min_value)
    return replace(spectrogram, values=values)


def build_spectrogram_transform(
    step: TransformStepConfig,
) -> Callable[[Spectrogram], Spectrogram]:
    """Build a callable for a validated transform step.

    Parameters
    ----------
    step : TransformStepConfig
        Configuration for one transformation.

    Returns
    -------
    callable
        Transformation from one spectrogram to the next.

    Raises
    ------
    NotImplementedError
        The step configuration type is unsupported.
    """
    match step:
        case PCENConfig():
            return partial(
                pcen,
                smooth=step.smooth,
                gain=step.gain,
                bias=step.bias,
                power=step.power,
                eps=step.eps,
            )
        case DecibelConfig():
            return partial(
                to_decibels,
                peak_relative=step.peak_relative,
                floor_db=step.floor_db,
            )
        case NormalizationConfig():
            return partial(
                normalize_spectrogram,
                min_value=step.min_value,
                max_value=step.max_value,
            )
        case _:
            raise NotImplementedError(
                f"Unsupported spectrogram transform: {type(step).__name__}"
            )


def transform_spectrogram(
    spectrogram: Spectrogram, config: SpectrogramTransformConfig
) -> Spectrogram:
    """Apply transforms in the configured order.

    Parameters
    ----------
    spectrogram : Spectrogram
        Input time–frequency grid.
    config : SpectrogramTransformConfig
        Ordered transformations from one spectrogram to the next.

    Returns
    -------
    Spectrogram
        Result of the final transformation, or the input for an empty sequence.

    Raises
    ------
    SpectrogramTransformError
        The first step that fails to build or run, chained from its cause.
    """
    for index, step in enumerate(config.steps):
        try:
            spectrogram = build_spectrogram_transform(step)(spectrogram)
        except Exception as error:
            raise SpectrogramTransformError(index, step.kind, error) from error
    return spectrogram
