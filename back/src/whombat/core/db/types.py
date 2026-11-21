from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy.orm import DeclarativeBase, MappedAsDataclass

__all__ = [
    "DatabaseModel",
    "CreateOutcome",
    "CreateStatus",
]


class DatabaseModel(MappedAsDataclass, DeclarativeBase): ...


CreateStatus = Literal["created", "existing", "duplicate", "failed"]


@dataclass(frozen=True)
class CreateOutcome[A: DatabaseModel]:
    status: CreateStatus
    key: Any
    values: dict
    obj: A | None = None
    error: Exception | None = None
