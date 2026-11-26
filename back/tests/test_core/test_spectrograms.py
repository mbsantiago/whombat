"""Tests for spectrogram grids and value transforms."""

import numpy as np
import pytest
from pydantic import ValidationError

from whombat.core.audio import AudioBuffer
from whombat.core.spectrograms import (
    DecibelConfig,
    PCENConfig,
    Spectrogram,
    SpectrogramTransformConfig,
    SpectrogramTransformError,
    compute_spectrogram,
    normalize_spectrogram,
    pcen,
    to_decibels,
    transform_spectrogram,
)


class TestComputeSpectrogram:
    def test_centered_grid_and_magnitude_of_selected_tone(self) -> None:
        time = np.arange(800) / 8_000
        samples = np.column_stack(
            (np.zeros_like(time), 0.5 * np.sin(2 * np.pi * 400 * time))
        )
        grid = compute_spectrogram(AudioBuffer(samples, 8_000), channel=1)

        # At 8 kHz, 25 ms gives 200 samples: 101 one-sided bins at 40 Hz
        # spacing. A 100-sample hop gives nine centers from 0 to 100 ms.
        assert grid.values.shape == (101, 9)
        np.testing.assert_allclose(grid.times_seconds, np.arange(9) / 80)
        np.testing.assert_allclose(grid.frequencies_hz, np.arange(101) * 40)
        middle = grid.values[:, 4]
        assert grid.frequencies_hz[middle.argmax()] == 400
        # The positive-frequency bin contains half the sine's peak amplitude.
        assert middle.max() == pytest.approx(0.25)

    def test_window_and_fft_lengths_are_independent(self) -> None:
        audio = AudioBuffer(np.ones((800, 1)), 8_000)
        grid = compute_spectrogram(audio, n_window=160, n_fft=320)

        # The 160-sample window sets the 80-sample hop; the 320-point FFT
        # sets the 161 one-sided bins and their 25 Hz spacing.
        assert grid.values.shape == (161, 11)
        np.testing.assert_allclose(grid.times_seconds, np.arange(11) / 100)
        np.testing.assert_allclose(grid.frequencies_hz, np.arange(161) * 25)

    def test_omits_trailing_window_with_only_padding(self) -> None:
        audio = AudioBuffer(np.ones((201, 1)), 8_000)
        grid = compute_spectrogram(
            audio, n_window=200, window="boxcar", overlap=0
        )

        # The window centered at sample 400 starts at 300, beyond the clip.
        np.testing.assert_allclose(grid.times_seconds, [0, 0.025])
        np.testing.assert_allclose(grid.values[0], [0.5, 0.505])

    @pytest.mark.parametrize("pad_end", [False, True])
    def test_keeps_trailing_partial_hop_when_window_overlaps(
        self, pad_end: bool
    ) -> None:
        audio = AudioBuffer(np.ones((301, 1)), 8_000)
        grid = compute_spectrogram(
            audio, n_window=200, window="boxcar", overlap=0, pad_end=pad_end
        )

        # The window centered at sample 400 contains sample 300 and 199 zeros.
        expected = [0, 0.025, 0.05] if pad_end else [0, 0.025]
        np.testing.assert_allclose(grid.times_seconds, expected)
        np.testing.assert_allclose(
            grid.values[0], [0.5, 1, 1 / 200] if pad_end else [0.5, 1]
        )

    def test_rejects_fft_shorter_than_window(self) -> None:
        with pytest.raises(ValueError, match="FFT length"):
            compute_spectrogram(
                AudioBuffer(np.ones((200, 1)), 8_000), n_window=200, n_fft=199
            )

    def test_short_clip_yields_one_zero_padded_frame(self) -> None:
        grid = compute_spectrogram(
            AudioBuffer(np.ones((1, 1)), 8_000), window="boxcar"
        )

        assert grid.values.shape == (101, 1)
        np.testing.assert_allclose(grid.times_seconds, [0.0125])
        # A single unit impulse with a 200-sample rectangular window yields
        # the same magnitude, 1/200, across every frequency bin.
        np.testing.assert_allclose(grid.values, 1 / 200)

    def test_short_odd_window_reports_center_sample(self) -> None:
        grid = compute_spectrogram(
            AudioBuffer(np.ones((1, 1)), 8_000), n_window=5, window="boxcar"
        )

        # The center of samples 0 through 4 is sample 2.
        np.testing.assert_allclose(grid.times_seconds, [2 / 8_000])

    def test_rejects_empty_audio(self) -> None:
        with pytest.raises(ValueError, match="nonempty"):
            compute_spectrogram(AudioBuffer(np.empty((0, 1)), 8_000))

    def test_rejects_zero_sample_hop(self) -> None:
        with pytest.raises(ValueError, match="Overlap"):
            compute_spectrogram(
                AudioBuffer(np.zeros((800, 1)), 8_000), overlap=1
            )


