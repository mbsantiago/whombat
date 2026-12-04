"""Upgrade tests for the dataset storage backfill revision."""

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import inspect

from whombat.system.data import get_whombat_settings_file
from whombat.system.settings import (
    Settings,
    get_settings,
    write_settings_to_file,
)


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
    alembic_runner, migrated_dataset_row, alembic_engine, tmp_path: Path
):
    audio_root = tmp_path / "saved-audio-root"
    write_settings_to_file(Settings(audio_dir=audio_root))
    alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        storage_rows = conn.exec_driver_sql(
            "SELECT dataset_id, storage_type, config, created_on "
            "FROM dataset_storage"
        ).fetchall()

    assert len(storage_rows) == 1
    dataset_id, storage_type, config, created_on = storage_rows[0]

    assert dataset_id == migrated_dataset_row.id
    assert created_on is not None
    assert storage_type == "local"
    assert json.loads(config) == {
        "storage_type": "local",
        "schema_version": 1,
        "base_dir": str(audio_root / migrated_dataset_row.audio_dir),
    }


def test_upgrade_resolves_relative_dataset_dir_against_configured_audio_root(
    alembic_runner,
    alembic_engine,
    migrated_dataset_row,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Backfill a relative legacy dataset path beneath the configured root."""
    audio_root = tmp_path / "whombat-audio"
    monkeypatch.setenv("WHOMBAT_AUDIO_DIR", str(audio_root))
    get_settings.cache_clear()
    try:
        alembic_runner.migrate_up_one()
    finally:
        get_settings.cache_clear()

    with alembic_engine.connect() as conn:
        config_json = conn.exec_driver_sql(
            "SELECT config FROM dataset_storage WHERE dataset_id = ?",
            (migrated_dataset_row.id,),
        ).scalar_one()

    assert json.loads(config_json) == {
        "storage_type": "local",
        "schema_version": 1,
        "base_dir": str(audio_root / migrated_dataset_row.audio_dir),
    }, json.loads(config_json)


def test_upgrade_preserves_absolute_dataset_audio_dir(
    alembic_runner,
    alembic_engine,
    migrated_dataset_row,
    tmp_path: Path,
) -> None:
    """Retain an existing absolute dataset root without prefixing it."""
    absolute_root = tmp_path / "external-drive" / "recordings"
    write_settings_to_file(Settings(audio_dir=tmp_path / "legacy-audio"))
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "UPDATE dataset SET audio_dir = ? WHERE id = ?",
            (str(absolute_root), migrated_dataset_row.id),
        )

    alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        config_json = conn.exec_driver_sql(
            "SELECT config FROM dataset_storage WHERE dataset_id = ?",
            (migrated_dataset_row.id,),
        ).scalar_one()

    assert json.loads(config_json) == {
        "storage_type": "local",
        "schema_version": 1,
        "base_dir": str(absolute_root),
    }


def test_upgrade_warns_on_relative_configured_audio_root(
    alembic_runner, migrated_dataset_row, alembic_engine, caplog
) -> None:
    """Use home with a warning when the configured audio root is relative."""
    write_settings_to_file(Settings(audio_dir=Path("relative-root")))

    with (
        caplog.at_level("WARNING"),
        pytest.warns(UserWarning, match="using home audio root"),
    ):
        alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        config_json = conn.exec_driver_sql(
            "SELECT config FROM dataset_storage WHERE dataset_id = ?",
            (migrated_dataset_row.id,),
        ).scalar_one()
    assert json.loads(config_json)["base_dir"] == str(
        Path.home() / migrated_dataset_row.audio_dir
    )
    assert "Configured audio root relative-root is relative" in caplog.text


def test_upgrade_warns_on_invalid_settings_file(
    alembic_runner, migrated_dataset_row, alembic_engine, caplog
) -> None:
    """Log the home fallback while retaining an invalid settings file."""
    settings_file = get_whombat_settings_file()
    settings_file.write_text("{invalid")

    with (
        caplog.at_level("WARNING"),
        pytest.warns(UserWarning, match="using home audio root"),
    ):
        alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        config_json = conn.exec_driver_sql(
            "SELECT config FROM dataset_storage WHERE dataset_id = ?",
            (migrated_dataset_row.id,),
        ).scalar_one()
    assert json.loads(config_json)["base_dir"] == str(
        Path.home() / migrated_dataset_row.audio_dir
    )
    assert "audio settings could not be loaded" in caplog.text
    assert settings_file.read_text() == "{invalid"


def test_upgrade_warns_on_missing_settings_file(
    alembic_runner, migrated_dataset_row, alembic_engine, caplog
) -> None:
    """Log the home fallback when legacy settings are missing."""
    with (
        caplog.at_level("WARNING"),
        pytest.warns(UserWarning, match="using home audio root"),
    ):
        alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        config_json = conn.exec_driver_sql(
            "SELECT config FROM dataset_storage WHERE dataset_id = ?",
            (migrated_dataset_row.id,),
        ).scalar_one()
    assert json.loads(config_json)["base_dir"] == str(
        Path.home() / migrated_dataset_row.audio_dir
    )
    assert "settings file" in caplog.text


def test_upgrade_rejects_relative_dataset_dir_outside_audio_root(
    alembic_runner,
    migrated_dataset_row,
    alembic_engine,
    tmp_path: Path,
) -> None:
    """Reject legacy paths that escape the configured audio root."""
    write_settings_to_file(Settings(audio_dir=tmp_path / "legacy-audio"))
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "UPDATE dataset SET audio_dir = ? WHERE id = ?",
            ("../outside", migrated_dataset_row.id),
        )

    with pytest.raises(ValueError, match="escapes the configured root"):
        alembic_runner.migrate_up_one()
    with alembic_engine.connect() as conn:
        assert not inspect(conn).has_table("dataset_storage")


def test_upgrade_deletes_unreferenced_unbound_recordings(
    alembic_runner, orphan_recording_row, alembic_engine
):
    alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        remaining = conn.exec_driver_sql(
            "SELECT id FROM recording WHERE id = ?",
            (orphan_recording_row["id"],),
        ).first()
    assert remaining is None


def test_upgrade_binds_recordings_under_a_dataset_root(
    alembic_runner,
    migrated_dataset_row,
    orphan_recording_row,
    alembic_engine,
    tmp_path: Path,
):
    write_settings_to_file(Settings(audio_dir=tmp_path))
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "UPDATE recording SET path = ? WHERE id = ?",
            ("dataset-a/audio/orphan.wav", orphan_recording_row["id"]),
        )

    alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        locator = conn.exec_driver_sql(
            "SELECT path FROM dataset_recording WHERE dataset_id = ? AND recording_id = ?",
            (migrated_dataset_row.id, orphan_recording_row["id"]),
        ).scalar_one()
    assert locator == "orphan.wav"


def test_upgrade_reports_unbound_recordings_with_dependent_work(
    alembic_runner, orphan_recording_row, alembic_engine, caplog
):
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO clip (id, uuid, recording_id, start_time, end_time, created_on) VALUES (?, ?, ?, ?, ?, ?)",
            (
                1,
                str(uuid4()),
                orphan_recording_row["id"],
                0.0,
                1.0,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    with pytest.raises(ValueError, match="referenced by clip"):
        alembic_runner.migrate_up_one()

    assert "Migration step failed: Backfill recording bindings" in caplog.text
    assert (
        f"Recording {orphan_recording_row['id']} has no dataset binding"
        in caplog.text
    )
    assert orphan_recording_row["path"] in caplog.text

    with alembic_engine.connect() as conn:
        remaining = conn.exec_driver_sql(
            "SELECT id FROM recording WHERE id = ?",
            (orphan_recording_row["id"],),
        ).scalar_one()
    assert remaining == orphan_recording_row["id"]


def test_upgrade_preserves_binding_and_accepts_metadata_only_recording(
    alembic_runner,
    alembic_engine,
    migrated_dataset_row,
    orphan_recording_row,
    tmp_path: Path,
    caplog,
) -> None:
    write_settings_to_file(Settings(audio_dir=tmp_path))
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO dataset_recording (dataset_id, recording_id, path, created_on) VALUES (?, ?, ?, ?)",
            (
                migrated_dataset_row.id,
                orphan_recording_row["id"],
                orphan_recording_row["path"],
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    alembic_runner.migrate_up_one()

    assert "has a stale dataset binding" in caplog.text
    assert orphan_recording_row["path"] in caplog.text
    resolved_path = (
        tmp_path
        / migrated_dataset_row.audio_dir
        / orphan_recording_row["path"]
    )
    assert str(resolved_path) in caplog.text

    with alembic_engine.begin() as conn:
        binding = conn.exec_driver_sql(
            "SELECT path FROM dataset_recording WHERE dataset_id = ? AND recording_id = ?",
            (migrated_dataset_row.id, orphan_recording_row["id"]),
        ).scalar_one()
        assert binding == orphan_recording_row["path"]
        assert "path" not in {
            column["name"] for column in inspect(conn).get_columns("recording")
        }

        conn.exec_driver_sql(
            "INSERT INTO recording (uuid, hash, duration, samplerate, channels, time_expansion, created_on) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(uuid4()),
                "sha256:" + "b" * 64,
                1.0,
                8000,
                1,
                1.0,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

        conn.exec_driver_sql(
            "DELETE FROM recording WHERE hash = ?",
            ("sha256:" + "b" * 64,),
        )

    alembic_runner.migrate_down_one()
    with alembic_engine.connect() as conn:
        assert conn.exec_driver_sql(
            "SELECT path FROM recording WHERE id = ?",
            (orphan_recording_row["id"],),
        ).scalar_one() == str(
            tmp_path
            / migrated_dataset_row.audio_dir
            / orphan_recording_row["path"]
        )
        assert conn.exec_driver_sql(
            "SELECT audio_dir FROM dataset WHERE id = ?",
            (migrated_dataset_row.id,),
        ).scalar_one() == str(tmp_path / migrated_dataset_row.audio_dir)
        assert (
            conn.exec_driver_sql(
                "SELECT path FROM dataset_recording WHERE dataset_id = ? AND recording_id = ?",
                (migrated_dataset_row.id, orphan_recording_row["id"]),
            ).scalar_one()
            == orphan_recording_row["path"]
        )


@pytest.mark.usefixtures("migrated_dataset_row")
def test_downgrade_reports_unbound_recording_before_changing_schema(
    alembic_runner, alembic_engine, caplog
) -> None:
    alembic_runner.migrate_up_one()
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO recording (id, uuid, hash, duration, samplerate, channels, time_expansion, created_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                42,
                str(uuid4()),
                "sha256:" + "b" * 64,
                1.0,
                8000,
                1,
                1.0,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    with pytest.raises(ValueError, match="without dataset bindings"):
        alembic_runner.migrate_down_one()

    assert (
        "Recording 42 requires a dataset binding before downgrade"
        in caplog.text
    )
    with alembic_engine.connect() as conn:
        assert inspect(conn).has_table("dataset_storage")
        assert "audio_dir" not in {
            column["name"] for column in inspect(conn).get_columns("dataset")
        }


@pytest.mark.usefixtures("migrated_dataset_row")
def test_downgrade_rejects_multiple_locations_for_one_recording(
    alembic_runner,
    alembic_engine,
    orphan_recording_row,
    tmp_path: Path,
) -> None:
    write_settings_to_file(Settings(audio_dir=tmp_path))
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "UPDATE recording SET path = ? WHERE id = ?",
            ("dataset-a/audio/orphan.wav", orphan_recording_row["id"]),
        )
        conn.exec_driver_sql(
            "INSERT INTO dataset (id, uuid, name, audio_dir, created_on) VALUES (?, ?, ?, ?, ?)",
            (
                2,
                str(uuid4()),
                "dataset-b",
                "dataset-b/audio",
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    alembic_runner.migrate_up_one()
    with alembic_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO dataset_recording (dataset_id, recording_id, path, created_on) VALUES (?, ?, ?, ?)",
            (
                2,
                orphan_recording_row["id"],
                "orphan.wav",
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    with pytest.raises(ValueError, match="ambiguous legacy paths"):
        alembic_runner.migrate_down_one()

    with alembic_engine.connect() as conn:
        assert inspect(conn).has_table("dataset_storage")
        assert (
            conn.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            == "2579e911fbdb"
        )


@pytest.mark.usefixtures("migrated_dataset_row")
def test_failed_sqlite_fk_check_rolls_back_upgrade(
    alembic_runner,
    alembic_engine,
    orphan_recording_row,
    tmp_path: Path,
) -> None:
    write_settings_to_file(Settings(audio_dir=tmp_path))
    with alembic_engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
        conn.exec_driver_sql(
            "INSERT INTO dataset_recording (dataset_id, recording_id, path, created_on) VALUES (?, ?, ?, ?)",
            (99, 99, "dangling.wav", datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        conn.commit()

    with pytest.raises(
        ValueError, match="SQLite migration foreign key check failed"
    ):
        alembic_runner.migrate_up_one()

    with alembic_engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert (
            conn.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            == "a8a44e0eea11"
        )
        assert not inspect(conn).has_table("dataset_storage")
        assert "audio_dir" in {
            column["name"] for column in inspect(conn).get_columns("dataset")
        }
        assert (
            conn.exec_driver_sql(
                "SELECT path FROM recording WHERE id = ?",
                (orphan_recording_row["id"],),
            ).scalar_one()
            == orphan_recording_row["path"]
        )
