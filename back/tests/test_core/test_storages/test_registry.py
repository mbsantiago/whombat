"""Tests for the public dataset-storage factory."""

import json

import pytest
from cryptography.fernet import Fernet

from whombat.core.encryption import encrypt
from whombat.core.storages import (
    S3DatasetStorage,
    StorageConfigurationError,
    build_storage_with_encrypted_secrets,
)

_CONFIG = {
    "storage_type": "s3",
    "schema_version": 1,
    "bucket": "bird-audio",
}


def test_build_storage_with_encrypted_secrets_accepts_saved_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", json.dumps([key]))
    monkeypatch.setattr(
        S3DatasetStorage,
        "_build_filesystem",
        staticmethod(lambda _config, _secrets: object()),
    )
    credentials = {
        "access_key_id": "stored-access-key",
        "secret_access_key": "stored-secret-key",
    }
    encrypted = encrypt(json.dumps(credentials).encode("utf-8"))

    storage = build_storage_with_encrypted_secrets(
        _CONFIG, encrypted_secrets=encrypted
    )

    assert isinstance(storage, S3DatasetStorage)
    assert storage._secrets is not None
    assert storage._secrets.access_key_id is not None
    assert (
        storage._secrets.access_key_id.get_secret_value()
        == credentials["access_key_id"]
    )
    assert storage._secrets.secret_access_key is not None
    assert (
        storage._secrets.secret_access_key.get_secret_value()
        == credentials["secret_access_key"]
    )


def test_build_storage_with_encrypted_secrets_rejects_invalid_ciphertext(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", json.dumps([key]))

    encrypted = encrypt(b"not json")

    with pytest.raises(
        StorageConfigurationError,
        match="Stored dataset storage secrets are invalid",
    ):
        build_storage_with_encrypted_secrets(
            _CONFIG, encrypted_secrets=encrypted
        )
