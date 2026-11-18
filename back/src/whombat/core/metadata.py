"""Extract recording identity and media information from encoded audio readers."""

from dataclasses import dataclass
from hashlib import sha256
from re import fullmatch
from typing import BinaryIO
from uuid import UUID, uuid5

import soundfile as sf
from soundevent.audio import MediaInfo

__all__ = [
    "RecordingMetadata",
    "hash_stream",
    "read_media_info",
    "recording_uuid_from_hash",
    "scan_recording_metadata",
]

_PROJECT_NAMESPACE = UUID("e4fb3188-3350-5ec0-89e6-8816f025fc5a")
_HASH_PATTERN = r"sha256:[0-9a-f]{64}"
_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True, slots=True)
class RecordingMetadata:
    """Identity and encoded-media properties of a recording."""

    hash: str
    uuid: UUID
    media_info: MediaInfo


def hash_stream(reader: BinaryIO, *, chunk_size: int = _CHUNK_SIZE) -> str:
    """Hash the complete encoded stream in bounded chunks.

    The reader is seekable. Its position is restored after hashing.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    position = reader.tell()
    digest = sha256()
    try:
        reader.seek(0)
        while chunk := reader.read(chunk_size):
            digest.update(chunk)
    finally:
        reader.seek(position)
    return f"sha256:{digest.hexdigest()}"


def recording_uuid_from_hash(canonical_hash: str) -> UUID:
    """Derive a stable recording UUID from a canonical SHA-256 hash."""
    if fullmatch(_HASH_PATTERN, canonical_hash) is None:
        raise ValueError("Expected a canonical sha256:<lowercase hex> hash")
    return uuid5(_PROJECT_NAMESPACE, canonical_hash)


def read_media_info(reader: BinaryIO) -> MediaInfo:
    """Read encoded-audio properties and restore the reader's position."""
    position = reader.tell()
    try:
        reader.seek(0)
        info = sf.info(reader)
    finally:
        reader.seek(position)
    return MediaInfo(
        samplerate_hz=info.samplerate,
        duration_s=info.duration,
        samples=info.frames,
        channels=info.channels,
        format=info.format,
        subtype=info.subtype,
    )


def scan_recording_metadata(reader: BinaryIO) -> RecordingMetadata:
    """Read identity and media information from one caller-owned reader."""
    media_info = read_media_info(reader)
    canonical_hash = hash_stream(reader)
    return RecordingMetadata(
        hash=canonical_hash,
        uuid=recording_uuid_from_hash(canonical_hash),
        media_info=media_info,
    )
