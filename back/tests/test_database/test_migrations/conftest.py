"""Isolated settings and database fixtures for migration tests."""

from pathlib import Path

import pytest
from sqlalchemy.engine import URL

from whombat.system import database
from whombat.system.settings import Settings


@pytest.fixture(autouse=True)
def isolated_migration_settings(isolated_whombat_settings_dir: Path) -> Path:
    """Use the shared settings sandbox for migration tests."""
    return isolated_whombat_settings_dir


@pytest.fixture
def alembic_db_path(tmp_path: Path) -> Path:
    """Create a temporary database file for alembic tests."""
    return tmp_path / "alembic.db"


@pytest.fixture
def alembic_db_url(alembic_db_path: Path) -> URL:
    """Return a sync database URL for alembic tests."""
    settings = Settings(db_name=str(alembic_db_path))
    return database.get_database_url(settings, is_async=False)


@pytest.fixture
def alembic_config(alembic_db_url: URL):
    """Provide alembic configuration for pytest-alembic."""
    return database.create_alembic_config(alembic_db_url, is_async=False)


@pytest.fixture
def alembic_engine(alembic_db_url: URL):
    """Provide a clean engine for pytest-alembic."""
    engine = database.create_sync_db_engine(alembic_db_url)
    try:
        yield engine
    finally:
        engine.dispose()
