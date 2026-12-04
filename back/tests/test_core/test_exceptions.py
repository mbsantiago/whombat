"""Tests for the shared application exception hierarchy."""

from whombat.core.audio.exceptions import InvalidAudioFileError
from whombat.core.db.exceptions import DataIntegrityError, DuplicateObjectError
from whombat.core.storages.exceptions import StorageError
from whombat.exceptions import WhombatError


def test_specialized_exceptions_share_the_application_base() -> None:
    """Allow application boundaries to catch subsystem errors uniformly."""
    for exception_type in (
        DataIntegrityError,
        DuplicateObjectError,
        InvalidAudioFileError,
        StorageError,
    ):
        assert issubclass(exception_type, WhombatError)
