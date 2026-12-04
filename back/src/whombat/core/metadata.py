"""Extract recording identity and media information from encoded audio readers."""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import md5, sha256
from re import fullmatch
from typing import BinaryIO
from uuid import UUID, uuid5

import soundfile as sf
from soundevent.audio import MediaInfo

from whombat.core.audio.exceptions import InvalidAudioFileError
from whombat.core.storages.exceptions import StorageError
from whombat.core.storages.types import DatasetStorage

__all__ = [
    "MetadataScanResult",
    "RecordingMetadata",
    "hash_stream",
    "read_media_info",
    "recording_uuid_from_hash",
    "scan_recording_metadata",
    "scan_recordings_metadata",
    "verify_hash",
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


@dataclass(frozen=True, slots=True)
class MetadataScanResult:
    """Metadata or the failure observed while scanning one locator."""

    locator: str
    metadata: RecordingMetadata | None = None
    error: (
        StorageError
        | InvalidAudioFileError
        | sf.LibsndfileError
        | OSError
        | ValueError
        | None
    ) = None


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


def verify_hash(reader: BinaryIO, expected_hash: str) -> str:
    """Verify encoded audio bytes and return their canonical SHA-256.

    Parameters
    ----------
    reader : BinaryIO
        Seekable stream. Its position is restored after verification.
    expected_hash : str
        SHA-256 or legacy MD5 digest, with an optional algorithm prefix.

    Returns
    -------
    str
        Verified SHA-256 in canonical prefixed form.

    Raises
    ------
    ValueError
        The expected digest is malformed or does not match the stream.
    """
    expected = expected_hash.lower()
    if fullmatch(r"(?:sha256:)?[0-9a-f]{64}", expected):
        canonical = hash_stream(reader)
        if canonical.removeprefix("sha256:") != expected.removeprefix(
            "sha256:"
        ):
            raise ValueError("Recording hash does not match the expected hash")

        return canonical

    if fullmatch(r"(?:md5:)?[0-9a-f]{32}", expected):
        legacy = md5(usedforsecurity=False)
        current = sha256()
        position = reader.tell()
        try:
            reader.seek(0)
            while chunk := reader.read(_CHUNK_SIZE):
                legacy.update(chunk)
                current.update(chunk)
        finally:
            reader.seek(position)
        if legacy.hexdigest() != expected.removeprefix("md5:"):
            raise ValueError("Recording hash does not match the expected hash")
        return f"sha256:{current.hexdigest()}"

    raise ValueError("Expected a SHA-256 or legacy MD5 hash")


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
    except sf.LibsndfileError as exc:
        raise InvalidAudioFileError(
            f"Failed to read audio file: {exc}"
        ) from exc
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


def scan_recordings_metadata(
    storage: DatasetStorage,
    locators: Iterable[str],
    *,
    max_workers: int = 8,
) -> list[MetadataScanResult]:
    """Scan locators concurrently and return outcomes in supplied order.

    Each worker opens and closes its own reader. ``max_workers`` limits
    concurrent storage access and metadata extraction.
    """
    if max_workers < 1:
        raise ValueError("max_workers must be positive")

    def scan_one(locator: str) -> MetadataScanResult:
        try:
            with storage.open_recording(locator) as reader:
                info = scan_recording_metadata(reader)
        except (
            StorageError,
            InvalidAudioFileError,
            sf.LibsndfileError,
            OSError,
            ValueError,
        ) as exc:
            return MetadataScanResult(locator=locator, error=exc)
        return MetadataScanResult(locator=locator, metadata=info)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(scan_one, locators))
