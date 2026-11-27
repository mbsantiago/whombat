"""Outcomes of importing a dataset from AOEF."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from whombat.schemas.datasets import Dataset, DatasetRecording
from whombat.schemas.recordings import Recording


@dataclass(frozen=True)
class DatasetImportEntry:
    """Verification and binding outcome for one source recording."""

    source_uuid: UUID
    source_hash: str | None
    locator: str
    recording: Recording | None = None
    binding: DatasetRecording | None = None
    error: Exception | None = None
    outcome: Literal["bound", "already_bound", "duplicate", "failed"] = (
        "failed"
    )


@dataclass(frozen=True)
class DatasetImportReport:
    """Imported dataset and the outcomes for all recording entries."""

    dataset: Dataset | None
    entries: list[DatasetImportEntry]
