"""Add encrypted dataset storage secrets.

Revision ID: 2d74b90e1fc3
Revises: d61f8420b7c1
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "2d74b90e1fc3"
down_revision: Union[str, None] = "d61f8420b7c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "dataset_storage", sa.Column("secrets", sa.Text(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("dataset_storage", "secrets")
