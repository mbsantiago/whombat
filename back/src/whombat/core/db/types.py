from dataclasses import dataclass
from typing import Any, Literal

from whombat.models.base import Base as DatabaseModel

__all__ = [
    "DatabaseModel",
    "CreateOutcome",
    "CreateStatus",
]


CreateStatus = Literal["created", "existing", "duplicate", "failed"]


@dataclass(frozen=True)
class CreateOutcome[A: DatabaseModel]:
    status: CreateStatus
    key: Any
    values: dict
    obj: A | None = None
    error: Exception | None = None