def _grid(values: list[list[float]]) -> Spectrogram:
    return Spectrogram(
        np.asarray(values),
        np.arange(len(values)) * 100.0,
        np.arange(len(values[0])) * 0.01,
    )


class TestPcen:
    def test_adapts_over_time_without_leaking_between_frequency_bins(
        self,
    ) -> None:
        grid = _grid([[1.0, 1.0, 1.0], [0.0, 0.0, 0.0]])
        result = pcen(grid)

        assert (
            result.values[0, 0] > result.values[0, 1] > result.values[0, 2] > 0
        )
        np.testing.assert_array_equal(result.values[1], 0)
        np.testing.assert_array_equal(
            result.frequencies_hz, grid.frequencies_hz
        )
        np.testing.assert_array_equal(result.times_seconds, grid.times_seconds)

    def test_config_exposes_smoothing_and_compression(self) -> None:
        grid = _grid([[2.0, 4.0]])
        config = SpectrogramTransformConfig(
            steps=(PCENConfig(smooth=1, gain=1, bias=2, power=1, eps=2),)
        )
        result = transform_spectrogram(grid, config)

        # With no smoothing memory and unit compression power, each output
        # is x / (eps + x).
        np.testing.assert_allclose(result.values, [[0.5, 2 / 3]])


class TestToDecibels:
    @pytest.mark.parametrize("relative", [False, True])
    def test_converts_amplitude_ratios(self, relative: bool) -> None:
        result = to_decibels(_grid([[0.5, 0.05]]), peak_relative=relative)
        expected_peak = 0 if relative else -6.020599913
        np.testing.assert_allclose(
            result.values, [[expected_peak, expected_peak - 20]], atol=1e-8
        )

    @pytest.mark.parametrize("relative", [False, True])
    def test_silence_stays_finite(self, relative: bool) -> None:
        result = to_decibels(_grid([[0.0]]), peak_relative=relative)
        np.testing.assert_array_equal(result.values, [[-200.0]])


class TestNormalizeSpectrogram:
    def test_saturates_outside_configured_db_range(self) -> None:
        grid = _grid([[-10.0, 0.0, 5.0, 10.0, 20.0]])
        result = normalize_spectrogram(grid, min_value=0, max_value=10)
        np.testing.assert_allclose(result.values, [[0.0, 0.0, 0.5, 1.0, 1.0]])


class TestSpectrogramTransformConfig:
    @pytest.mark.parametrize(
        "step",
        [
            {"kind": "unknown"},
            {"kind": "pcen", "extra": True},
            {"kind": "pcen", "smooth": 1.1},
            {"kind": "decibels", "floor_db": 1},
            {"kind": "normalize", "min_value": 1, "max_value": 0},
        ],
    )
    def test_rejects_invalid_steps(self, step: dict[str, object]) -> None:
        with pytest.raises(ValidationError) as error:
            SpectrogramTransformConfig.model_validate({"steps": [step]})

        assert error.value.errors()[0]["loc"][:2] == ("steps", 0)


class TestTransformSpectrogram:
    def test_uses_configured_order(self) -> None:
        grid = _grid([[0.5, 0.05]])
        config = SpectrogramTransformConfig.model_validate(
            {
                "steps": [
                    {"kind": "decibels", "peak_relative": True},
                    {"kind": "normalize", "min_value": -40, "max_value": 0},
                ],
            }
        )
        result = transform_spectrogram(grid, config)

        np.testing.assert_allclose(result.values, [[1.0, 0.5]])
        np.testing.assert_array_equal(
            result.frequencies_hz, grid.frequencies_hz
        )
        np.testing.assert_array_equal(result.times_seconds, grid.times_seconds)

    def test_reports_failed_transform(self) -> None:
        grid = _grid([[0.5, 0.05]])
        config = SpectrogramTransformConfig(
            steps=(DecibelConfig(), PCENConfig())
        )
        with pytest.raises(SpectrogramTransformError) as error:
            transform_spectrogram(grid, config)

        assert error.value.step_index == 1
        assert error.value.kind == "pcen"
        assert isinstance(error.value.__cause__, ValueError)
