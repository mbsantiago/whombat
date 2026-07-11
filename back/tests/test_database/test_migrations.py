"""Test suite for migrations and database creation."""

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from pytest_alembic import tests as pytest_alembic_tests
from sqlalchemy.engine import URL

from whombat.system import database
from whombat.system.settings import Settings


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """Create a temporary database file."""
    return tmp_path / "newdb.db"


@pytest.fixture
def db_url(db_path: Path) -> URL:
    """Create a temporary settings file."""
    settings = Settings(db_name=str(db_path))
    return database.get_database_url(settings)


def test_can_detect_database_that_needs_creation(db_path: Path, db_url: URL):
    """Test that we can detect a database that needs creation."""
    assert not db_path.exists()

    cfg = database.create_alembic_config(db_url, is_async=False)
    engine = database.create_sync_db_engine(db_url)

    with engine.connect() as conn:
        assert (
            database.get_db_state(conn, cfg)
            == database.DatabaseState.NEEDS_CREATION
        )


def test_can_detect_database_is_ok(db_path: Path, db_url: URL):
    """Test that we can detect a database that needs creation."""
    assert not db_path.exists()

    cfg = database.create_alembic_config(db_url, is_async=False)

    engine = database.create_sync_db_engine(db_url)
    with engine.connect() as conn:
        database.create_or_update_db(conn, cfg)

    engine = database.create_sync_db_engine(db_url)
    with engine.connect() as conn:
        assert database.get_db_state(conn, cfg) == database.DatabaseState.OK


def test_can_create_database(
    db_url: URL,
    db_path: Path,
):
    """Test that we can create a database."""
    assert not db_path.exists()

    cfg = database.create_alembic_config(db_url, is_async=False)
    engine = database.create_sync_db_engine(db_url)

    with engine.connect() as conn:
        database.create_or_update_db(conn, cfg)

    assert db_path.exists()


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


def test_single_head_revision(alembic_runner):
    pytest_alembic_tests.test_single_head_revision(alembic_runner)


def test_upgrade(alembic_runner):
    pytest_alembic_tests.test_upgrade(alembic_runner)


@pytest.fixture
def migrated_dataset_row(alembic_runner, alembic_engine):
    """Create a legacy dataset row before dataset storage backfill."""
    alembic_runner.migrate_up_to("a8a44e0eea11")

    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO dataset (id, uuid, name, description, audio_dir, created_on) VALUES (?, ?, ?, ?, ?, ?)",
            (
                1,
                str(uuid4()),
                "dataset-a",
                "desc",
                "dataset-a/audio",
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    class Row:
        id = 1
        audio_dir = "dataset-a/audio"

    return Row()


@pytest.fixture
def orphan_recording_row(alembic_runner, alembic_engine):
    """Create a legacy orphan recording row before dataset storage backfill."""
    alembic_runner.migrate_up_to("a8a44e0eea11")

    orphan_uuid = str(uuid4())
    orphan_hash = "sha256:orphan"
    orphan_path = "orphan.wav"

    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO recording (id, uuid, hash, path, duration, samplerate, channels, time_expansion, created_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                1,
                orphan_uuid,
                orphan_hash,
                orphan_path,
                1.0,
                44100,
                1,
                1.0,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    return {
        "id": 1,
        "uuid": orphan_uuid,
        "hash": orphan_hash,
        "path": orphan_path,
    }


def test_upgrade_backfills_dataset_storage(
    alembic_runner, migrated_dataset_row, alembic_engine
):
    alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        storage_rows = conn.exec_driver_sql(
            "SELECT dataset_id, storage_type, config FROM dataset_storage"
        ).fetchall()

    assert len(storage_rows) == 1
    dataset_id, storage_type, config = storage_rows[0]

    assert dataset_id == migrated_dataset_row.id
    assert storage_type == "local"
    assert json.loads(config) == {
        "base_path": str(migrated_dataset_row.audio_dir)
    }


def test_upgrade_deletes_orphan_recordings_and_logs_warning(
    alembic_runner, orphan_recording_row, alembic_engine, caplog
):
    with caplog.at_level("WARNING"):
        alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        orphan_count = conn.exec_driver_sql(
            "SELECT COUNT(*) FROM recording WHERE hash = ?",
            (orphan_recording_row["hash"],),
        ).scalar_one()

    assert orphan_count == 0
    assert "Deleting 1 orphan recording rows" in caplog.text
    assert orphan_recording_row["uuid"] in caplog.text
    assert orphan_recording_row["hash"] in caplog.text
    assert orphan_recording_row["path"] in caplog.text
