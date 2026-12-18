"""Schemas for handling datasets."""

from collections.abc import Mapping
from enum import Enum
from typing import overload
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from whombat.core.storages import (
    StorageConfigurationError,
    validate_storage_input,
)
from whombat.schemas.base import BaseSchema
from whombat.schemas.recordings import Recording
from whombat.schemas.registration import RegistrationReport

__all__ = [
    "Dataset",
    "DatasetRecording",
    "DatasetCreate",
    "DatasetDirectory",
    "DatasetDirectoryBrowse",
    "DatasetRegistrationFailure",
    "DatasetRegistrationSummary",
    "DatasetStorage",
    "DatasetStorageConfig",
    "DatasetStorageCreate",
    "DatasetStorageCheckResult",
    "DatasetUpdate",
    "DatasetRecordingCreate",
    "FileState",
]


class DatasetStorageCreate(BaseModel):
    """Schema for dataset storage objects created by the user."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    config: dict[str, object]
    """Versioned backend configuration, including its storage type."""

    secrets: dict[str, object] | None = None
    """Optional backend credentials, validated but never returned."""

    @overload
    def __init__(
        self,
        *,
        config: Mapping[str, object],
        secrets: BaseModel | Mapping[str, object] | None = None,
    ) -> None: ...

    @overload
    def __init__(
        self,
        *,
        config: BaseModel,
        secrets: BaseModel | Mapping[str, object] | None = None,
    ) -> None: ...

    def __init__(
        self,
        *,
        config: BaseModel | Mapping[str, object] | None = None,
        secrets: BaseModel | Mapping[str, object] | None = None,
        **extra: object,
    ) -> None:
        """Accept backend models or mappings as construction inputs."""
        super().__init__(config=config, secrets=secrets, **extra)

    @field_validator("config", mode="before")
    @classmethod
    def normalize_config_model(cls, value: object) -> object:
        """Convert a backend config model to the mapping this schema stores."""
        if isinstance(value, BaseModel):
            return value.model_dump(mode="json")
        return value

    @field_validator("secrets", mode="before")
    @classmethod
    def normalize_secrets_model(cls, value: object) -> object:
        """Convert a backend secrets model to the mapping this schema stores."""
        if isinstance(value, BaseModel):
            return dict(value)
        return value

    @model_validator(mode="after")
    def validate_backend_input(self) -> "DatasetStorageCreate":
        """Validate generic objects against the registered backend schemas."""
        try:
            config, secrets = validate_storage_input(self.config, self.secrets)
        except StorageConfigurationError as error:
            raise ValueError(str(error)) from None
        self.config = config.model_dump(mode="json")
        self.secrets = (
            secrets.model_dump(mode="python") if secrets is not None else None
        )
        return self


class DatasetStorageCheckResult(BaseModel):
    """Safe result from testing a dataset storage connection."""

    healthy: bool
    """Whether the configured storage was reachable."""


class DatasetStorage(BaseModel):
    """Schema for dataset storage objects returned to the user."""

    model_config = ConfigDict(from_attributes=True)

    config: dict[str, object]
    """The versioned storage backend configuration."""


DatasetStorageConfig = dict[str, object]


class DatasetCreate(BaseModel):
    """Schema for Dataset objects created by the user."""

    name: str = Field(..., min_length=1)
    """The name of the dataset."""

    description: str | None = Field(None)
    """The description of the dataset."""

    storage: DatasetStorageCreate
    """The storage configuration for the dataset."""

    include_subfolders: bool = True
    """Whether to register audio found in folders below the storage root."""

    tag_recordings_by_folder: bool = False
    """Tag recordings with the first folder below the storage root."""


class Dataset(BaseSchema):
    """Schema for Dataset objects returned to the user."""

    uuid: UUID
    """The uuid of the dataset."""

    id: int = Field(..., exclude=True)
    """The database id of the dataset."""

    name: str
    """The name of the dataset."""

    description: str | None
    """The description of the dataset."""

    storage: DatasetStorage | None = None
    """The storage configuration of the dataset."""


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

    path: str
    """The path to the file."""

    state: FileState
    """The state of the file."""


class DatasetRecordingCreate(BaseModel):
    """Schema for DatasetRecording objects created by the user."""

    path: str
    """The path to the recording in the dataset directory."""


class DatasetRecording(BaseSchema):
    """Schema for DatasetRecording objects returned to the user."""

    recording: Recording
    """The uuid of the recording."""

    state: FileState = Field(default=FileState.REGISTERED)
    """The state of the file."""

    path: str
    """The path to the recording in the dataset directory."""


class DatasetDirectory(BaseModel):
    """A child directory available in the audio directory."""

    name: str
    """The directory name."""

    path: str
    """The directory path relative to the audio root."""

    absolute: str
    """The absolute path of the directory."""


class DatasetDirectoryBrowse(BaseModel):
    """A directory listing within the audio directory."""

    path: str
    """The listed path relative to the audio root."""

    absolute: str
    """The absolute path of the listed directory."""

    parent: str | None
    """The parent path relative to the audio root."""

    directories: list[DatasetDirectory]
    """Immediate child directories."""


class DatasetRegistrationFailure(BaseModel):
    """A file that could not be registered with a dataset."""

    locator: str
    """The path of the file relative to the dataset storage root."""

    code: str
    """Machine-readable cause of the failure."""

    stage: str
    """Registration stage in which the failure happened."""


class DatasetRegistrationSummary(BaseModel):
    """Counts describing how audio files were registered with a dataset."""

    files_found: int = 0
    """Audio files found in the dataset storage and selected for registration."""

    registered: int = 0
    """Files registered and linked to the dataset by this operation."""

    already_bound: int = 0
    """Files that were already linked to the dataset."""

    duplicates: int = 0
    """Files whose content is already linked to the dataset at another path."""

    failures: int = 0
    """Files that could not be registered."""

    failed: list[DatasetRegistrationFailure] = Field(default_factory=list)
    """The first failed files, to help the user fix them."""

    folder_tag_warning: str | None = None
    """Notice when folder tagging was absent, uniform, or ambiguous."""

    @classmethod
    def from_report(
        cls, report: RegistrationReport, *, max_failures: int = 20
    ) -> "DatasetRegistrationSummary":
        """Summarize a registration report for API clients."""
        counts = report.counts
        return cls(
            files_found=(
                counts.registered
                + counts.already_bound
                + counts.duplicates
                + counts.failures
            ),
            registered=counts.registered,
            already_bound=counts.already_bound,
            duplicates=counts.duplicates,
            failures=counts.failures,
            failed=[
                DatasetRegistrationFailure(
                    locator=failure.locator,
                    code=failure.code,
                    stage=failure.stage,
                )
                for failure in report.failures[:max_failures]
            ],
            folder_tag_warning=report.folder_tag_warning,
        )
