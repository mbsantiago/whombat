"""Outcomes of dataset recording registration."""

from dataclasses import dataclass, field

import soundfile as sf

from whombat import exceptions
from whombat.core.storages.exceptions import StorageError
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


@dataclass(frozen=True)
class RegistrationFailure:
    locator: str
    code: str
    message: str
    error: Exception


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

    def add_failure(self, locator: str, error: Exception) -> None:
        """Classify media/database failures separately from storage failures."""
        if isinstance(error, StorageError):
            code = "storage_error"
        elif isinstance(error, sf.LibsndfileError):
            code = "unreadable_audio"
        elif isinstance(error, exceptions.DataIntegrityError):
            code = "data_integrity"
        elif isinstance(error, OSError):
            code = "file_read_error"
        else:
            code = "invalid_metadata"
        self.failures.append(
            RegistrationFailure(locator, code, str(error), error)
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
