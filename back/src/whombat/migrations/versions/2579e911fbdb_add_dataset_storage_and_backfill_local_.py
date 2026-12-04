"""Add dataset storage and backfill local configs.

Revision ID: 2579e911fbdb
Revises: a8a44e0eea11
Create Date: 2026-07-09 11:15:01.533549

"""

import logging
import os
import warnings
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pydantic import ValidationError

from whombat.core.storages.filesystem import LocalDatasetStorageConfig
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


def _resolve_dataset_roots(
    rows: Sequence[sa.Row[tuple[int, str]]], base_dir: Path | None
) -> dict[int, Path]:
    """Resolve each legacy dataset directory and identify invalid rows."""
    roots = {}
    for dataset_id, audio_dir in rows:
        try:
            roots[dataset_id] = resolve_path(base_dir, audio_dir)
        except ValueError:
            logger.error(
                "Invalid audio directory for dataset %s: %r",
                dataset_id,
                audio_dir,
            )
            raise
        logger.debug(
            "Dataset %s storage root: %s", dataset_id, roots[dataset_id]
        )
    return roots


def _recording_references(bind: sa.engine.Connection) -> list[tuple[str, str]]:
    """Find foreign keys that can prevent pruning an unbound recording."""
    inspector = sa.inspect(bind)
    return [
        (name, column)
        for name in inspector.get_table_names()
        if name != "dataset_recording"
        for fk in inspector.get_foreign_keys(name)
        if fk["referred_table"] == "recording"
        for column in fk["constrained_columns"]
    ]


def _referencing_tables(
    bind: sa.engine.Connection,
    recording_id: int,
    references: Sequence[tuple[str, str]],
) -> list[str]:
    """Identify tables with work that depends on this recording."""
    names = set()
    for name, column in references:
        reference = sa.table(name, sa.column(column, sa.Integer()))
        query = (
            sa.select(reference.c[column])
            .where(reference.c[column] == recording_id)
            .limit(1)
        )
        if bind.execute(query).first() is not None:
            names.add(name)
    return sorted(names)


