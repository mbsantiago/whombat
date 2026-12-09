"""Test suite for optional Sentry monitoring."""

from typing import Any

import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from sentry_sdk.transport import Transport

from whombat.system import create_app
from whombat.system.monitoring import sentry
from whombat.system.settings import Settings, get_settings

DSN = "https://public@sentry.invalid/1"


class CapturingTransport(Transport):
    def __init__(self, options: dict[str, Any] | None = None):
        super().__init__(options)
        self.events: list[dict[str, Any]] = []
        self.transactions: list[dict[str, Any]] = []

    def capture_envelope(self, envelope) -> None:
        for item in envelope.items:
            if item.headers.get("type") == "event":
                self.events.append(item.payload.json)
            if item.headers.get("type") == "transaction":
                self.transactions.append(item.payload.json)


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


def test_sentry_is_disabled_without_dsn(test_settings: Settings):
    assert test_settings.sentry_dsn is None
    assert sentry.init_sentry(test_settings) is False
    assert not sentry_sdk.get_client().is_active()


def test_unhandled_errors_are_reported_when_dsn_is_set(
    test_settings: Settings, transport: CapturingTransport
):
    settings = test_settings.model_copy(
        update={"sentry_dsn": DSN, "sentry_environment": "production"}
    )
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
    assert event["environment"] == "production"
    assert event["release"].startswith("whombat@")


def test_sample_rate_must_be_a_fraction():
    with pytest.raises(ValueError):
        Settings(sentry_traces_sample_rate=2)


def test_traces_include_queries_without_parameter_values(
    test_settings: Settings, transport: CapturingTransport
):
    secret = "very-secret-username"
    settings = test_settings.model_copy(
        update={"sentry_dsn": DSN, "sentry_traces_sample_rate": 1.0}
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/login",
            data={"username": secret, "password": "password"},
        )

    sentry_sdk.flush()
    spans = [
        span
        for transaction in transport.transactions
        for span in transaction.get("spans", [])
        if span.get("op") == "db"
    ]
    assert any("FROM user" in span["description"] for span in spans)
    assert secret not in str(transport.transactions)
