"""Add dataset storage and backfill local configs.

Revision ID: 2579e911fbdb
Revises: a8a44e0eea11
Create Date: 2026-07-09 11:15:01.533549

"""

import logging
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

logger = logging.getLogger(__name__)

# revision identifiers, used by Alembic.
revision: str = "2579e911fbdb"
down_revision: Union[str, None] = "a8a44e0eea11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "dataset_storage",
        sa.Column("dataset_id", sa.Integer(), nullable=False),
        sa.Column(
            "storage_type", sa.String(), nullable=False, server_default="local"
        ),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["dataset_id"], ["dataset.id"]),
        sa.PrimaryKeyConstraint("dataset_id"),
    )

    op.execute(
        sa.text(
            """
            INSERT INTO dataset_storage (dataset_id, storage_type, config)
            SELECT id, 'local', json_object('base_path', audio_dir)
            FROM dataset
            """
        )
    )

    bind = op.get_bind()
    orphan_rows = bind.execute(
        sa.text(
            """
            SELECT r.id, r.uuid, r.hash, r.path
            FROM recording AS r
            LEFT JOIN dataset_recording AS dr
                ON dr.recording_id = r.id
            WHERE dr.recording_id IS NULL
            """
        )
    ).fetchall()

    if orphan_rows:
        logger.warning(
            "Deleting %s orphan recording rows during dataset storage backfill migration.",
            len(orphan_rows),
        )
        for orphan_id, orphan_uuid, orphan_hash, orphan_path in orphan_rows:
            logger.warning(
                "Deleting orphan recording during dataset storage backfill migration: id=%s uuid=%s hash=%s path=%s",
                orphan_id,
                orphan_uuid,
                orphan_hash,
                orphan_path,
            )
        bind.execute(
            sa.text(
                """
                DELETE FROM recording
                WHERE id IN (
                    SELECT r.id
                    FROM recording AS r
                    LEFT JOIN dataset_recording AS dr
                        ON dr.recording_id = r.id
                    WHERE dr.recording_id IS NULL
                )
                """
            )
        )


def downgrade() -> None:
    op.drop_table("dataset_storage")
