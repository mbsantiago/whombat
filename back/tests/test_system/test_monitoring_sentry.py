"""Test suite for optional Sentry monitoring."""

import logging
from typing import Any

import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from sentry_sdk.transport import Transport

from whombat.system import create_app
from whombat.system.monitoring import local, sentry
from whombat.system.settings import Settings, get_settings

DSN = "https://public@sentry.invalid/1"

# Values that identify users or their data. None of them may reach Sentry.
PRIVATE_USERNAME = "private-username"
PRIVATE_HEADER = "private-header-value"
PRIVATE_COOKIE = "private-cookie-value"
PRIVATE_QUERY = "private-query-value"
PRIVATE_VALUES = [
    PRIVATE_USERNAME,
    PRIVATE_HEADER,
    PRIVATE_COOKIE,
    PRIVATE_QUERY,
]


class CapturingTransport(Transport):
    def __init__(self, options: dict[str, Any] | None = None):
        super().__init__(options)
        self.events: list[dict[str, Any]] = []
        self.spans: list[dict[str, Any]] = []

    def capture_envelope(self, envelope) -> None:
        for item in envelope.items:
            kind = item.headers.get("type")
            if kind == "event":
                self.events.append(item.payload.json)
            if kind == "span":
                self.spans.extend(item.payload.json["items"])

    @property
    def payloads(self) -> str:
        return str(self.events) + str(self.spans)


@pytest.fixture
def transport(monkeypatch: pytest.MonkeyPatch):
    transport = CapturingTransport()
    original = sentry_sdk.init
    monkeypatch.setattr(
        sentry_sdk,
        "init",
        lambda **kwargs: original(**kwargs, transport=transport),
    )
    yield transport
    sentry_sdk.get_client().close()


def sentry_settings(settings: Settings, **update: Any) -> Settings:
    return settings.model_copy(update={"sentry_dsn": DSN, **update})


def post_private_login(client: TestClient):
    return client.post(
        f"/api/v1/auth/login?q={PRIVATE_QUERY}",
        data={"username": PRIVATE_USERNAME, "password": "password"},
        headers={"X-Private-Note": PRIVATE_HEADER},
        cookies={"private": PRIVATE_COOKIE},
    )


def test_sentry_is_disabled_without_dsn(test_settings: Settings):
    assert test_settings.sentry_dsn is None
    assert sentry.init_sentry(test_settings) is False
    assert not sentry_sdk.get_client().is_active()


def test_unhandled_errors_are_reported_when_dsn_is_set(
    test_settings: Settings, transport: CapturingTransport
):
    settings = sentry_settings(test_settings, sentry_environment="staging")
    app = create_app(settings)

    def broken_settings():
        raise RuntimeError("boom")

    # Any endpoint that needs the settings now fails with an unhandled error.
    app.dependency_overrides[get_settings] = broken_settings

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/api/v1/tags/").status_code == 500

    sentry_sdk.flush()
    (event,) = transport.events
    assert event["exception"]["values"][0]["type"] == "RuntimeError"
    assert event["environment"] == "staging"
    assert event["release"].startswith("whombat@")


def test_error_events_do_not_include_request_data(
    test_settings: Settings, transport: CapturingTransport
):
    settings = sentry_settings(test_settings)
    app = create_app(settings)

    def broken_settings():
        raise RuntimeError("boom")

    app.dependency_overrides[get_settings] = broken_settings

    with TestClient(app, raise_server_exceptions=False) as client:
        assert post_private_login(client).status_code == 500

    sentry_sdk.flush()
    assert transport.events
    for value in PRIVATE_VALUES:
        assert value not in transport.payloads


def test_traces_include_queries_without_private_data(
    test_settings: Settings, transport: CapturingTransport
):
    settings = sentry_settings(test_settings, sentry_traces_sample_rate=1.0)
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        post_private_login(client)

    sentry_sdk.flush()
    queries = [
        span["attributes"]["db.query.text"]["value"]
        for span in transport.spans
        if "db.query.text" in span["attributes"]
    ]
    assert any("FROM user" in query for query in queries)
    for value in PRIVATE_VALUES:
        assert value not in transport.payloads


def test_local_query_monitoring_logs_are_not_sent_to_sentry(
    test_settings: Settings, transport: CapturingTransport
):
    assert sentry.init_sentry(sentry_settings(test_settings))

    monitoring_logger = logging.getLogger(local.LOGGER_NAME)
    monitoring_logger.warning("Slow query: SELECT private_column FROM t")
    monitoring_logger.error("Query failed: SELECT private_column FROM t")
    sentry_sdk.capture_exception(RuntimeError("boom"))

    sentry_sdk.flush()
    (event,) = transport.events
    assert "private_column" not in str(event)


def test_error_logs_are_reported_as_events(
    test_settings: Settings, transport: CapturingTransport
):
    assert sentry.init_sentry(sentry_settings(test_settings))

    logging.getLogger("whombat.test").error("Something failed")

    sentry_sdk.flush()
    (event,) = transport.events
    assert event["logentry"]["message"] == "Something failed"


def test_info_and_warning_logs_are_kept_as_breadcrumbs(
    test_settings: Settings, transport: CapturingTransport
):
    assert sentry.init_sentry(sentry_settings(test_settings))

    logging.getLogger("whombat.test").debug("not recorded")
    logging.getLogger("whombat.test").info("first step")
    logging.getLogger("whombat.test").warning("second step")
    sentry_sdk.capture_exception(RuntimeError("boom"))

    sentry_sdk.flush()
    (event,) = transport.events
    messages = [
        crumb.get("message") for crumb in event["breadcrumbs"]["values"]
    ]
    assert "first step" in messages
    assert "second step" in messages
    assert "not recorded" not in messages


def test_sample_rate_must_be_a_fraction():
    with pytest.raises(ValueError):
        Settings(sentry_traces_sample_rate=2)
