"""Add dataset storage and backfill local configs.

Revision ID: 2579e911fbdb
Revises: a8a44e0eea11
Create Date: 2026-07-09 11:15:01.533549

"""

import logging
import os
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pydantic import ValidationError

from whombat.system.data import get_whombat_settings_file
from whombat.system.settings import Settings, get_settings

logger = logging.getLogger(__name__)

# revision identifiers, used by Alembic.
revision: str = "2579e911fbdb"
down_revision: Union[str, None] = "a8a44e0eea11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _default_audio_root(reason: str) -> Path:
    """Warn about a settings problem and use the legacy home default."""
    home = Path.home()
    message = (
        f"{reason}; using home audio root {home} for dataset storage "
        "backfill. Verify migrated dataset roots after upgrading."
    )
    logger.warning(message)
    warnings.warn(message, UserWarning, stacklevel=2)
    return home


def get_whombat_base_dir() -> Path:
    """Read the legacy audio root or warn when using its home default."""
    try:
        settings_file = get_whombat_settings_file()
        if settings_file.is_file():
            Settings.model_validate_json(settings_file.read_text())
            root = get_settings().audio_dir
        elif "WHOMBAT_AUDIO_DIR" in os.environ:
            root = Settings().audio_dir
        else:
            return _default_audio_root(
                f"Whombat settings file {settings_file} is missing"
            )
    except (OSError, ValidationError) as exc:
        return _default_audio_root(
            f"Whombat audio settings could not be loaded ({type(exc).__name__})"
        )
    if not root.is_absolute():
        return _default_audio_root(f"Configured audio root {root} is relative")
    return root


def get_dataset_rows(
    bind: sa.engine.Connection,
) -> Sequence[sa.Row[tuple[int, str]]]:
    dataset = sa.table(
        "dataset",
        sa.column("id", sa.Integer()),
        sa.column("audio_dir", sa.String()),
    )
    return bind.execute(sa.select(dataset.c.id, dataset.c.audio_dir)).all()


def resolve_path(base_dir: Path | None, audio_dir: str) -> Path:
    root = Path(audio_dir)
    if root.is_absolute():
        return root
    if base_dir is None:
        raise ValueError("Relative dataset paths require an audio root")

    root = Path(os.path.normpath(base_dir / root))
    if not root.is_relative_to(base_dir):
        raise ValueError(
            f"Audio directory {audio_dir} escapes the configured root: {base_dir}"
        )
    return root


def get_dataset_storage_row(
    dataset_id: int, audio_dir: str, base_dir: Path | None
):
    from whombat.core.storages.filesystem import LocalDatasetStorageConfig

    root = resolve_path(base_dir, audio_dir)
    config = LocalDatasetStorageConfig(base_dir=root)
    return {
        "dataset_id": dataset_id,
        "storage_type": "local",
        "config": config.model_dump(mode="json"),
    }


