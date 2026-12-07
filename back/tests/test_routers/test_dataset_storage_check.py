"""Tests for storage connection checks exposed by the REST API."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from whombat.core.storages import StorageStatus
from whombat.core.storages.s3 import S3DatasetStorage

S3_CONFIG = {
    "storage_type": "s3",
    "schema_version": 1,
    "bucket": "bird-audio",
}


class FakeStorage:
    def __init__(self, healthy: bool) -> None:
        self.healthy = healthy

    def check_status(self) -> StorageStatus:
        return StorageStatus(healthy=self.healthy)


def test_connection_check_reports_success_without_echoing_credentials(
    client: TestClient,
    cookies: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    credential = "connection-check-secret"
    captured: dict[str, Any] = {}

    def build_storage(
        config: Mapping[str, object],
        secrets: Mapping[str, object] | None = None,
    ) -> FakeStorage:
        captured["config"] = config
        captured["secrets"] = secrets
        return FakeStorage(healthy=True)

    monkeypatch.setattr("whombat.routes.datasets.build_storage", build_storage)
    response = client.post(
        "/api/v1/datasets/storage/check/",
        json={
            "config": S3_CONFIG,
            "secrets": {
                "access_key_id": "connection-check-key",
                "secret_access_key": credential,
            },
        },
        cookies=cookies,
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"healthy": True}
    assert credential not in response.text
    assert captured["config"]["bucket"] == S3_CONFIG["bucket"]
    assert (
        captured["secrets"]["secret_access_key"].get_secret_value()
        == credential
    )


def test_connection_check_uses_ambient_credentials(
    client: TestClient,
    cookies: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class AmbientFilesystem:
        def call_s3(self, method: str, **kwargs: object) -> dict[str, object]:
            assert method == "list_objects_v2"
            assert kwargs["Bucket"] == S3_CONFIG["bucket"]
            return {"Contents": []}

    filesystem = AmbientFilesystem()
    monkeypatch.setattr(
        S3DatasetStorage,
        "_build_filesystem",
        staticmethod(lambda _config, _secrets: filesystem),
    )

    response = client.post(
        "/api/v1/datasets/storage/check/",
        json={"config": S3_CONFIG, "secrets": None},
        cookies=cookies,
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"healthy": True}


def test_connection_check_reports_unhealthy_storage(
    client: TestClient,
    cookies: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "whombat.routes.datasets.build_storage",
        lambda config, secrets=None: FakeStorage(healthy=False),
    )

    response = client.post(
        "/api/v1/datasets/storage/check/",
        json={"config": S3_CONFIG, "secrets": None},
        cookies=cookies,
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"healthy": False}


def test_connection_check_reports_local_read_access(
    client: TestClient,
    cookies: dict[str, str],
    tmp_path: Path,
) -> None:
    response = client.post(
        "/api/v1/datasets/storage/check/",
        json={
            "config": {
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": str(tmp_path),
            },
            "secrets": None,
        },
        cookies=cookies,
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"healthy": True}


def test_connection_check_reports_unavailable_local_directory(
    client: TestClient,
    cookies: dict[str, str],
    tmp_path: Path,
) -> None:
    response = client.post(
        "/api/v1/datasets/storage/check/",
        json={
            "config": {
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": str(tmp_path / "missing"),
            },
            "secrets": None,
        },
        cookies=cookies,
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"healthy": False}
