"""Regression tests for S3 object and prefix probes."""

import pytest
from botocore.exceptions import ClientError

from whombat.core.storages.exceptions import StorageUnavailableError
from whombat.core.storages.s3 import S3DatasetStorage

pytestmark = pytest.mark.usefixtures("s3_client_timeouts")


class ProbeFileSystem:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []
        self.find_calls: list[str] = []
        self.list_result: object = {"Contents": [{"Key": "surveys/call.wav"}]}

    def call_s3(self, method: str, **kwargs: object) -> object:
        self.calls.append((method, kwargs))
        if isinstance(self.list_result, Exception):
            raise self.list_result
        return self.list_result

    def find(self, path: str) -> list[str]:
        self.find_calls.append(path)
        raise AssertionError("A probe must not recursively enumerate objects")


def make_storage(
    monkeypatch: pytest.MonkeyPatch, filesystem: ProbeFileSystem
) -> S3DatasetStorage:
    monkeypatch.setattr(
        S3DatasetStorage,
        "_build_filesystem",
        staticmethod(lambda _config, _secrets: filesystem),
    )
    return S3DatasetStorage(
        {
            "storage_type": "s3",
            "schema_version": 1,
            "bucket": "bird-audio",
            "prefix": "surveys",
        }
    )


def test_has_locator_uses_exact_key_prefix_and_matches_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filesystem = ProbeFileSystem()
    storage = make_storage(monkeypatch, filesystem)

    assert storage.has_locator("call.wav") is True
    assert filesystem.calls == [
        (
            "list_objects_v2",
            {
                "Bucket": "bird-audio",
                "Prefix": "surveys/call.wav",
                "MaxKeys": 1,
            },
        )
    ]
    assert filesystem.find_calls == []


def test_has_locator_returns_false_without_listing_missing_locator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filesystem = ProbeFileSystem()
    filesystem.list_result = {"Contents": []}
    storage = make_storage(monkeypatch, filesystem)

    assert storage.has_locator("nested/call.wav") is False
    assert filesystem.calls == [
        (
            "list_objects_v2",
            {
                "Bucket": "bird-audio",
                "Prefix": "surveys/nested/call.wav",
                "MaxKeys": 1,
            },
        )
    ]


def test_has_locator_reports_missing_bucket_from_list_cause(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filesystem = ProbeFileSystem()
    missing_bucket = FileNotFoundError("Not Found")
    missing_bucket.__cause__ = ClientError(
        {"Error": {"Code": "NoSuchBucket", "Message": "missing"}},
        "ListObjectsV2",
    )
    filesystem.list_result = missing_bucket
    storage = make_storage(monkeypatch, filesystem)

    with pytest.raises(StorageUnavailableError):
        storage.has_locator("call.wav")

    assert [method for method, _ in filesystem.calls] == ["list_objects_v2"]


def test_has_locator_rejects_matching_prefix_with_descendants(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filesystem = ProbeFileSystem()
    filesystem.list_result = {"Contents": [{"Key": "surveys/call.wav/part"}]}
    storage = make_storage(monkeypatch, filesystem)

    assert storage.has_locator("call.wav") is False
    assert [method for method, _ in filesystem.calls] == ["list_objects_v2"]


def test_status_uses_one_prefix_scoped_list_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filesystem = ProbeFileSystem()
    storage = make_storage(monkeypatch, filesystem)

    status = storage.check_status()

    assert status.healthy is True
    assert filesystem.calls == [
        (
            "list_objects_v2",
            {"Bucket": "bird-audio", "Prefix": "surveys/", "MaxKeys": 1},
        )
    ]
    assert filesystem.find_calls == []
