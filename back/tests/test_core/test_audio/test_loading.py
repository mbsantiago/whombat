"""Tests for audio reads from caller-owned binary readers."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from whombat.core.audio import (
    HEADER_SIZE,
    generate_wav_header,
    load_audio,
    load_audio_bytes,
)


class TestGenerateWavHeader:
    def test_header_describes_pcm_payload(self) -> None:
        payload = bytes(40)
        header = generate_wav_header(
            samplerate=8_000, channels=2, data_size=len(payload)
        )

        assert len(header) == HEADER_SIZE
        with sf.SoundFile(BytesIO(header + payload)) as audio:
            assert audio.samplerate == 8_000
            assert audio.channels == 2
            assert audio.frames == 10
            assert audio.subtype == "PCM_16"


class TestLoadAudio:
    @pytest.fixture
    def mono_wav(self, random_wav_factory) -> Path:
        return random_wav_factory(duration=1, samplerate=8_000, channels=1)

    @pytest.fixture
    def stereo_wav(self, random_wav_factory) -> Path:
        return random_wav_factory(duration=1, samplerate=8_000, channels=2)

    def test_reads_requested_interval(self, mono_wav: Path) -> None:
        expected, _ = sf.read(mono_wav, always_2d=True)
        reader = BytesIO(mono_wav.read_bytes())
        samples, samplerate = load_audio(reader, start_time=0.1, end_time=0.2)
        assert samplerate == 8_000
        np.testing.assert_array_equal(samples, expected[800:1_600])
        assert not reader.closed

    def test_time_expansion_adjusts_requested_interval(
        self, mono_wav: Path
    ) -> None:
        expected, _ = sf.read(mono_wav, always_2d=True)
        samples, samplerate = load_audio(
            BytesIO(mono_wav.read_bytes()),
            start_time=0.1,
            end_time=0.2,
            time_expansion=2,
        )
        assert samplerate == 16_000
        np.testing.assert_array_equal(samples, expected[1_600:3_200])

    def test_pads_before_file(self, stereo_wav: Path) -> None:
        expected, _ = sf.read(stereo_wav, always_2d=True)
        left, rate = load_audio(
            BytesIO(stereo_wav.read_bytes()),
            start_time=-0.125,
            end_time=0.125,
        )
        assert rate == 8_000
        assert left.shape == (2_000, 2)
        np.testing.assert_array_equal(left[:1_000], 0)
        np.testing.assert_array_equal(left[1_000:], expected[:1_000])

    def test_pads_after_file(self, stereo_wav: Path) -> None:
        expected, _ = sf.read(stereo_wav, always_2d=True)
        right, _ = load_audio(
            BytesIO(stereo_wav.read_bytes()),
            start_time=0.875,
            end_time=1.125,
        )
        assert right.shape == (2_000, 2)
        np.testing.assert_array_equal(right[:1_000], expected[-1_000:])
        np.testing.assert_array_equal(right[1_000:], 0)

    @pytest.mark.parametrize("start,end", [(1.125, 1.25), (-0.25, -0.125)])
    def test_pads_fully_outside_file(
        self, stereo_wav: Path, start: float, end: float
    ) -> None:
        outside, rate = load_audio(
            BytesIO(stereo_wav.read_bytes()), start_time=start, end_time=end
        )
        assert rate == 8_000
        assert outside.shape == (1_000, 2)
        np.testing.assert_array_equal(outside, 0)

    def test_equal_bounds_return_empty_audio(self, stereo_wav: Path) -> None:
        empty, rate = load_audio(
            BytesIO(stereo_wav.read_bytes()), start_time=0.25, end_time=0.25
        )
        assert rate == 8_000
        assert empty.shape == (0, 2)

    def test_fractional_times_use_half_open_sample_intervals(
        self, random_wav_factory
    ) -> None:
        reader = BytesIO(
            random_wav_factory(duration=1, samplerate=8_000).read_bytes()
        )
        samples, samplerate = load_audio(
            reader, start_time=0.0125, end_time=0.0375
        )
        assert samplerate == 8_000
        assert samples.shape == (200, 1)
        same, _ = load_audio(reader, start_time=0.0375, end_time=0.05)
        original, _ = load_audio(reader, start_time=0.0125, end_time=0.05)
        np.testing.assert_array_equal(
            np.concatenate([samples, same]), original
        )

    def test_rejects_invalid_intervals(self, random_wav_factory) -> None:
        reader = BytesIO(random_wav_factory().read_bytes())
        with pytest.raises(ValueError, match="end_time"):
            load_audio(reader, start_time=1, end_time=0)
        with pytest.raises(ValueError, match="time_expansion"):
            load_audio(reader, time_expansion=0)
        with pytest.raises(ValueError, match="sample range"):
            load_audio(reader, start_time=1e308, end_time=1e308)


class TestLoadAudioBytes:
    @pytest.fixture
    def wav(self, random_wav_factory) -> Path:
        return random_wav_factory(
            duration=1, samplerate=8_000, channels=1, bit_depth=16
        )

    def test_streams_wav_chunks_from_reader(self, wav: Path) -> None:
        reader = BytesIO(wav.read_bytes())

        first, start, end, total = load_audio_bytes(
            reader, start=0, frames=256
        )
        following, next_start, _, _ = load_audio_bytes(
            reader, start=end, frames=256
        )

        assert start == 0
        assert len(first) == HEADER_SIZE + 256 * 2
        assert total == HEADER_SIZE + 8_000 * 2
        assert next_start == end
        assert len(following) == 256 * 2
        assert not reader.closed
        with sf.SoundFile(BytesIO(first + following)) as audio:
            assert audio.samplerate == 8_000
            assert audio.channels == 1

    @staticmethod
    def _stream(reader: BytesIO, **kwargs) -> bytes:
        start = 0
        output = BytesIO()
        while True:
            chunk, _, end, total = load_audio_bytes(
                reader, start=start, **kwargs
            )
            output.write(chunk)
            start = end
            if not chunk or start >= total:
                break
        return output.getvalue()

    def test_header_and_raw_pcm_offsets_match_wav_file(
        self, wav: Path
    ) -> None:
        path = wav
        reader = BytesIO(path.read_bytes())
        header_chunk, start, end, total = load_audio_bytes(
            reader, start=0, frames=512
        )
        raw_chunk, raw_start, raw_end, raw_total = load_audio_bytes(
            reader, start=HEADER_SIZE, frames=1024
        )

        assert start == 0
        assert len(header_chunk) == end == HEADER_SIZE + 512 * 2
        assert raw_start == HEADER_SIZE
        assert len(raw_chunk) == raw_end - raw_start == 1024 * 2
        assert total == raw_total == path.stat().st_size
        assert header_chunk == path.read_bytes()[:end]
        assert raw_chunk == path.read_bytes()[raw_start:raw_end]

    def test_chunked_full_audio_is_decodable_and_preserves_samples(
        self, wav: Path
    ) -> None:
        streamed = self._stream(BytesIO(wav.read_bytes()), frames=137)
        with (
            sf.SoundFile(wav) as source,
            sf.SoundFile(BytesIO(streamed)) as result,
        ):
            assert result.samplerate == source.samplerate
            assert result.channels == source.channels
            assert result.frames == source.frames
            assert result.subtype == source.subtype
            np.testing.assert_array_equal(result.read(), source.read())

    @pytest.mark.parametrize("bit_depth", [8, 16, 24, 32])
    def test_pcm_bit_depths_decode_to_original_samples(
        self, bit_depth: int, random_wav_factory
    ) -> None:
        path: Path = random_wav_factory(duration=1, samplerate=8_000)
        stream = self._stream(BytesIO(path.read_bytes()), bit_depth=bit_depth)

        with sf.SoundFile(BytesIO(stream)) as audio:
            assert audio.frames == 8_000
            assert audio.channels == 1
            assert audio.subtype == (
                "PCM_U8" if bit_depth == 8 else f"PCM_{bit_depth}"
            )
            result = audio.read()
        with sf.SoundFile(path) as original:
            np.testing.assert_allclose(
                result, original.read(), atol=2 ** (1 - bit_depth)
            )

    @pytest.mark.parametrize("fmt", ["WAV", "FLAC", "MP3"])
    @pytest.mark.parametrize("speed", [1, 2])
    def test_streams_complete_audio_with_header_rate(
        self, fmt: str, speed: int, random_wav_factory
    ) -> None:
        path: Path = random_wav_factory(
            duration=1, samplerate=8_000, channels=1, fmt=fmt
        )
        reader = BytesIO(path.read_bytes())
        stream = self._stream(reader, speed=speed)

        with sf.SoundFile(BytesIO(stream)) as audio:
            assert audio.samplerate == 8_000 * speed
            assert audio.channels == 1
            assert audio.frames == 8_000
        assert not reader.closed

    @pytest.mark.parametrize("fmt", ["WAV", "FLAC", "MP3"])
    def test_streams_exact_clip_interval(
        self, fmt: str, random_wav_factory
    ) -> None:
        path: Path = random_wav_factory(
            duration=3, samplerate=8_000, channels=1, fmt=fmt
        )
        reader = BytesIO(path.read_bytes())
        stream = self._stream(reader, speed=2, start_time=1, end_time=2)

        with sf.SoundFile(BytesIO(stream)) as audio:
            assert audio.samplerate == 16_000
            assert audio.channels == 1
            assert audio.frames == 8_000
            actual = audio.read()
        if fmt != "MP3":
            with sf.SoundFile(path) as original:
                original.seek(8_000)
                np.testing.assert_array_equal(actual, original.read(8_000))

    def test_real_wav_stream_preserves_encoded_bytes(
        self, data_dir: Path
    ) -> None:
        path = data_dir / "bats.wav"
        reader = BytesIO(path.read_bytes())

        assert self._stream(reader, frames=512 * 1024) == path.read_bytes()

    def test_rejects_invalid_byte_offsets_and_intervals(
        self, random_wav_factory
    ) -> None:
        reader = BytesIO(random_wav_factory().read_bytes())

        with pytest.raises(ValueError, match="WAV header"):
            load_audio_bytes(reader, start=1)
        with pytest.raises(ValueError, match="sample frame"):
            load_audio_bytes(reader, start=HEADER_SIZE + 1)
        with pytest.raises(ValueError, match="end_time"):
            load_audio_bytes(reader, start=0, start_time=1, end_time=0)
        with pytest.raises(ValueError, match="time_expansion"):
            load_audio_bytes(reader, start=0, time_expansion=0)
        with pytest.raises(ValueError, match="sample range"):
            load_audio_bytes(reader, start=0, start_time=1e308, end_time=1e308)
        assert not reader.closed

    def test_pads_clip_before_and_beyond_file(
        self, random_wav_factory
    ) -> None:
        path: Path = random_wav_factory(duration=1, samplerate=8_000)
        reader = BytesIO(path.read_bytes())

        stream = self._stream(reader, start_time=-0.125, end_time=0.125)
        beyond = self._stream(reader, start_time=1.125, end_time=1.25)

        with sf.SoundFile(BytesIO(stream)) as audio:
            assert audio.frames == 2_000
            result = audio.read()
        np.testing.assert_array_equal(result[:1_000], 0)
        with sf.SoundFile(path) as original:
            np.testing.assert_array_equal(result[1_000:], original.read(1_000))
        with sf.SoundFile(BytesIO(beyond)) as audio:
            assert audio.frames == 1_000
            np.testing.assert_array_equal(audio.read(), 0)
        assert not reader.closed

    def test_time_expansion_adjusts_clip_frames_and_header_rate(
        self, random_wav_factory
    ) -> None:
        path: Path = random_wav_factory(duration=1, samplerate=8_000)
        reader = BytesIO(path.read_bytes())
        stream = self._stream(
            reader, time_expansion=2, start_time=0.1, end_time=0.2
        )

        with sf.SoundFile(BytesIO(stream)) as audio:
            assert audio.samplerate == 16_000
            assert audio.frames == 1_600
            result = audio.read()
        with sf.SoundFile(path) as original:
            original.seek(1_600)
            np.testing.assert_array_equal(result, original.read(1_600))

    def test_pads_interval_past_end_of_file(self, random_wav_factory) -> None:
        path: Path = random_wav_factory(duration=1, samplerate=8_000)
        stream = self._stream(
            BytesIO(path.read_bytes()), start_time=0.875, end_time=1.125
        )

        with sf.SoundFile(BytesIO(stream)) as audio:
            assert audio.frames == 2_000
            result = audio.read()
        with sf.SoundFile(path) as original:
            original.seek(7_000)
            np.testing.assert_array_equal(result[:1_000], original.read(1_000))
        np.testing.assert_array_equal(result[1_000:], 0)
