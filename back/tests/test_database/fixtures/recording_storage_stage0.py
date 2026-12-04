"""Create synthetic databases before and after the existing storage migration.

Run from back/ with the backend Python environment available::

    python tests/test_database/fixtures/recording_storage_stage0.py /tmp/new-output-dir

The output directory must not exist. No real Whombat database is opened.
"""

import argparse
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from alembic import command

from whombat.system import database
from whombat.system.settings import Settings

if __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tests.test_database.fixtures.isolated_settings import (
    temporary_whombat_settings,
)

LEGACY_REVISION = "a8a44e0eea11"
BOUND_RECORDING_ID = 1
UNBOUND_RECORDING_ID = 2
CREATED_ON = datetime(2024, 1, 1, tzinfo=timezone.utc).isoformat()


def make_alembic_config(database_file: Path):
    """Point Alembic at a new, synthetic SQLite database."""
    settings = Settings(db_name=str(database_file))
    url = database.get_database_url(settings, is_async=False)
    return database.create_alembic_config(url, is_async=False)


def insert_dataset(connection: sqlite3.Connection) -> None:
    """Create a dataset whose old audio directory is a relative path."""
    connection.execute(
        "INSERT INTO dataset (id, uuid, name, description, audio_dir, created_on) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            1,
            "11111111-1111-4111-8111-111111111111",
            "stage0",
            "migration example",
            "field/audio",
            CREATED_ON,
        ),
    )


def insert_recording(
    connection: sqlite3.Connection,
    recording_id: int,
    digest: str,
    path: str,
) -> None:
    """Create an old-style recording with a UUID, MD5 hash, and path."""
    connection.execute(
        "INSERT INTO recording (id, uuid, hash, path, duration, samplerate, "
        "channels, time_expansion, created_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            recording_id,
            f"22222222-2222-4222-8222-{recording_id:012d}",
            digest,
            path,
            1.0,
            44100,
            1,
            1.0,
            CREATED_ON,
        ),
    )


def insert_legacy_example(database_file: Path) -> None:
    """Create one bound recording and one without any dataset binding."""
    with closing(sqlite3.connect(database_file)) as connection:
        with connection:
            insert_dataset(connection)
            insert_recording(
                connection,
                BOUND_RECORDING_ID,
                "a" * 32,
                "field/audio/a.wav",
            )
            insert_recording(
                connection,
                UNBOUND_RECORDING_ID,
                "b" * 32,
                "orphan.wav",
            )
            connection.execute(
                "INSERT INTO dataset_recording "
                "(dataset_id, recording_id, path, created_on) "
                "VALUES (?, ?, ?, ?)",
                (1, BOUND_RECORDING_ID, "a.wav", CREATED_ON),
            )


def save_database_snapshot(source_file: Path, snapshot_file: Path) -> None:
    """Use SQLite's backup API for a consistent copy, even with WAL files."""
    with closing(sqlite3.connect(source_file)) as source:
        with closing(sqlite3.connect(snapshot_file)) as destination:
            source.backup(destination)


def show_snapshot_summary(snapshot_file: Path) -> None:
    """Print the revision and the number of recordings that survived."""
    with closing(sqlite3.connect(snapshot_file)) as connection:
        revision = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0]
        recordings = connection.execute(
            "SELECT COUNT(*) FROM recording"
        ).fetchone()[0]
    print(
        f"{snapshot_file.name}: revision={revision}, recordings={recordings}"
    )


def make_review_snapshots(output_dir: Path) -> None:
    """Keep both copies and remove only the scratch database we created."""
    output_dir.mkdir(parents=True, exist_ok=False)
    scratch_file = output_dir / "scratch.sqlite"
    config = make_alembic_config(scratch_file)

    command.upgrade(config, LEGACY_REVISION)
    insert_legacy_example(scratch_file)
    before_file = output_dir / "pre-storage.sqlite"
    save_database_snapshot(scratch_file, before_file)

    with temporary_whombat_settings(
        audio_root=output_dir / "audio-root", parent_dir=output_dir
    ):
        command.upgrade(config, "head")
    after_file = output_dir / "post-storage.sqlite"
    save_database_snapshot(scratch_file, after_file)
    scratch_file.unlink()

    show_snapshot_summary(before_file)
    show_snapshot_summary(after_file)


def main() -> None:
    """Parse the output directory and create the two review snapshots."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output_dir", type=Path, help="New directory for synthetic databases"
    )
    output_dir = parser.parse_args().output_dir.resolve()
    if output_dir.exists():
        parser.error(f"Output directory already exists: {output_dir}")
    make_review_snapshots(output_dir)


if __name__ == "__main__":
    main()
