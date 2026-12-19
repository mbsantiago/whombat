"""Preserve verified AOEF recording identities.

Revision ID: 4de32ec7a981
Revises: 2d74b90e1fc3
"""

import sqlalchemy as sa
from alembic import op
from fastapi_users_db_sqlalchemy.generics import GUID

revision = "4de32ec7a981"
down_revision = "2d74b90e1fc3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dataset_recording_source",
        sa.Column("dataset_id", sa.Integer(), nullable=False),
        sa.Column("source_uuid", GUID(), nullable=False),
        sa.Column("recording_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_on",
            sa.DateTime().with_variant(
                sa.TIMESTAMP(timezone=True), "postgresql"
            ),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("dataset_id", "source_uuid"),
        sa.ForeignKeyConstraint(
            ["dataset_id", "recording_id"],
            ["dataset_recording.dataset_id", "dataset_recording.recording_id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_dataset_recording_source_source_uuid",
        "dataset_recording_source",
        ["source_uuid"],
    )


def downgrade() -> None:
    op.drop_table("dataset_recording_source")
