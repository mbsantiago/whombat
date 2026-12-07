"""Promote the first user when an installation has no superuser.

Revision ID: d61f8420b7c1
Revises: 2579e911fbdb
Create Date: 2026-12-07

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from fastapi_users_db_sqlalchemy.generics import GUID

# revision identifiers, used by Alembic.
revision: str = "d61f8420b7c1"
down_revision: Union[str, None] = "2579e911fbdb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Promote the earliest active user, or leave inactive-only installs alone."""
    user = sa.table(
        "user",
        sa.column("id", GUID()),
        sa.column("created_on", sa.DateTime()),
        sa.column("is_superuser", sa.Boolean()),
        sa.column("is_active", sa.Boolean()),
    )
    connection = op.get_bind()
    existing_superuser = connection.execute(
        sa.select(user.c.id)
        .where(
            user.c.is_superuser.is_(True),
            user.c.is_active.is_(True),
        )
        .limit(1)
    ).first()
    if existing_superuser is not None:
        return

    first_active_user_id = connection.execute(
        sa.select(user.c.id)
        .where(user.c.is_active.is_(True))
        .order_by(user.c.created_on, user.c.id)
        .limit(1)
    ).scalar_one_or_none()
    if first_active_user_id is None:
        return

    connection.execute(
        sa.update(user)
        .where(user.c.id == first_active_user_id)
        .values(is_superuser=True)
    )


def downgrade() -> None:
    """Keep the role change because it cannot be safely reversed."""
