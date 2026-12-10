"""Pin annotation project recording sources.

Each annotation project records one dataset binding per recording it uses.
Existing projects are backfilled with the lowest dataset ID that binds the
recording. Inferred choices and recordings without bindings are written to the
migration log; projects keep their tasks and annotations either way.

Revision ID: 7c1e4a9b2d58
Revises: 2d74b90e1fc3
"""

import datetime
import logging
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "7c1e4a9b2d58"
down_revision: Union[str, None] = "2d74b90e1fc3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger(__name__)

TABLE = "annotation_project_recording_source"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("annotation_project_id", sa.Integer(), nullable=False),
        sa.Column("recording_id", sa.Integer(), nullable=False),
        sa.Column("dataset_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_on",
            sa.DateTime().with_variant(
                sa.TIMESTAMP(timezone=True), "postgresql"
            ),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["annotation_project_id"],
            ["annotation_project.id"],
            name="fk_annotation_project_recording_source_annotation_project_id_annotation_project",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["dataset_id", "recording_id"],
            ["dataset_recording.dataset_id", "dataset_recording.recording_id"],
            name="fk_annotation_project_recording_source_dataset_recording",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "annotation_project_id",
            "recording_id",
            name="pk_annotation_project_recording_source",
        ),
    )
    _backfill(op.get_bind())


def _backfill(connection: sa.Connection) -> None:
    """Pin the lowest-numbered binding for each recording in use."""
    used = connection.execute(
        sa.text(
            "SELECT DISTINCT task.annotation_project_id, clip.recording_id "
            "FROM annotation_task AS task "
            "JOIN clip ON clip.id = task.clip_id "
            "ORDER BY task.annotation_project_id, clip.recording_id"
        )
    ).all()
    bindings: dict[int, list[int]] = {}
    for dataset_id, recording_id in connection.execute(
        sa.text(
            "SELECT dataset_id, recording_id FROM dataset_recording "
            "ORDER BY dataset_id"
        )
    ):
        bindings.setdefault(recording_id, []).append(dataset_id)

    now = datetime.datetime.now(datetime.timezone.utc)
    rows = []
    missing = 0
    inferred = 0
    for project_id, recording_id in used:
        options = bindings.get(recording_id)
        if not options:
            missing += 1
            logger.warning(
                "Annotation project %d uses recording %d, which has no "
                "dataset binding; its source was left unset",
                project_id,
                recording_id,
            )
            continue
        if len(options) > 1:
            inferred += 1
            logger.warning(
                "Annotation project %d uses recording %d, bound in datasets "
                "%s; pinned dataset %d (lowest ID)",
                project_id,
                recording_id,
                options,
                options[0],
            )
        rows.append(
            {
                "annotation_project_id": project_id,
                "recording_id": recording_id,
                "dataset_id": options[0],
                "created_on": now,
            }
        )

    if rows:
        connection.execute(
            sa.text(
                f"INSERT INTO {TABLE} (annotation_project_id, recording_id, "
                "dataset_id, created_on) VALUES (:annotation_project_id, "
                ":recording_id, :dataset_id, :created_on)"
            ),
            rows,
        )

    logger.info(
        "Recording source backfill: pinned %d, inferred among several "
        "bindings %d, missing bindings %d",
        len(rows),
        inferred,
        missing,
    )


def downgrade() -> None:
    op.drop_table(TABLE)