def backfill_recording_bindings(
    bind: sa.engine.Connection,
    dataset_roots: dict[int, Path],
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
        sa.column("created_on", sa.DateTime(timezone=True)),
    )
    existing = bind.execute(
        sa.select(
            recording.c.id,
            recording.c.path,
            binding.c.dataset_id,
            binding.c.path,
        ).join(binding, recording.c.id == binding.c.recording_id)
    ).all()
    for recording_id, legacy_path, dataset_id, locator in existing:
        root = dataset_roots.get(dataset_id)
        resolved_path = root / locator if root is not None else None
        if resolved_path is None or not resolved_path.is_file():
            logger.warning(
                "Recording %s has a stale dataset binding; retaining the binding "
                "and dropping legacy path %s (dataset %s, locator %s, resolved path %s)",
                recording_id,
                legacy_path,
                dataset_id,
                locator,
                resolved_path,
            )

    unbound = bind.execute(
        sa.select(recording.c.id, recording.c.path)
        .outerjoin(binding, recording.c.id == binding.c.recording_id)
        .where(binding.c.recording_id.is_(None))
    ).all()
    logger.info("Found %d recordings without dataset bindings", len(unbound))
    if not unbound:
        return

    if base_dir is None and any(
        not Path(path).is_absolute() for _, path in unbound
    ):
        base_dir = get_whombat_base_dir()

    references = _recording_references(bind)
    planned_bindings: list[dict[str, object]] = []
    unreferenced: list[tuple[int, Path]] = []
    blocked: list[str] = []
    for recording_id, raw_path in unbound:
        path = Path(raw_path)
        if not path.is_absolute() and base_dir is not None:
            path = Path(os.path.normpath(base_dir / path))
        matches = [
            (dataset_id, path.relative_to(dataset_root).as_posix())
            for dataset_id, dataset_root in dataset_roots.items()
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

        referenced_by = _referencing_tables(bind, recording_id, references)
        if referenced_by:
            reason = (
                f"Recording {recording_id} has no dataset binding and is "
                f"referenced by {', '.join(referenced_by)}"
            )
            logger.error("%s; resolved legacy path: %s", reason, path)
            blocked.append(reason)
            continue

        unreferenced.append((recording_id, path))

    if blocked:
        raise ValueError(
            f"{blocked[0]}. Repair the dataset bindings for all "
            f"{len(blocked)} referenced recordings listed in the migration log."
        )

    if planned_bindings:
        bind.execute(sa.insert(binding), planned_bindings)

    for recording_id, path in unreferenced:
        logger.warning(
            "Deleting unbound recording %s: no matching dataset root or dependent work (path: %s)",
            recording_id,
            path,
        )
        bind.execute(
            sa.delete(recording).where(recording.c.id == recording_id)
        )

    logger.info(
        "Created %d dataset bindings; deleted %d unreferenced recordings",
        len(planned_bindings),
        len(unreferenced),
    )


@contextmanager
def _migration_step(label: str):
    """Report the migration phase and capture failures with context."""
    logger.info("%s", label)
    try:
        yield
    except Exception:
        logger.exception("Migration step failed: %s", label)
        raise


def _create_dataset_storage(roots: dict[int, Path]) -> None:
    """Create the storage table and populate the resolved local roots."""
    rows = [
        {
            "dataset_id": dataset_id,
            "storage_type": "local",
            "config": LocalDatasetStorageConfig(base_dir=root).model_dump(
                mode="json"
            ),
            "created_on": datetime.now(timezone.utc),
        }
        for dataset_id, root in roots.items()
    ]
    storage = op.create_table(
        "dataset_storage",
        sa.Column("dataset_id", sa.Integer(), nullable=False),
        sa.Column(
            "storage_type", sa.String(), nullable=False, server_default="local"
        ),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("created_on", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id"], ["dataset.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("dataset_id"),
    )
    if rows:
        op.bulk_insert(storage, rows)
    logger.info("Wrote local storage configuration for %d datasets", len(rows))


def _drop_legacy_columns() -> None:
    """Remove legacy columns after storage and bindings are populated."""
    op.drop_index("ix_recording_path", table_name="recording")
    with op.batch_alter_table("recording") as batch_op:
        batch_op.drop_column("path")
    with op.batch_alter_table("dataset") as batch_op:
        batch_op.drop_column("audio_dir")


def _get_legacy_dataset_roots(bind: sa.engine.Connection) -> dict[int, str]:
    """Collect local roots needed to reconstruct legacy dataset rows."""
    dataset = sa.table("dataset", sa.column("id", sa.Integer()))
    storage = sa.table(
        "dataset_storage",
        sa.column("dataset_id", sa.Integer()),
        sa.column("storage_type", sa.String()),
        sa.column("config", sa.JSON()),
    )
    query = sa.select(dataset.c.id, storage.c.config).outerjoin(
        storage,
        sa.and_(
            storage.c.dataset_id == dataset.c.id,
            storage.c.storage_type == "local",
        ),
    )
    roots: dict[int, str] = {}
    missing = []
    for dataset_id, config in bind.execute(query):
        root = config.get("base_dir") if isinstance(config, dict) else None
        if not isinstance(root, str) or not Path(root).is_absolute():
            missing.append(dataset_id)
            logger.error(
                "Dataset %s requires a local storage root before downgrade",
                dataset_id,
            )
            continue
        roots[dataset_id] = root
    if missing:
        raise ValueError(
            f"Cannot downgrade {len(missing)} datasets without local storage roots"
        )
    return roots


def _get_legacy_recording_paths(
    bind: sa.engine.Connection, roots: dict[int, str]
) -> dict[int, str]:
    """Reconstruct unambiguous absolute paths for the legacy recordings."""
    recording = sa.table("recording", sa.column("id", sa.Integer()))
    binding = sa.table(
        "dataset_recording",
        sa.column("dataset_id", sa.Integer()),
        sa.column("recording_id", sa.Integer()),
        sa.column("path", sa.String()),
    )
    query = (
        sa.select(recording.c.id, binding.c.dataset_id, binding.c.path)
        .outerjoin(binding, binding.c.recording_id == recording.c.id)
        .order_by(recording.c.id, binding.c.dataset_id)
    )
    paths: dict[int, str] = {}
    missing = []
    for recording_id, dataset_id, locator in bind.execute(query):
        if locator is None:
            missing.append(recording_id)
            logger.error(
                "Recording %s requires a dataset binding before downgrade",
                recording_id,
            )
            continue
        root = Path(roots[dataset_id])
        relative = Path(locator)
        if (
            relative.is_absolute()
            or not relative.parts
            or ".." in relative.parts
        ):
            raise ValueError(
                f"Recording {recording_id} has invalid locator {locator!r} "
                f"in dataset {dataset_id}; repair the binding before downgrade"
            )

        path = os.path.normpath(root / relative)
        previous = paths.setdefault(recording_id, path)
        if previous != path:
            raise ValueError(
                f"Recording {recording_id} has ambiguous legacy paths: "
                f"{previous!r} and {path!r}; select one location before downgrade"
            )
    if missing:
        raise ValueError(
            "Cannot downgrade recordings without dataset bindings"
        )

    owners: dict[str, int] = {}
    collision = False
    for recording_id, path in paths.items():
        other_id = owners.setdefault(path, recording_id)
        if other_id != recording_id:
            logger.error(
                "Recordings %s and %s share legacy path %r",
                other_id,
                recording_id,
                path,
            )
            collision = True
    if collision:
        raise ValueError(
            "Cannot downgrade recordings with duplicate legacy paths"
        )
    return paths


def _restore_legacy_columns(
    bind: sa.engine.Connection, roots: dict[int, str], paths: dict[int, str]
) -> None:
    """Restore and populate the legacy columns before enforcing constraints."""
    for name, column, values in (
        ("dataset", "audio_dir", roots),
        ("recording", "path", paths),
    ):
        op.add_column(name, sa.Column(column, sa.String(), nullable=True))
        if values:
            table = sa.table(
                name,
                sa.column("id", sa.Integer()),
                sa.column(column, sa.String()),
            )
            statement = (
                table.update()
                .where(table.c.id == sa.bindparam("row_id"))
                .values({column: sa.bindparam("legacy_value")})
            )
            bind.execute(
                statement,
                [
                    {"row_id": row_id, "legacy_value": value}
                    for row_id, value in values.items()
                ],
            )

    with op.batch_alter_table("dataset") as batch_op:
        batch_op.alter_column(
            "audio_dir", existing_type=sa.String(), nullable=False
        )
    with op.batch_alter_table("recording") as batch_op:
        batch_op.alter_column(
            "path", existing_type=sa.String(), nullable=False
        )
        batch_op.create_index("ix_recording_path", ["path"], unique=True)


def upgrade() -> None:
    """Move legacy audio locations into storage configuration and bindings."""
    bind = op.get_bind()
    with _migration_step("Resolve legacy dataset roots"):
        rows = get_dataset_rows(bind)
        base_dir = (
            get_whombat_base_dir()
            if any(not Path(audio_dir).is_absolute() for _, audio_dir in rows)
            else None
        )
        roots = _resolve_dataset_roots(rows, base_dir)

    with _migration_step("Backfill recording bindings"):
        backfill_recording_bindings(bind, roots, base_dir)

    with _migration_step("Create dataset storage"):
        _create_dataset_storage(roots)

    with _migration_step("Drop legacy audio location columns"):
        _drop_legacy_columns()

    logger.info("Dataset storage upgrade complete")


def downgrade() -> None:
    """Restore legacy audio locations from storage configuration and bindings."""
    bind = op.get_bind()
    with _migration_step("Validate legacy audio locations for downgrade"):
        roots = _get_legacy_dataset_roots(bind)
        paths = _get_legacy_recording_paths(bind, roots)
        logger.info(
            "Prepared legacy locations for %d datasets and %d recordings",
            len(roots),
            len(paths),
        )

    with _migration_step("Restore legacy audio location columns"):
        _restore_legacy_columns(bind, roots, paths)

    with _migration_step("Drop dataset storage"):
        op.drop_table("dataset_storage")

    logger.info("Dataset storage downgrade complete")
