from dataclasses import dataclass
from typing import Any, Literal

from whombat.models.base import Base as DatabaseModel

__all__ = [
    "DatabaseModel",
    "CreateOutcome",
    "CreateManyReport",
    "CreateStatus",
]


CreateStatus = Literal["created", "existing", "duplicate", "failed"]


@dataclass(frozen=True)
class CreateOutcome[A]:
    status: CreateStatus
    key: Any
    values: dict
    obj: A | None = None
    error: Exception | None = None


@dataclass(frozen=True)
class CreateManyReport[A]:
    """One keyed outcome per supplied input, including failed inputs."""

    outcomes: list[CreateOutcome[A]]

    @property
    def created(self) -> list[CreateOutcome[A]]:
        return [item for item in self.outcomes if item.status == "created"]

    @property
    def existing(self) -> list[CreateOutcome[A]]:
        return [item for item in self.outcomes if item.status == "existing"]

    @property
    def duplicates(self) -> list[CreateOutcome[A]]:
        return [item for item in self.outcomes if item.status == "duplicate"]

    @property
    def failures(self) -> list[CreateOutcome[A]]:
        return [item for item in self.outcomes if item.status == "failed"]
