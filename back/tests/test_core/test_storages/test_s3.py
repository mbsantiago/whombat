"""Focused tests for S3 storage validation and error translation."""

import pytest
from pydantic import ValidationError

from whombat.core.storages import build_storage
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    StorageConfigurationError,
    StoragePermissionError,
)
from whombat.core.storages.s3 import (
    S3DatasetStorage,
    S3DatasetStorageConfig,
    S3DatasetStorageSecrets,
)

pytestmark = pytest.mark.usefixtures("s3_client_timeouts")


class FakeS3FileSystem:
    """Filesystem double for deterministic error and scope checks."""

    def __init__(self) -> None:
        self.failure: Exception | None = None

    def find(self, path: str) -> list[str]:
        if self.failure is not None:
            raise self.failure
        return []

    def exists(self, path: str) -> bool:
        if self.failure is not None:
            raise self.failure
        return False

    def call_s3(self, method: str, **_kwargs: object) -> dict[str, object]:
        if self.failure is not None:
            raise self.failure
        if method == "head_object":
            raise FileNotFoundError("object not found")
        return {"Contents": []}


@pytest.fixture
def fake_filesystem(monkeypatch: pytest.MonkeyPatch) -> FakeS3FileSystem:
    filesystem = FakeS3FileSystem()
    monkeypatch.setattr(
        S3DatasetStorage,
        "_build_filesystem",
        staticmethod(lambda _config, _secrets: filesystem),
    )
    return filesystem


@pytest.mark.parametrize(
    "locator",
    [
        "../outside.wav",
        "/absolute.wav",
        "s3://bucket/a.wav",
        "a//b.wav",
        "a\\b.wav",
    ],
)
def test_s3_rejects_invalid_locators(
    fake_filesystem: FakeS3FileSystem, locator: str
) -> None:
    storage = S3DatasetStorage(
        {"storage_type": "s3", "schema_version": 1, "bucket": "bird-audio"}
    )

    with pytest.raises(InvalidLocatorError):
        storage.normalize_locator(locator)


def test_s3_missing_prefix_uses_only_prefix_scoped_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = "bird-audio/surveys"

    class PrefixOnlyFileSystem(FakeS3FileSystem):
        def __init__(self) -> None:
            super().__init__()
            self.find_calls: list[str] = []

        def find(self, path: str) -> list[str]:
            self.find_calls.append(path)
            assert path == root
            raise FileNotFoundError(path)

        def exists(self, path: str) -> bool:
            assert path.startswith(f"{root}/")
            return False

        def call_s3(self, method: str, **kwargs: object) -> dict[str, object]:
            assert method == "list_objects_v2"
            assert kwargs["Bucket"] == "bird-audio"
            assert kwargs["MaxKeys"] == 1
            assert kwargs["Prefix"] in {
                "surveys/missing.wav",
                "surveys/",
            }
            return {"Contents": []}

    filesystem = PrefixOnlyFileSystem()
    monkeypatch.setattr(
        S3DatasetStorage,
        "_build_filesystem",
        staticmethod(lambda _config, _secrets: filesystem),
    )
    storage = S3DatasetStorage(
        {
            "storage_type": "s3",
            "schema_version": 1,
            "bucket": "bird-audio",
            "prefix": "surveys",
        }
    )

    assert storage.has_locator("missing.wav") is False
    assert storage.list_locators() == []
    filesystem.find_calls.clear()

    assert storage.check_status().healthy is True
    assert filesystem.find_calls == []


def test_s3_has_locator_reports_permission_errors(
    fake_filesystem: FakeS3FileSystem,
) -> None:
    storage = S3DatasetStorage(
        {"storage_type": "s3", "schema_version": 1, "bucket": "bird-audio"}
    )
    fake_filesystem.failure = PermissionError("denied")

    with pytest.raises(StoragePermissionError):
        storage.has_locator("audio.wav")


def test_s3_check_status_reports_permission_errors(
    fake_filesystem: FakeS3FileSystem,
) -> None:
    storage = S3DatasetStorage(
        {"storage_type": "s3", "schema_version": 1, "bucket": "bird-audio"}
    )
    fake_filesystem.failure = PermissionError("denied")

    status = storage.check_status()

    assert isinstance(status.error, StoragePermissionError)


def test_s3_open_recording_reports_preflight_permission_errors(
    fake_filesystem: FakeS3FileSystem,
) -> None:
    storage = S3DatasetStorage(
        {"storage_type": "s3", "schema_version": 1, "bucket": "bird-audio"}
    )
    fake_filesystem.failure = PermissionError("denied")

    with pytest.raises(StoragePermissionError):
        storage.open_recording("audio.wav")


def test_s3_profile_and_explicit_credentials_conflict() -> None:
    with pytest.raises(StorageConfigurationError):
        S3DatasetStorage(
            {
                "storage_type": "s3",
                "schema_version": 1,
                "bucket": "bird-audio",
            },
            {
                "profile": "research",
                "access_key_id": "access-key",
                "secret_access_key": "secret-key",
            },
        )


@pytest.mark.parametrize(
    "value",
    [
        pytest.param({}, id="missing-credentials"),
        pytest.param({"access_key_id": "access-key"}, id="partial-key-pair"),
    ],
)
def test_s3_secrets_reject_incomplete_credentials(
    value: dict[str, str],
) -> None:
    with pytest.raises(ValidationError):
        S3DatasetStorageSecrets.model_validate(value)


def test_s3_explicit_credentials_reject_pasted_values() -> None:
    with pytest.raises(ValidationError):
        S3DatasetStorageSecrets.model_validate(
            {
                "access_key_id": "AWS_ACCESS_KEY_ID=example",
                "secret_access_key": "secret",
            }
        )


def test_s3_factory_reports_safe_credential_validation_guidance() -> None:
    access_value = "AWS_ACCESS_KEY_ID=private-access-value"
    secret_value = "private-secret-value"

    with pytest.raises(StorageConfigurationError) as error:
        build_storage(
            {
                "storage_type": "s3",
                "schema_version": 1,
                "bucket": "bird-audio",
            },
            {
                "access_key_id": access_value,
                "secret_access_key": secret_value,
            },
        )

    message = str(error.value)
    assert "Invalid storage credentials" in message
    assert access_value not in message
    assert secret_value not in message


def test_s3_config_normalizes_prefix_slash_aliases() -> None:
    config = S3DatasetStorageConfig(
        bucket="bird-audio", prefix="/surveys/2026/"
    )

    assert config.prefix == "surveys/2026"


def test_s3_config_rejects_prefix_traversal() -> None:
    with pytest.raises(ValidationError):
        S3DatasetStorageConfig(
            bucket="bird-audio", prefix="surveys/../private"
        )
