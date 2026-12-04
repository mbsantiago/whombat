"""Schemas for spectrograms."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

__all__ = [
    "SpectrogramParameters",
    "STFTParameters",
    "AmplitudeParameters",
    "Scale",
    "Window",
]

Window = Literal[
    "boxcar",
    "triang",
    "bartlett",
    "flattop",
    "parzen",
    "bohman",
    "blackman",
    "blackmanharris",
    "nuttall",
    "barthann",
    "hamming",
    "hann",
    "kaiser",
]


class STFTParameters(BaseModel):
    """Parameters for STFT computation."""

    window_size: float = 0.025
    """Size of FFT window in seconds."""

    overlap: float = Field(default=0.5, gt=0.0, le=1.0)
    """Window overlap as a fraction of window size."""

    window: Window = "hann"
    """Window function."""

    @field_validator("window_size", "overlap")
    @classmethod
    def check_positive(cls, value):
        """Check that window size and hop size are positive."""
        if value <= 0:
            raise ValueError("Window size and overlap must be positive.")
        return value


Scale = Literal["amplitude", "power", "dB"]


class AmplitudeParameters(BaseModel):
    """Parameters for decibel reference and display contrast."""

    scale: Scale = "dB"
    """Legacy scale parameter; PNG rendering uses decibels."""

    clamp: bool = False
    """Legacy clamp parameter; PNG rendering saturates at the dB bounds."""

    min_dB: float = -100.0
    """Decibel value mapped to the bottom of the colormap."""

    max_dB: float = 0
    """Decibel value mapped to the top of the colormap."""

    normalize: bool = True
    """Choose the positive clip peak as the 0 dB reference.

    The peak is measured after optional PCEN. Fixed-reference mode uses 1.0.
    Both modes map the configured dB bounds to the colormap. Clip-relative
    colors can vary across adjacent images because each clip has its own peak.
    """

    @field_validator("min_dB", "max_dB")
    @classmethod
    def check_db_are_negative(cls, value):
        """Check that min_dB and max_dB are non positive."""
        if value > 0:
            raise ValueError("min_dB and max_dB must be non positive.")
        return value

    @model_validator(mode="after")
    def check_min_dB_and_max_dB(self):
        """Check that min_dB is less than max_dB."""
        if self.min_dB > self.max_dB:
            raise ValueError("min_dB must be less than max_dB.")
        return self


class SpectrogramParameters(STFTParameters, AmplitudeParameters):
    """Parameters for spectrogram computation."""

    channel: int = 0
    """Channel to use for spectrogram computation."""

    pcen: bool = True
    """Whether to apply PCEN for de-noising."""

    cmap: str = "gray"
    """Colormap to use for spectrogram."""
