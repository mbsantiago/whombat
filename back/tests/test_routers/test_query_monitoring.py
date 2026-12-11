"""Test suite for opt-in database query monitoring."""

import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient

from whombat.system import create_app
from whombat.system.monitoring import local
from whombat.system.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def reset_stats():
    local.reset_query_stats()
    yield
    local.reset_query_stats()


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"query_monitoring": True})


@pytest.fixture
def client(settings: Settings):
    """Build a dedicated app: query monitoring is wired in at build time."""
    with make_client(settings) as client:
        yield client


def get_tags(client: TestClient, cookies: dict[str, str]):
    response = client.get("/api/v1/tags/", cookies=cookies)
    assert response.status_code == 200


def make_client(settings: Settings, **kwargs) -> TestClient:
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app, **kwargs)


def try_login(client: TestClient):
    # Unknown user: still queries the database, and needs no fixtures.
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "nobody", "password": "password"},
    )
    assert response.status_code == 400


def test_request_logs_query_count_and_timing(
    client: TestClient,
    cookies: dict[str, str],
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.INFO)
    caplog.clear()

    get_tags(client, cookies)

    summaries = [
        record.getMessage()
        for record in caplog.records
        if "queries in" in record.getMessage()
    ]
    assert len(summaries) == 1
    assert "GET /api/v1/tags/ -> 200" in summaries[0]


def test_repeated_statements_are_reported(
    client: TestClient,
    cookies: dict[str, str],
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
):
    # Every statement counts as repeated at a threshold of one.
    settings.query_monitoring_repeat_threshold = 1
    caplog.set_level(logging.INFO)
    caplog.clear()

    get_tags(client, cookies)

    assert any("Query run" in record.getMessage() for record in caplog.records)


def test_slow_queries_are_reported(
    client: TestClient,
    cookies: dict[str, str],
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
):
    settings.query_monitoring_slow_ms = 0
    caplog.set_level(logging.INFO)
    caplog.clear()

    get_tags(client, cookies)

    assert any(
        "Slow query" in record.getMessage() for record in caplog.records
    )


def test_query_parameters_are_never_logged(
    client: TestClient,
    cookies: dict[str, str],
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
):
    settings.query_monitoring_slow_ms = 0
    settings.query_monitoring_repeat_threshold = 1
    caplog.set_level(logging.DEBUG)
    caplog.clear()

    get_tags(client, cookies)

    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "queries in" in logged
    # The session token is sent to the database as a query parameter.
    (token,) = cookies.values()
    assert token not in logged


def test_totals_are_logged_on_shutdown(
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
):
    caplog.set_level(logging.INFO)

    with make_client(settings) as client:
        try_login(client)
        caplog.clear()

    messages = [record.getMessage() for record in caplog.records]
    assert "Most used database queries:" in messages
    assert "Slowest database queries:" in messages


def test_monitoring_is_off_by_default(
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
):
    settings = settings.model_copy(update={"query_monitoring": False})
    caplog.set_level(logging.DEBUG)

    with make_client(settings) as client:
        try_login(client)

    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "queries in" not in logged
    assert "Most used database queries" not in logged


def test_failed_queries_are_reported(
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
):
    settings.query_monitoring_slow_ms = 0
    caplog.set_level(logging.INFO)

    with make_client(settings, raise_server_exceptions=False) as client:
        with sqlite3.connect(settings.db_name) as database:
            database.execute('DROP TABLE "user"')

        caplog.clear()
        response = client.post(
            "/api/v1/auth/login",
            data={"username": "nobody", "password": "password"},
        )
        assert response.status_code == 500

    messages = [record.getMessage() for record in caplog.records]
    assert any(
        "Slow query" in message and "FROM user" in message
        for message in messages
    )
