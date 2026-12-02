"""Errors raised for database-backed operations."""

from whombat.exceptions import WhombatError

__all__ = [
    "DataIntegrityError",
    "DuplicateObjectError",
    "MissingDatabaseError",
]


class DuplicateObjectError(RuntimeError, WhombatError):
    """A unique application object already exists."""


class MissingDatabaseError(RuntimeError, WhombatError):
    """The configured database cannot be opened or reached."""


class DataIntegrityError(RuntimeError, WhombatError):
    """Database constraints prevent an operation."""
