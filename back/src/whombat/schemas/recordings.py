"""Schemas for handling Recordings."""

import datetime
from pathlib import Path
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FilePath,
    field_validator,
    model_validator,
)

from whombat.core import files
from whombat.core.metadata import recording_uuid_from_hash
from whombat.schemas.base import BaseSchema
from whombat.schemas.features import Feature
from whombat.schemas.notes import Note
from whombat.schemas.tags import Tag
from whombat.schemas.users import SimpleUser

__all__ = [
    "Recording",
    "RecordingCreate",
    "RecordingUpdate",
    "RecordingTag",
    "RecordingNote",
]


# TODO: Remove after RecordingAPI.create/create_many accept metadata inputs.
class _PathRecordingCreate(BaseModel):
    """Temporary file input for path-based recording creation."""

    date: datetime.date | None = None
    """The date of the recording."""

    time: datetime.time | None = None
    """The time of the recording."""

    latitude: float | None = Field(default=None, ge=-90, le=90)
    """The latitude of the recording."""

    longitude: float | None = Field(default=None, ge=-180, le=180)
    """The longitude of the recording."""

    time_expansion: float = Field(default=1.0, gt=0)
    """The time expansion factor of the recording."""

    rights: str | None = None
    """A text describing the usage rights of the recording."""

    # NOTE: We use a FilePath object as this will make sure that the path is a
    # valid path and that the file exists.
    path: FilePath
    """The path to the audio file."""

    @field_validator("path")
    def is_an_audio_file(cls, v):
        """Validate that the given path is an audio file."""
        if not files.is_audio_file(v):
            raise ValueError("Not an audio file.")
        return v


class RecordingCreate(BaseModel):
    """Precomputed metadata for a recording shared across datasets.

    The hash and UUID identify the encoded audio bytes.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    hash: str = Field(
        description="SHA-256 hash of the encoded audio bytes, prefixed with 'sha256:'."
    )
    uuid: UUID = Field(description="UUID derived from the content hash.")
    duration: float = Field(
        ge=0,
        allow_inf_nan=False,
        description="Duration of the original recording in seconds.",
    )
    samplerate: int = Field(
        gt=0, description="Sample rate of the original recording in hertz."
    )
    channels: int = Field(gt=0, description="Number of audio channels.")
    date: datetime.date | None = Field(
        default=None, description="Date the recording was made."
    )
    time: datetime.time | None = Field(
        default=None, description="Time the recording was made."
    )
    latitude: float | None = Field(
        default=None,
        ge=-90,
        le=90,
        description="Latitude of the recording site in degrees.",
    )
    longitude: float | None = Field(
        default=None,
        ge=-180,
        le=180,
        description="Longitude of the recording site in degrees.",
    )
    time_expansion: float = Field(
        default=1.0,
        gt=0,
        allow_inf_nan=False,
        description="Ratio of stored audio time to original recording time.",
    )
    rights: str | None = Field(
        default=None, description="Usage rights for the recording."
    )

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        """Check that the supplied UUID identifies the canonical hash."""
        if self.uuid != recording_uuid_from_hash(self.hash):
            raise ValueError("Recording UUID does not match its SHA-256 hash")
        return self


class Recording(BaseSchema):
    """Schema for Recording objects returned to the user."""

    uuid: UUID
    """The UUID of the recording."""

    id: int = Field(..., exclude=True)
    """The database id of the recording."""

    # TODO: Remove after path-based readers use dataset bindings in this branch.
    path: Path
    """Temporary relative path used by current path-based callers."""

    date: datetime.date | None
    """The date of the recording."""

    time: datetime.time | None
    """The time of the recording."""

    latitude: float | None
    """The latitude of the recording."""

    longitude: float | None
    """The longitude of the recording."""

    time_expansion: float
    """The time expansion factor of the recording."""

    hash: str
    """The content hash of the encoded audio file."""

    duration: float
    """The duration of the audio file in seconds.

    This is the duration of the original audio file, not the time
    expanded version. This can vary depending on the time expansion
    factor. If the stored file has a duration of 10 seconds and a time
    expansion factor is 2, this means that the original recording was 5
    seconds long. So the duration of the original recording is 5
    seconds, not 10.
    """

    channels: int
    """The number of channels in the audio file."""

    samplerate: int
    """The sample rate of the audio file in Hz.

    This is the sample rate of the original audio file, not the time
    expanded version. This can vary depending on the time expansion
    factor. If the stored file has a sample rate of 44100 Hz and a time
    expansion factor is 2, this means that the original recording had a
    sample rate of 88200 Hz. So the sample rate of the original
    recording is 88200 Hz, not 44100 Hz.
    """

    rights: str | None
    """A text describing the usage rights of the recording."""

    tags: list[Tag] = Field(default_factory=list)
    """The tags associated with the recording."""

    features: list[Feature] = Field(default_factory=list)
    """The features associated with the recording."""

    notes: list[Note] = Field(default_factory=list)
    """The notes associated with the recording."""

    owners: list[SimpleUser] = Field(default_factory=list)
    """The users that own the recording."""


class RecordingUpdate(BaseModel):
    """Schema for Recording objects updated by the user."""

    date: datetime.date | None = None
    """The date of the recording."""

    time: datetime.time | None = None
    """The time of the recording."""

    latitude: float | None = Field(default=None, ge=-90, le=90)
    """The latitude of the recording."""

    longitude: float | None = Field(default=None, ge=-180, le=180)
    """The longitude of the recording."""

    path: FilePath | None = None
    """New path to the audio file."""

    time_expansion: float | None = Field(default=None, gt=0)
    """New time expansion factor of the recording."""

    rights: str | None = None
    """A text describing the usage rights of the recording."""


class RecordingTag(BaseSchema):
    """Schema for RecordingTag objects."""

    recording_uuid: UUID
    """The UUID of the recording."""

    tag: Tag
    """The tag associated with the recording."""


class RecordingNote(BaseSchema):
    """Schema for RecordingNote objects."""

    recording_uuid: UUID

    note: Note
