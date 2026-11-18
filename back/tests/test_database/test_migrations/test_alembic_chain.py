"""Alembic revision-chain checks."""

from pytest_alembic import tests as pytest_alembic_tests


def test_single_head_revision(alembic_runner):
    pytest_alembic_tests.test_single_head_revision(alembic_runner)


def test_upgrade(alembic_runner):
    pytest_alembic_tests.test_upgrade(alembic_runner)
