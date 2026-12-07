"""Upgrade tests for the first-user superuser backfill."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection


@pytest.fixture
def existing_users(alembic_runner, alembic_engine):
    """Prepare the database at the revision before the backfill."""
    alembic_runner.migrate_up_to("2579e911fbdb")
    return alembic_engine


def insert_user(
    connection: Connection,
    *,
    username: str,
    created_on: datetime,
    is_active: bool = True,
    is_superuser: bool = False,
) -> str:
    """Insert a legacy account and return its ID."""
    user_id = str(uuid4())
    connection.exec_driver_sql(
        'INSERT INTO "user" '
        "(email, hashed_password, username, id, name, is_active, "
        "is_superuser, is_verified, created_on) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            f"{username}@example.org",
            "hashed-password",
            username,
            user_id,
            username,
            is_active,
            is_superuser,
            False,
            created_on.isoformat(),
        ),
    )
    return user_id


def test_upgrade_promotes_and_activates_earliest_user_when_no_admin_exists(
    alembic_runner, existing_users
):
    first_created = datetime(2024, 1, 1, tzinfo=timezone.utc)
    second_created = datetime(2024, 1, 2, tzinfo=timezone.utc)
    with existing_users.begin() as connection:
        insert_user(
            connection,
            username="first",
            created_on=first_created,
            is_active=False,
        )
        insert_user(
            connection,
            username="second",
            created_on=second_created,
        )

    alembic_runner.migrate_up_one()

    with existing_users.connect() as connection:
        users = connection.exec_driver_sql(
            'SELECT username, is_active, is_superuser FROM "user" '
            "ORDER BY username"
        ).all()

    assert users == [("first", 1, 1), ("second", 1, 0)]


def test_upgrade_preserves_existing_superuser(alembic_runner, existing_users):
    first_created = datetime(2024, 1, 1, tzinfo=timezone.utc)
    second_created = datetime(2024, 1, 2, tzinfo=timezone.utc)
    with existing_users.begin() as connection:
        insert_user(
            connection,
            username="first",
            created_on=first_created,
        )
        insert_user(
            connection,
            username="admin",
            created_on=second_created,
            is_superuser=True,
        )

    alembic_runner.migrate_up_one()

    with existing_users.connect() as connection:
        users = connection.exec_driver_sql(
            'SELECT username, is_superuser FROM "user" ORDER BY username'
        ).all()

    assert users == [("admin", 1), ("first", 0)]


def test_upgrade_promotes_first_user_when_existing_admin_is_inactive(
    alembic_runner, existing_users
):
    first_created = datetime(2024, 1, 1, tzinfo=timezone.utc)
    second_created = datetime(2024, 1, 2, tzinfo=timezone.utc)
    third_created = datetime(2024, 1, 3, tzinfo=timezone.utc)
    with existing_users.begin() as connection:
        insert_user(
            connection,
            username="first_user",
            created_on=first_created,
            is_active=False,
        )
        insert_user(
            connection,
            username="inactive_admin",
            created_on=second_created,
            is_active=False,
            is_superuser=True,
        )
        insert_user(
            connection,
            username="active_user",
            created_on=third_created,
        )

    alembic_runner.migrate_up_one()

    with existing_users.connect() as connection:
        users = connection.exec_driver_sql(
            'SELECT username, is_active, is_superuser FROM "user" '
            "ORDER BY username"
        ).all()

    assert users == [
        ("active_user", 1, 0),
        ("first_user", 1, 1),
        ("inactive_admin", 0, 1),
    ]


def test_upgrade_activates_earliest_user_when_all_users_are_inactive(
    alembic_runner, existing_users
):
    with existing_users.begin() as connection:
        insert_user(
            connection,
            username="inactive_user",
            created_on=datetime(2024, 1, 1, tzinfo=timezone.utc),
            is_active=False,
        )

    alembic_runner.migrate_up_one()

    with existing_users.connect() as connection:
        user = connection.exec_driver_sql(
            'SELECT is_active, is_superuser FROM "user"'
        ).one()

    assert user == (1, 1)


def test_upgrade_handles_database_without_users(
    alembic_runner, existing_users
):
    alembic_runner.migrate_up_one()

    with existing_users.connect() as connection:
        user_count = connection.exec_driver_sql(
            'SELECT COUNT(*) FROM "user"'
        ).scalar_one()

    assert user_count == 0