def backfill_recording_bindings(
    bind: sa.engine.Connection,
    dataset_roots: Sequence[tuple[int, Path]],
    base_dir: Path | None,
) -> None:
    """Bind legacy file locations to matching datasets and prune empty rows.

    An unmatched recording with related work stops the upgrade for repair.
    """
    recording = sa.table(
        "recording",
        sa.column("id", sa.Integer()),
        sa.column("path", sa.String()),
    )
    binding = sa.table(
        "dataset_recording",
        sa.column("dataset_id", sa.Integer()),
        sa.column("recording_id", sa.Integer()),
        sa.column("path", sa.String()),
        sa.column("created_on", sa.DateTime()),
    )
    unbound = bind.execute(
        sa.select(recording.c.id, recording.c.path)
        .outerjoin(binding, recording.c.id == binding.c.recording_id)
        .where(binding.c.recording_id.is_(None))
    ).all()
    if not unbound:
        return

    inspector = sa.inspect(bind)
    reference_columns = [
        (table_name, column)
        for table_name in inspector.get_table_names()
        for fk in inspector.get_foreign_keys(table_name)
        if fk["referred_table"] == "recording"
        for column in fk["constrained_columns"]
        if table_name != "dataset_recording"
    ]
    planned_bindings: list[dict[str, object]] = []
    unreferenced_ids: list[int] = []
    for recording_id, raw_path in unbound:
        path = Path(raw_path)
        if not path.is_absolute():
            root = base_dir or get_whombat_base_dir()
            path = Path(os.path.normpath(root / path))
        matches = [
            (dataset_id, path.relative_to(dataset_root).as_posix())
            for dataset_id, dataset_root in dataset_roots
            if path.is_relative_to(dataset_root) and path != dataset_root
        ]
        if matches:
            planned_bindings.extend(
                {
                    "dataset_id": dataset_id,
                    "recording_id": recording_id,
                    "path": locator,
                    "created_on": datetime.now(timezone.utc),
                }
                for dataset_id, locator in matches
            )
            continue

        referenced_by = []
        for table_name, column in reference_columns:
            reference = sa.table(table_name, sa.column(column, sa.Integer()))
            related = bind.execute(
                sa.select(reference.c[column])
                .where(reference.c[column] == recording_id)
                .limit(1)
            ).first()
            if related is not None:
                referenced_by.append(table_name)
        if referenced_by:
            raise ValueError(
                f"Recording {recording_id} has no dataset binding and is "
                f"referenced by {', '.join(sorted(set(referenced_by)))}"
            )
        unreferenced_ids.append(recording_id)

    if planned_bindings:
        bind.execute(sa.insert(binding), planned_bindings)
    for recording_id in unreferenced_ids:
        logger.warning("Deleting unbound recording %s", recording_id)
        bind.execute(
            sa.delete(recording).where(recording.c.id == recording_id)
        )


def alter_recording_path_nullable(nullable: bool) -> None:
    """Change path nullability while retaining SQLite recording bindings."""
    bind = op.get_bind()
    sqlite_with_fks = (
        bind.dialect.name == "sqlite"
        and bind.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    )
    if sqlite_with_fks:
        # Batch alteration replaces recording; SQLite requires this switch
        # outside a transaction while other tables reference that table.
        with op.get_context().autocommit_block():
            bind.exec_driver_sql("PRAGMA foreign_keys=OFF")
    try:
        with op.batch_alter_table("recording") as batch_op:
            batch_op.alter_column(
                "path", existing_type=sa.String(), nullable=nullable
            )
        if (
            sqlite_with_fks
            and bind.exec_driver_sql("PRAGMA foreign_key_check").first()
            is not None
        ):
            raise ValueError("Recording path migration broke a foreign key")
    finally:
        if sqlite_with_fks:
            with op.get_context().autocommit_block():
                bind.exec_driver_sql("PRAGMA foreign_keys=ON")


def upgrade() -> None:
    bind = op.get_bind()
    rows = get_dataset_rows(bind)
    base_dir: Path | None = None
    storage_rows = []
    for dataset_id, audio_dir in rows:
        if not Path(audio_dir).is_absolute() and base_dir is None:
            base_dir = get_whombat_base_dir()
        storage_rows.append(
            get_dataset_storage_row(dataset_id, audio_dir, base_dir)
        )

    dataset_roots = [
        (dataset_id, resolve_path(base_dir, audio_dir))
        for dataset_id, audio_dir in rows
    ]
    backfill_recording_bindings(bind, dataset_roots, base_dir)

    op.create_table(
        "dataset_storage",
        sa.Column("dataset_id", sa.Integer(), nullable=False),
        sa.Column(
            "storage_type", sa.String(), nullable=False, server_default="local"
        ),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id"], ["dataset.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("dataset_id"),
    )

    if storage_rows:
        storage = sa.table(
            "dataset_storage",
            sa.column("dataset_id", sa.Integer()),
            sa.column("storage_type", sa.String()),
            sa.column("config", sa.JSON()),
        )
        op.bulk_insert(storage, storage_rows)

    alter_recording_path_nullable(nullable=True)


def downgrade() -> None:
    bind = op.get_bind()
    recording = sa.table("recording", sa.column("path", sa.String()))
    missing_paths = bind.execute(
        sa.select(recording.c.path).where(recording.c.path.is_(None)).limit(1)
    ).first()
    if missing_paths is not None:
        raise ValueError(
            "Assign paths to metadata-only recordings before downgrading"
        )
    alter_recording_path_nullable(nullable=False)
    op.drop_table("dataset_storage")
