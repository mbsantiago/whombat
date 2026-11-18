"""Schemas for handling datasets."""

from enum import Enum
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from whombat.core.storages import LocalDatasetStorageConfig
from whombat.schemas.base import BaseSchema
from whombat.schemas.recordings import Recording

__all__ = [
    "Dataset",
    "DatasetRecording",
    "DatasetCreate",
    "DatasetStorage",
    "DatasetStorageConfig",
    "DatasetStorageConfigCreate",
    "DatasetStorageCreate",
    "DatasetUpdate",
    "DatasetRecordingCreate",
    "FileState",
]


class DatasetStorageCreate(BaseModel):
    """Schema for dataset storage objects created by the user."""

    storage_type: Literal["local"] = "local"
    """The local storage backend type."""

    config: "DatasetStorageConfigCreate"
    """The storage backend configuration."""

    def to_config(self) -> LocalDatasetStorageConfig:
        """Return the validated, versioned config for the storage backend."""
        config = LocalDatasetStorageConfig(base_dir=self.config.base_dir)
        if self.storage_type != config.storage_type:
            raise ValueError("Storage type does not match its configuration")
        return config


class DatasetStorage(BaseModel):
    """Schema for dataset storage objects returned to the user."""

    model_config = ConfigDict(from_attributes=True)

    storage_type: str
    """The storage backend type."""

    config: "DatasetStorageConfig"
    """The storage backend configuration."""


class LocalDatasetStorageConfigCreate(BaseModel):
    """User input for a local storage root, including unavailable roots."""

    model_config = ConfigDict(extra="forbid")

    base_dir: Path
    """Absolute storage root, with home aliases expanded."""

    @field_validator("base_dir", mode="before")
    @classmethod
    def validate_base_dir(cls, value: object) -> Path:
        """Use the core storage schema to validate and normalize the root."""
        return LocalDatasetStorageConfig.model_validate(
            {"base_dir": value}
        ).base_dir


DatasetStorageConfigCreate = LocalDatasetStorageConfigCreate
DatasetStorageConfig = LocalDatasetStorageConfig


class DatasetCreate(BaseModel):
    """Schema for Dataset objects created by the user."""

    name: str = Field(..., min_length=1)
    """The name of the dataset."""

    description: str | None = Field(None)
    """The description of the dataset."""

    storage: DatasetStorageCreate
    """The storage configuration for the dataset."""


class Dataset(BaseSchema):
    """Schema for Dataset objects returned to the user."""

    uuid: UUID
    """The uuid of the dataset."""

    id: int = Field(..., exclude=True)
    """The database id of the dataset."""

    audio_dir: Path
    """The path to the directory containing the audio files."""

    name: str
    """The name of the dataset."""

    description: str | None
    """The description of the dataset."""

    storage: DatasetStorage | None = None
    """The storage configuration of the dataset."""

    recording_count: int = 0
    """The number of recordings in the dataset."""


class DatasetUpdate(BaseModel):
    """Schema for Dataset objects updated by the user."""

    name: str | None = Field(default=None, min_length=1)
    """The name of the dataset."""

    description: str | None = None
    """The description of the dataset."""


class FileState(Enum):
    """The state of a file in a dataset.

    Datasets can contain files that are not registered in the database. This
    can happen if the file was added to the dataset directory after the
    dataset was registered. Additionally, files can be registered in the
    database but missing from the dataset directory. This can happen if the
    file was removed from the dataset directory after the dataset was
    registered.

    The state of a file can be one of the following:

    - ``missing``: The file is not registered in the database and is missing.

    - ``registered``: The file is registered in the database and is present.

    - ``unregistered``: The file is not registered in the database but is
        present in the dataset directory.
    """

    MISSING = "missing"
    """If the recording is registered but the file is missing."""

    REGISTERED = "registered"
    """If the recording is registered and the file is present."""

    UNREGISTERED = "unregistered"
    """If the recording is not registered but the file is present."""


class DatasetFile(BaseModel):
    """Schema for DatasetFile objects returned to the user."""

    path: Path
    """The path to the file."""

    state: FileState
    """The state of the file."""


class DatasetRecordingCreate(BaseModel):
    """Schema for DatasetRecording objects created by the user."""

    path: Path
    """The path to the recording in the dataset directory."""


class DatasetRecording(BaseSchema):
    """Schema for DatasetRecording objects returned to the user."""

    recording: Recording
    """The uuid of the recording."""

    state: FileState = Field(default=FileState.REGISTERED)
    """The state of the file."""

    path: Path
    """The path to the recording in the dataset directory."""
