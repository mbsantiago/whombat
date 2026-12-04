"""Tests for recording metadata extracted from binary readers."""

from hashlib import sha256
from io import BytesIO
from uuid import UUID

import numpy as np
import pytest
import soundfile as sf

from whombat.core import metadata
from whombat.core.audio.exceptions import InvalidAudioFileError


@pytest.mark.parametrize(
    ("contents", "canonical_hash", "recording_uuid"),
    [
        (
            b"",
            "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            UUID("e7ba1f21-f6c8-568e-92ac-b85689bc1309"),
        ),
        (
            b"abc",
            "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            UUID("97672329-1f06-5d81-a8d1-715d40b3aa78"),
        ),
    ],
)
def test_hash_and_uuid_golden_vectors(
    contents: bytes, canonical_hash: str, recording_uuid: UUID
) -> None:
    reader = BytesIO(contents)

    assert metadata.hash_stream(reader) == canonical_hash
    assert metadata.recording_uuid_from_hash(canonical_hash) == recording_uuid
    assert reader.tell() == 0
    assert not reader.closed


class TrackingReader(BytesIO):
    """Record the largest read requested while hashing."""

    def __init__(self, contents: bytes) -> None:
        super().__init__(contents)
        self.read_sizes: list[int | None] = []

    def read(self, size: int | None = -1) -> bytes:
        self.read_sizes.append(size)
        return super().read(size)


def test_hash_stream_reads_in_chunks_and_restores_position() -> None:
    contents = b"abc" * (1024 * 1024)
    reader = TrackingReader(contents)
    reader.seek(7)

    assert (
        metadata.hash_stream(reader)
        == f"sha256:{sha256(contents).hexdigest()}"
    )
    assert len(reader.read_sizes) > 1
    assert set(reader.read_sizes) == {1024 * 1024}
    assert reader.tell() == 7
    assert not reader.closed


def test_hash_stream_rejects_invalid_chunk_size() -> None:
    with pytest.raises(ValueError, match="chunk_size"):
        metadata.hash_stream(BytesIO(b"abc"), chunk_size=0)


@pytest.mark.parametrize(
    "canonical_hash", ["abc", "md5:" + "a" * 32, "sha256:" + "A" * 64]
)
def test_recording_uuid_requires_canonical_hash(canonical_hash: str) -> None:
    with pytest.raises(ValueError, match="canonical"):
        metadata.recording_uuid_from_hash(canonical_hash)


def test_scan_recording_metadata_reads_encoded_bytes_and_media_info() -> None:
    reader = BytesIO()
    samples = np.asarray([0.0, 0.25, -0.25, 0.0], dtype=np.float32)
    sf.write(reader, samples, 8000, format="WAV")
    contents = reader.getvalue()
    reader.seek(13)

    result = metadata.scan_recording_metadata(reader)

    assert result.hash == f"sha256:{sha256(contents).hexdigest()}"
    assert result.uuid == metadata.recording_uuid_from_hash(result.hash)
    assert result.media_info.samples == 4
    assert result.media_info.samplerate_hz == 8000
    assert result.media_info.channels == 1
    assert result.media_info.duration_s == pytest.approx(4 / 8000)
    assert reader.tell() == 13
    assert not reader.closed


def test_read_media_info_preserves_position_on_invalid_audio() -> None:
    reader = BytesIO(b"not audio")
    reader.seek(2)

    with pytest.raises(InvalidAudioFileError):
        metadata.read_media_info(reader)

    assert reader.tell() == 2
    assert not reader.closed
