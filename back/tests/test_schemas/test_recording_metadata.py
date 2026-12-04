"""Validate metadata-only recording creation inputs."""

from uuid import UUID

import pytest
from pydantic import ValidationError

from whombat import schemas
from whombat.core.metadata import recording_uuid_from_hash

HASH = (
    "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
)


def creation_data() -> dict[str, object]:
    """Create valid metadata without a file path or storage locator."""
    return {
        "hash": HASH,
        "uuid": recording_uuid_from_hash(HASH),
        "duration": 0.5,
        "samplerate": 8000,
        "channels": 1,
    }


def test_metadata_only_recording_creation_input() -> None:
    data = schemas.RecordingCreate.model_validate(creation_data())

    assert data.hash == HASH
    assert data.uuid == UUID("97672329-1f06-5d81-a8d1-715d40b3aa78")
    assert data.duration == 0.5
    assert data.time_expansion == 1.0
    assert "path" not in data.model_dump()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("hash", "md5:" + "a" * 32),
        ("hash", "sha256:" + "A" * 64),
        ("uuid", UUID("00000000-0000-0000-0000-000000000001")),
        ("path", "recording.wav"),
    ],
)
def test_rejects_invalid_fields(field: str, value: object) -> None:
    values = creation_data()
    values[field] = value

    with pytest.raises(ValidationError):
        schemas.RecordingCreate.model_validate(values)
