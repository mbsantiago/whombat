"""Tests for the core credential encryption service."""

import json
import os
from pathlib import Path

import pytest
from cryptography.fernet import Fernet, InvalidToken

from whombat.core.encryption import (
    EncryptionConfigurationError,
    decrypt,
    encrypt,
)


class TestCredentialEncryption:
    def test_utf8_json_credentials_survive_encryption(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """JSON credentials may contain Unicode independently of ASCII Fernet tokens."""
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS",
            json.dumps([Fernet.generate_key().decode()]),
        )
        credentials = {"access_key_id": "clé", "secret_access_key": "秘密"}
        payload = json.dumps(credentials, ensure_ascii=False).encode("utf-8")

        ciphertext = encrypt(payload)

        assert ciphertext.isascii()
        assert json.loads(decrypt(ciphertext).decode("utf-8")) == credentials

    def test_encrypt_and_decrypt_round_trip(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Encrypted values can be recovered with the configured key."""
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS",
            json.dumps([Fernet.generate_key().decode()]),
        )

        ciphertext = encrypt(b"credential payload")

        assert decrypt(ciphertext) == b"credential payload"
        assert b"credential payload" not in ciphertext.encode()

    def test_decrypt_uses_prior_key_but_encryption_uses_primary(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A rotated ring reads old tokens and writes new tokens with its first key."""
        prior_key = Fernet.generate_key()
        primary_key = Fernet.generate_key()
        old_ciphertext = Fernet(prior_key).encrypt(b"old payload").decode()
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS",
            json.dumps([primary_key.decode(), prior_key.decode()]),
        )

        assert decrypt(old_ciphertext) == b"old payload"
        new_ciphertext = encrypt(b"new payload")
        assert (
            Fernet(primary_key).decrypt(new_ciphertext.encode())
            == b"new payload"
        )

    def test_local_key_file_is_created_with_restricted_permissions(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """The local fallback creates its key in the configured data directory."""
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEY_FILE", raising=False)
        monkeypatch.setenv("WHOMBAT_DATA_DIR", str(tmp_path))

        ciphertext = encrypt(b"local payload")
        key_file = tmp_path / "encryption.key"

        assert decrypt(ciphertext) == b"local payload"
        assert key_file.exists()
        if os.name == "posix":
            assert key_file.stat().st_mode & 0o777 == 0o600

    def test_configured_keys_take_precedence_over_local_key(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """An explicitly configured ring is used instead of a generated key."""
        local_key = Fernet.generate_key()
        (tmp_path / "encryption.key").write_bytes(local_key)
        configured_key = Fernet.generate_key()
        monkeypatch.setenv("WHOMBAT_DATA_DIR", str(tmp_path))
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS", json.dumps([configured_key.decode()])
        )

        ciphertext = encrypt(b"configured payload")

        assert (
            Fernet(configured_key).decrypt(ciphertext.encode())
            == b"configured payload"
        )
        with pytest.raises(InvalidToken):
            Fernet(local_key).decrypt(ciphertext.encode())

    @pytest.mark.parametrize(
        "value",
        ["not-json", "{}", "[]", '["not-a-fernet-key"]', '[""]'],
    )
    def test_invalid_configured_keys_raise_actionable_error(
        self, monkeypatch: pytest.MonkeyPatch, value: str
    ) -> None:
        """Malformed configured key rings fail without revealing their contents."""
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", value)

        with pytest.raises(EncryptionConfigurationError) as exc_info:
            encrypt(b"payload")

        assert "WHOMBAT_ENCRYPTION_KEYS" in str(exc_info.value)
        assert value not in str(exc_info.value)

    def test_decrypt_without_key_ring_does_not_create_a_key(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Reading ciphertext without keys reports configuration rather than generating."""
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEY_FILE", raising=False)
        monkeypatch.setenv("WHOMBAT_DATA_DIR", str(tmp_path))

        with pytest.raises(EncryptionConfigurationError, match="key"):
            decrypt("unreadable")

        assert not (tmp_path / "encryption.key").exists()

    def test_undecryptable_ciphertext_has_non_sensitive_error(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Ciphertext failures explain the key-ring requirement without echoing input."""
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS",
            json.dumps([Fernet.generate_key().decode()]),
        )
        ciphertext = "sensitive-ciphertext-value"

        with pytest.raises(EncryptionConfigurationError) as exc_info:
            decrypt(ciphertext)

        assert "WHOMBAT_ENCRYPTION_KEYS" in str(exc_info.value)
        assert ciphertext not in str(exc_info.value)

    def test_key_ring_file_uses_primary_for_encryption_and_any_key_for_decryption(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A mounted JSON key ring supports primary encryption and rotation reads."""
        prior_key = Fernet.generate_key()
        primary_key = Fernet.generate_key()
        key_file = tmp_path / "mounted-key-ring.json"
        key_file.write_text(
            json.dumps([primary_key.decode(), prior_key.decode()]),
            encoding="utf-8",
        )
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEY_FILE", str(key_file))
        old_ciphertext = (
            Fernet(prior_key).encrypt(b"old mounted payload").decode()
        )

        assert decrypt(old_ciphertext) == b"old mounted payload"
        new_ciphertext = encrypt(b"new mounted payload")

        assert (
            Fernet(primary_key).decrypt(new_ciphertext.encode())
            == b"new mounted payload"
        )

    def test_local_key_creation_uses_key_published_by_concurrent_writer(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A key-file creation race reads the atomically published winner."""
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEY_FILE", raising=False)
        monkeypatch.setenv("WHOMBAT_DATA_DIR", str(tmp_path))
        winner = Fernet.generate_key()

        def publish_winner_then_race(_source: str, destination: Path) -> None:
            destination.write_bytes(winner)
            raise FileExistsError

        monkeypatch.setattr(
            "whombat.core.encryption.os.link", publish_winner_then_race
        )

        ciphertext = encrypt(b"race payload")

        assert Fernet(winner).decrypt(ciphertext.encode()) == b"race payload"
        assert (tmp_path / "encryption.key").read_bytes() == winner

    def test_concurrent_local_key_creation_produces_readable_ciphertexts(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Concurrent encryptors only observe a fully published local key."""
        from concurrent.futures import ThreadPoolExecutor

        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEY_FILE", raising=False)
        monkeypatch.setenv("WHOMBAT_DATA_DIR", str(tmp_path))

        with ThreadPoolExecutor(max_workers=8) as executor:
            ciphertexts = list(
                executor.map(lambda _: encrypt(b"concurrent"), range(32))
            )

        assert all(
            decrypt(ciphertext) == b"concurrent" for ciphertext in ciphertexts
        )

    def test_mounted_key_file_must_contain_json_key_ring(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Mounted key files reject non-ring contents without echoing secrets."""
        key_file = tmp_path / "mounted-ring.json"
        key_file.write_text("private-key-material", encoding="ascii")
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEY_FILE", str(key_file))

        with pytest.raises(EncryptionConfigurationError) as exc_info:
            encrypt(b"payload")

        assert "WHOMBAT_ENCRYPTION_KEY_FILE" in str(exc_info.value)
        assert "private-key-material" not in str(exc_info.value)

    @pytest.mark.parametrize("failure", ["mkdir", "read", "write"])
    def test_key_file_io_errors_are_configuration_errors_without_details(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        failure: str,
    ) -> None:
        """Key-file I/O failures become safe configuration errors."""
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEYS", raising=False)
        monkeypatch.delenv("WHOMBAT_ENCRYPTION_KEY_FILE", raising=False)
        key_dir = tmp_path / "key-dir"
        monkeypatch.setenv("WHOMBAT_DATA_DIR", str(key_dir))

        def fail_io(*_args: object, **_kwargs: object) -> None:
            raise PermissionError("private path detail")

        if failure == "mkdir":
            monkeypatch.setattr(Path, "mkdir", fail_io)
        elif failure == "read":
            key_dir.mkdir()
            (key_dir / "encryption.key").write_text("secret-key-material")
            monkeypatch.setattr(Path, "read_text", fail_io)
        else:
            monkeypatch.setattr("whombat.core.encryption.os.write", fail_io)

        with pytest.raises(EncryptionConfigurationError) as exc_info:
            encrypt(b"payload")

        assert "private path detail" not in str(exc_info.value)
