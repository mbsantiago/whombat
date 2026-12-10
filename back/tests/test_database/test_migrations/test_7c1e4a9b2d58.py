"""Upgrade tests for the annotation project recording source backfill."""

import logging
from uuid import uuid4

import pytest

NOW = "2024-01-01 00:00:00"


@pytest.fixture
def legacy_projects(alembic_runner, alembic_engine):
    """Create projects before recording sources were pinned.

    Recording 1 is bound in datasets 1 and 2, recording 2 only in dataset 2,
    and recording 3 has no binding. Project 1 uses all three recordings;
    project 2 uses recording 1.
    """
    alembic_runner.migrate_up_to("2d74b90e1fc3")
    with alembic_engine.begin() as conn:
        for dataset_id in (1, 2):
            conn.exec_driver_sql(
                "INSERT INTO dataset (id, uuid, name, created_on) "
                "VALUES (?, ?, ?, ?)",
                (dataset_id, str(uuid4()), f"dataset-{dataset_id}", NOW),
            )
        for recording_id in (1, 2, 3):
            conn.exec_driver_sql(
                "INSERT INTO recording (id, uuid, hash, duration, "
                "samplerate, channels, time_expansion, created_on) "
                "VALUES (?, ?, ?, 10, 8000, 1, 1, ?)",
                (recording_id, str(uuid4()), f"sha256:{recording_id}", NOW),
            )
            conn.exec_driver_sql(
                "INSERT INTO clip (id, uuid, recording_id, start_time, "
                "end_time, created_on) VALUES (?, ?, ?, 0, 1, ?)",
                (recording_id, str(uuid4()), recording_id, NOW),
            )
        for dataset_id, recording_id in ((1, 1), (2, 1), (2, 2)):
            conn.exec_driver_sql(
                "INSERT INTO dataset_recording (dataset_id, recording_id, "
                "path, created_on) VALUES (?, ?, ?, ?)",
                (dataset_id, recording_id, f"r{recording_id}.wav", NOW),
            )
        for project_id in (1, 2):
            conn.exec_driver_sql(
                "INSERT INTO annotation_project (id, uuid, name, "
                "description, created_on) VALUES (?, ?, ?, '', ?)",
                (project_id, str(uuid4()), f"project-{project_id}", NOW),
            )
        for project_id, clip_id in ((1, 1), (1, 2), (1, 3), (2, 1)):
            conn.exec_driver_sql(
                "INSERT INTO annotation_task (annotation_project_id, "
                "clip_id, uuid, created_on) VALUES (?, ?, ?, ?)",
                (project_id, clip_id, str(uuid4()), NOW),
            )
    return alembic_engine


def _sources(engine):
    with engine.connect() as conn:
        return conn.exec_driver_sql(
            "SELECT annotation_project_id, recording_id, dataset_id "
            "FROM annotation_project_recording_source "
            "ORDER BY annotation_project_id, recording_id"
        ).all()


def test_upgrade_pins_the_lowest_dataset_and_keeps_existing_work(
    alembic_runner, legacy_projects, caplog
):
    with caplog.at_level(logging.INFO):
        alembic_runner.migrate_up_one()

    assert [tuple(row) for row in _sources(legacy_projects)] == [
        (1, 1, 1),
        (1, 2, 2),
        (2, 1, 1),
    ]
    with legacy_projects.connect() as conn:
        tasks = conn.exec_driver_sql(
            "SELECT COUNT(*) FROM annotation_task"
        ).scalar()
    assert tasks == 4


def test_upgrade_reports_inferred_choices_and_missing_bindings(
    alembic_runner, legacy_projects, caplog
):
    with caplog.at_level(logging.INFO):
        alembic_runner.migrate_up_one()

    messages = [record.getMessage() for record in caplog.records]
    assert any(
        "project 1 uses recording 1" in m and "pinned dataset 1" in m
        for m in messages
    )
    assert any(
        "project 1 uses recording 3" in m and "no dataset binding" in m
        for m in messages
    )
    assert any(
        "pinned 3, inferred among several bindings 2" in m for m in messages
    )


def test_downgrade_removes_recording_sources(alembic_runner, legacy_projects):
    alembic_runner.migrate_up_one()
    alembic_runner.migrate_down_one()

    with legacy_projects.connect() as conn:
        tables = conn.exec_driver_sql(
            "SELECT name FROM sqlite_master "
            "WHERE name = 'annotation_project_recording_source'"
        ).all()
    assert tables == []
