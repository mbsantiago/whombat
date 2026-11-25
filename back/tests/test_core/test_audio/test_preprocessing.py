"""Tests for the decoded audio preprocessing pipeline."""

import numpy as np
import pytest
from pydantic import ValidationError

from whombat.core.audio.exceptions import PreprocessingStepError
from whombat.core.audio.preprocessing import (
    AudioBuffer,
    ButterworthConfig,
    PreprocessingConfig,
    ResampleConfig,
    build_preprocess_step,
    filter_audio,
    preprocess,
    resample_audio,
)
from whombat.exceptions import WhombatError


class TestBuildPreprocessStep:
    def test_reuses_step_with_different_input_rates(self) -> None:
        step = build_preprocess_step(ResampleConfig(target_samplerate=8_000))

        for rate in (16_000, 32_000):
            result = step(AudioBuffer(np.ones((rate, 1)), rate))
            assert result.samplerate == 8_000
            np.testing.assert_allclose(result.samples, np.ones((8_000, 1)))


class TestResampleAudio:
    def test_changes_frame_count_and_preserves_channel_signals(self) -> None:
        def stereo_tones(rate: int) -> np.ndarray:
            time = np.arange(rate) / rate
            return np.column_stack(
                [
                    np.sin(2 * np.pi * 100 * time),
                    np.cos(2 * np.pi * 200 * time),
                ]
            )

        samples = resample_audio(stereo_tones(8_000), 8_000, 4_000)

        np.testing.assert_allclose(samples, stereo_tones(4_000), atol=1e-12)


class TestFilterAudio:
    @pytest.mark.parametrize(
        "low_freq,high_freq,kept_channel",
        [(None, 200, 0), (200, 800, 1), (800, None, 2)],
        ids=["low-pass", "band-pass", "high-pass"],
    )
    def test_keeps_passband_and_attenuates_stopband(
        self,
        low_freq: float | None,
        high_freq: float | None,
        kept_channel: int,
    ) -> None:
        rate = 8_000
        time = np.arange(rate)[:, None] / rate
        samples = np.sin(2 * np.pi * time * np.array([100, 400, 1_600]))

        filtered = filter_audio(
            samples, rate, low_freq=low_freq, high_freq=high_freq
        )

        # Measure the steady-state output away from the filter's edge transients.
        interior = filtered[rate // 4 : -rate // 4]
        expected = samples[rate // 4 : -rate // 4]
        np.testing.assert_allclose(
            interior[:, kept_channel], expected[:, kept_channel], atol=0.02
        )
        stopband = np.delete(interior, kept_channel, axis=1)
        assert np.max(np.abs(stopband)) < 0.02


class TestPreprocessingConfig:
    @pytest.mark.parametrize(
        "step",
        [
            {"kind": "unknown"},
            {"kind": "resample", "target_samplerate": 0},
            {"kind": "resample", "target_samplerate": 8_000, "extra": 1},
            {"kind": "butterworth"},
            {"kind": "butterworth", "low_freq": 200, "high_freq": 100},
            {"kind": "butterworth", "high_freq": 100, "order": 0},
            {"kind": "butterworth", "high_freq": float("inf")},
        ],
        ids=[
            "unknown-kind",
            "invalid-rate",
            "extra-field",
            "missing-cutoffs",
            "reversed-cutoffs",
            "invalid-order",
            "infinite-cutoff",
        ],
    )
    def test_rejects_malformed_step(self, step: dict[str, object]) -> None:
        with pytest.raises(ValidationError) as error:
            PreprocessingConfig.model_validate({"steps": [step]})

        assert error.value.errors()[0]["loc"][:2] == ("steps", 0)


class TestPreprocess:
    @pytest.fixture
    def audio(self) -> AudioBuffer:
        rate = 16_000
        time = np.arange(rate) / rate
        samples = np.column_stack(
            [np.sin(2 * np.pi * 200 * time), np.sin(2 * np.pi * 2_000 * time)]
        )
        samples.setflags(write=False)
        return AudioBuffer(samples, rate)

    def test_empty_pipeline_returns_input(self, audio: AudioBuffer) -> None:
        assert preprocess(audio, PreprocessingConfig()) is audio

    def test_same_rate_step_returns_input(self, audio: AudioBuffer) -> None:
        config = PreprocessingConfig(
            steps=(ResampleConfig(target_samplerate=audio.samplerate),)
        )
        assert preprocess(audio, config) is audio

    def test_filter_uses_the_resampled_rate(self, audio: AudioBuffer) -> None:
        config = PreprocessingConfig.model_validate(
            {
                "steps": [
                    {"kind": "resample", "target_samplerate": 8_000},
                    {"kind": "butterworth", "high_freq": 1_500},
                ]
            }
        )
        result = preprocess(audio, config)

        assert result.samplerate == 8_000
        assert result.samples.shape == (8_000, 2)
        window = slice(2_000, 6_000)
        expected = audio.samples[::2, 0][window]
        np.testing.assert_allclose(
            result.samples[window, 0], expected, atol=0.01
        )
        assert np.max(np.abs(result.samples[window, 1])) < 0.05

    def test_order_controls_whether_a_cutoff_is_valid(
        self, audio: AudioBuffer
    ) -> None:
        resample = ResampleConfig(target_samplerate=8_000)
        filter_step = ButterworthConfig(high_freq=6_000)
        valid = PreprocessingConfig(steps=(filter_step, resample))
        invalid = PreprocessingConfig(steps=(resample, filter_step))

        assert preprocess(audio, valid).samplerate == 8_000
        with pytest.raises(PreprocessingStepError) as error:
            preprocess(audio, invalid)

        assert error.value.step_index == 1
        assert error.value.kind == "butterworth"
        assert isinstance(error.value.__cause__, ValueError)

    def test_reports_filter_failure_for_short_clip(self) -> None:
        audio = AudioBuffer(np.zeros((2, 1)), 8_000)
        config = PreprocessingConfig(steps=(ButterworthConfig(high_freq=200),))

        with pytest.raises(PreprocessingStepError) as error:
            preprocess(audio, config)

        assert isinstance(error.value, WhombatError)
        assert error.value.step_index == 0
        assert error.value.kind == "butterworth"
        assert isinstance(error.value.__cause__, ValueError)
