"""Add dataset storage and backfill local configs.

Revision ID: 2579e911fbdb
Revises: a8a44e0eea11
Create Date: 2026-07-09 11:15:01.533549

"""

import logging
import os
import warnings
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
