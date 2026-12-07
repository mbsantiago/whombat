"""Provider-independent encryption for small persisted secrets."""

import json
import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

__all__ = [
    "EncryptionConfigurationError",
    "decrypt",
    "encrypt",
]


class EncryptionConfigurationError(RuntimeError):
    """Raised when encryption keys are unavailable or cannot read a value."""


def _fernet(key: str) -> Fernet:
    """Validate and construct a Fernet key without exposing invalid input."""
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise EncryptionConfigurationError(
            "Encryption keys must be valid Fernet key strings. Check "
            "WHOMBAT_ENCRYPTION_KEYS or the configured key file."
        ) from None


def _keys_from_json(
    value: str, *, setting: str = "WHOMBAT_ENCRYPTION_KEYS"
) -> list[Fernet]:
    """Parse a JSON key ring and validate each Fernet key."""
    try:
        parsed = json.loads(value)
    except (json.JSONDecodeError, TypeError):
        raise EncryptionConfigurationError(
            f"{setting} must be a JSON array of Fernet key strings."
        ) from None

    if (
        not isinstance(parsed, list)
        or not parsed
        or not all(isinstance(key, str) and key for key in parsed)
    ):
        raise EncryptionConfigurationError(
            f"{setting} must be a non-empty JSON array of Fernet key strings."
        )

    return [_fernet(key) for key in parsed]


def _read_key_file(path: Path, *, key_ring: bool) -> list[Fernet]:
    """Read either a mounted JSON ring or the local single-key format."""
    try:
        value = path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        raise EncryptionConfigurationError(
            "Unable to read the encryption key file; check its path and permissions."
        ) from None

    if key_ring:
        return _keys_from_json(value, setting="WHOMBAT_ENCRYPTION_KEY_FILE")

    return [_fernet(value)]


def _load_keys(*, create_local: bool) -> list[Fernet]:
    """Load configured, mounted, or local keys in precedence order."""
    from whombat.system.data import get_app_data_dir

    configured = os.environ.get("WHOMBAT_ENCRYPTION_KEYS")
    if configured is not None:
        return _keys_from_json(configured)

    mounted_key_path = os.environ.get("WHOMBAT_ENCRYPTION_KEY_FILE")
    if mounted_key_path:
        path = Path(mounted_key_path)
        if not path.is_file():
            raise EncryptionConfigurationError(
                "WHOMBAT_ENCRYPTION_KEY_FILE does not exist or is not a file."
            )
        return _read_key_file(path, key_ring=True)

    try:
        key_path = get_app_data_dir() / "encryption.key"
        if key_path.is_file():
            return _read_key_file(key_path, key_ring=False)
        if not create_local:
            raise EncryptionConfigurationError(
                "No encryption key is available. Configure WHOMBAT_ENCRYPTION_KEYS "
                "or restore the key file before decrypting stored values."
            )

        key_path.parent.mkdir(parents=True, exist_ok=True)
        return _create_local_key(key_path)
    except EncryptionConfigurationError:
        raise
    except OSError:
        raise EncryptionConfigurationError(
            "Unable to access the local encryption key file; check its directory "
            "and file permissions."
        ) from None


def _create_local_key(path: Path) -> list[Fernet]:
    """Atomically publish a generated local key with owner-only permissions."""
    generated_key = Fernet.generate_key()
    temporary_path: str | None = None

    try:
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=".encryption-key-", dir=path.parent
        )
        with os.fdopen(descriptor, "wb") as key_file:
            remaining = memoryview(generated_key)
            while remaining:
                written = os.write(key_file.fileno(), remaining)
                if written <= 0:
                    raise OSError("short write")
                remaining = remaining[written:]
            key_file.flush()
            os.fsync(key_file.fileno())

        try:
            # The hard link adds a final directory entry for this complete inode,
            # so readers cannot see partial bytes and unlinking the temporary name
            # leaves the key intact. It also cannot replace a concurrent winner.
            os.link(temporary_path, path)
        except FileExistsError:
            return _read_key_file(path, key_ring=False)

        return [_fernet(generated_key.decode("ascii"))]
    except EncryptionConfigurationError:
        raise
    except OSError:
        raise EncryptionConfigurationError(
            "Unable to create the local encryption key file; check its directory "
            "permissions."
        ) from None
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass
            except OSError:
                raise EncryptionConfigurationError(
                    "Unable to clean up the temporary encryption key file."
                ) from None


def encrypt(value: bytes) -> str:
    """Encrypt bytes using the primary configured Fernet key.

    Parameters
    ----------
    value : bytes
        The secret payload to encrypt, such as JSON serialized to UTF-8 bytes.
        Fernet key strings and tokens use ASCII encoding; payload bytes may be UTF-8.

    Returns
    -------
    str
        The Fernet token, encoded as ASCII text.
    """
    fernet = MultiFernet(_load_keys(create_local=True))
    return fernet.encrypt(value).decode("ascii")


def decrypt(value: str) -> bytes:
    """Decrypt a Fernet token using any configured key.

    Parameters
    ----------
    value : str
        The Fernet token to decrypt.

    Returns
    -------
    bytes
        The decrypted payload.

    Raises
    ------
    EncryptionConfigurationError
        If no key is available or the token cannot be decrypted by the key ring.
    """
    fernet = MultiFernet(_load_keys(create_local=False))
    try:
        return fernet.decrypt(value.encode("ascii"))
    except (InvalidToken, UnicodeEncodeError):
        raise EncryptionConfigurationError(
            "The stored value cannot be decrypted with the configured encryption "
            "keys. Check WHOMBAT_ENCRYPTION_KEYS and retain prior keys during rotation."
        ) from None
