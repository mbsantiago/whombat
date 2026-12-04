"""Read samples and encode WAV chunks from seekable audio streams."""

import math
import struct
from io import BytesIO
from typing import BinaryIO

import numpy as np
import soundfile as sf

__all__ = [
    "HEADER_SIZE",
    "generate_wav_header",
    "load_audio",
    "load_audio_bytes",
]

HEADER_FORMAT = "<4si4s4sihhiihh4si"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
_PCM_SUBTYPES = {8: "PCM_U8", 16: "PCM_16", 24: "PCM_24", 32: "PCM_32"}


def _read_padded_frames(
    audio_file: sf.SoundFile, first_frame: int, count: int
) -> np.ndarray:
    """Read the intersection with the file and fill other frames with zeros."""
    samples = np.zeros((count, audio_file.channels), dtype=np.float64)
    overlap_start = max(0, first_frame)
    overlap_end = min(audio_file.frames, first_frame + count)
    if overlap_start < overlap_end:
        audio_file.seek(overlap_start)
        samples[overlap_start - first_frame : overlap_end - first_frame] = (
            audio_file.read(frames=overlap_end - overlap_start, always_2d=True)
        )
    return samples


def _frame_at_time(seconds: float, samplerate: int) -> int:
    """Convert a time to a sample boundary with a finite frame offset."""
    frame = seconds * samplerate
    if not math.isfinite(frame):
        raise ValueError("Requested time exceeds the supported sample range")
    return math.floor(frame)


def load_audio(
    reader: BinaryIO,
    *,
    start_time: float = 0,
    end_time: float | None = None,
    time_expansion: float = 1,
) -> tuple[np.ndarray, int]:
    """Read a time interval as ``(samples, effective_samplerate)``.

    Times use the recording's time-expanded sample rate. The result has shape
    ``(frames, channels)`` and zero-pads requested intervals outside the file.
    The caller owns and closes ``reader``.
    """
    if not math.isfinite(time_expansion) or time_expansion <= 0:
        raise ValueError("time_expansion must be positive and finite")
    if not math.isfinite(start_time):
        raise ValueError("start_time must be finite")
    if end_time is not None and (
        not math.isfinite(end_time) or end_time < start_time
    ):
        raise ValueError("end_time must be finite and at least start_time")

    reader.seek(0)
    with sf.SoundFile(reader) as audio_file:
        effective_rate = audio_file.samplerate * time_expansion
        if not math.isfinite(effective_rate) or effective_rate < 1:
            raise ValueError(
                "effective samplerate must be finite and positive"
            )
        samplerate = round(effective_rate)
        start_frame = _frame_at_time(start_time, samplerate)
        end_frame = (
            audio_file.frames
            if end_time is None
            else _frame_at_time(end_time, samplerate)
        )
        return (
            _read_padded_frames(
                audio_file, start_frame, max(0, end_frame - start_frame)
            ),
            samplerate,
        )


def generate_wav_header(
    samplerate: int,
    channels: int,
    data_size: int,
    bit_depth: int = 16,
) -> bytes:
    """Build a PCM WAV header for a known audio data length."""
    byte_rate = samplerate * channels * bit_depth // 8
    block_align = channels * bit_depth // 8
    return struct.pack(
        HEADER_FORMAT,
        b"RIFF",
        data_size + 36,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        samplerate,
        byte_rate,
        block_align,
        bit_depth,
        b"data",
        data_size,
    )


def load_audio_bytes(
    reader: BinaryIO,
    start: int,
    speed: float = 1,
    frames: int = 8192,
    time_expansion: float = 1,
    start_time: float | None = None,
    end_time: float | None = None,
    bit_depth: int = 16,
) -> tuple[bytes, int, int, int]:
    """Encode a bounded interval as PCM WAV bytes for range responses.

    Return the chunk, its byte-range bounds, and total WAV size. The caller
    owns and closes ``reader``.
    """
    if bit_depth not in _PCM_SUBTYPES:
        raise ValueError(f"Unsupported PCM bit depth: {bit_depth}")
    if not math.isfinite(time_expansion) or time_expansion <= 0:
        raise ValueError("time_expansion must be positive and finite")
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError("speed must be positive and finite")
    if start < 0 or frames < 0:
        raise ValueError("start and frames must be nonnegative")
    if start_time is not None and not math.isfinite(start_time):
        raise ValueError("start_time must be finite")
    if end_time is not None and (
        not math.isfinite(end_time)
        or (start_time is not None and end_time < start_time)
    ):
        raise ValueError("end_time must be finite and at least start_time")
    reader.seek(0)
    with sf.SoundFile(reader) as audio_file:
        effective_rate = audio_file.samplerate * time_expansion
        if not math.isfinite(effective_rate) or effective_rate < 1:
            raise ValueError(
                "effective samplerate must be finite and positive"
            )
        samplerate = round(effective_rate)
        channels = audio_file.channels
        first_frame = _frame_at_time(start_time or 0, samplerate)
        last_frame = (
            audio_file.frames
            if end_time is None
            else _frame_at_time(end_time, samplerate)
        )
        total_frames = last_frame - first_frame
        if total_frames < 0:
            raise ValueError("end_time must be at least start_time")
        bytes_per_frame = channels * bit_depth // 8
        filesize = total_frames * bytes_per_frame
        offset = first_frame
        if 0 < start < HEADER_SIZE:
            raise ValueError("start must point past the WAV header")
        if start > HEADER_SIZE:
            if (start - HEADER_SIZE) % bytes_per_frame:
                raise ValueError("start must align with a sample frame")
            offset += (start - HEADER_SIZE) // bytes_per_frame
        count = min(frames, max(0, last_frame - offset))
        samples = _read_padded_frames(audio_file, offset, count)
        buffer = BytesIO()
        with sf.SoundFile(
            buffer,
            mode="w",
            samplerate=samplerate,
            channels=channels,
            format="RAW",
            subtype=_PCM_SUBTYPES[bit_depth],
        ) as output:
            output.write(samples)
        encoded = buffer.getvalue()
        if start == 0:
            encoded = (
                generate_wav_header(
                    samplerate=int(samplerate * speed),
                    channels=channels,
                    data_size=filesize,
                    bit_depth=bit_depth,
                )
                + encoded
            )
        return encoded, start, start + len(encoded), filesize + HEADER_SIZE
