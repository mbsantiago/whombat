"""Outcomes of dataset recording registration."""

from dataclasses import dataclass, field
from typing import Literal

import soundfile as sf
from sqlalchemy.exc import IntegrityError

from whombat.core.audio import exceptions as audio_exceptions
from whombat.core.db import exceptions as db_exceptions
from whombat.core.storages import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageError,
    StoragePermissionError,
    StorageUnavailableError,
)
from whombat.schemas.recordings import Recording

__all__ = [
    "RegistrationEntry",
    "DuplicateEntry",
    "RegistrationFailure",
    "RegistrationCounts",
    "RegistrationReport",
]


@dataclass(frozen=True)
class RegistrationEntry:
    locator: str
    recording: Recording


@dataclass(frozen=True)
class DuplicateEntry:
    locator: str
    recording: Recording
    retained_locator: str


FailureStage = Literal["locator", "scan", "metadata", "binding"]


@dataclass(frozen=True)
class RegistrationFailure:
    locator: str
    code: str
    message: str
    error: Exception
    stage: FailureStage


@dataclass(frozen=True)
class RegistrationCounts:
    registered: int
    already_bound: int
    duplicates: int
    failures: int


@dataclass
class RegistrationReport:
    registered: list[RegistrationEntry] = field(default_factory=list)
    already_bound: list[RegistrationEntry] = field(default_factory=list)
    duplicates: list[DuplicateEntry] = field(default_factory=list)
    failures: list[RegistrationFailure] = field(default_factory=list)
    folder_tag_warning: str | None = None
    """Notice when folder tagging was absent, uniform or ambiguous."""

    def record_binding(
        self,
        locator: str,
        recording: Recording,
        retained_locator: str | None = None,
    ) -> None:
        """Classify a successful registration using the retained binding."""
        if retained_locator is None:
            self.registered.append(RegistrationEntry(locator, recording))
        elif retained_locator == locator:
            self.already_bound.append(RegistrationEntry(locator, recording))
        else:
            self.duplicates.append(
                DuplicateEntry(locator, recording, retained_locator)
            )

    def add_failure(
        self, locator: str, error: Exception, *, stage: FailureStage
    ) -> None:
        """Classify a failure by cause and registration stage."""
        if isinstance(error, InvalidLocatorError):
            code = "invalid_locator"
        elif isinstance(error, RecordingNotFoundError):
            code = "recording_not_found"
        elif isinstance(error, StoragePermissionError):
            code = "storage_permission"
        elif isinstance(error, StorageUnavailableError):
            code = "storage_unavailable"
        elif isinstance(error, StorageError):
            code = "storage_error"
        elif isinstance(
            error, (sf.LibsndfileError, audio_exceptions.InvalidAudioFileError)
        ):
            code = "unreadable_audio"
        elif isinstance(
            error, (db_exceptions.DataIntegrityError, IntegrityError)
        ):
            code = "data_integrity"
        elif isinstance(error, OSError):
            code = "file_read_error"
        else:
            code = "invalid_metadata"
        self.failures.append(
            RegistrationFailure(locator, code, str(error), error, stage)
        )

    @property
    def counts(self) -> RegistrationCounts:
        """Count each registration outcome."""
        return RegistrationCounts(
            registered=len(self.registered),
            already_bound=len(self.already_bound),
            duplicates=len(self.duplicates),
            failures=len(self.failures),
        )
