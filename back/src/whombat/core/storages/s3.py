"""S3-compatible dataset storage definitions."""

from collections.abc import Mapping
from typing import BinaryIO, Literal, Self

from botocore.exceptions import ClientError
from pydantic import (
    BaseModel,
    ConfigDict,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)
from s3fs import S3FileSystem

from whombat.core import files
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageConfigurationError,
    StoragePermissionError,
    StorageUnavailableError,
)
from whombat.core.storages.types import StorageStatus
from whombat.core.validation import validate_schema_input

__all__ = [
    "S3DatasetStorageConfig",
    "S3DatasetStorageSecrets",
    "S3DatasetStorage",
]


class S3DatasetStorageConfig(BaseModel):
    """Versioned configuration for an S3 bucket and optional key prefix."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    storage_type: Literal["s3"] = "s3"
    bucket: str
    prefix: str | None = None
    endpoint_url: str | None = None
    region: str | None = None
    addressing_style: Literal["auto", "path", "virtual"] = "auto"

    @field_validator("bucket")
    @classmethod
    def validate_bucket(cls, value: str) -> str:
        if not value.strip() or "/" in value or "\\" in value:
            raise ValueError("Bucket must be a non-empty bucket name")
        return value

    @field_validator("prefix")
    @classmethod
    def normalize_prefix(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip("/")
        if not value:
            return None
        if "\\" in value or any(
            part in {".", ".."} for part in value.split("/")
        ):
            raise ValueError("Prefix must not contain traversal components")
        return value


class S3DatasetStorageSecrets(BaseModel):
    """Secrets used to authenticate access to S3-compatible storage.

    Currently supported examples are a named profile and an explicit key pair.
    """

    model_config = ConfigDict(
        frozen=True, extra="forbid", hide_input_in_errors=True
    )

    profile: SecretStr | None = None
    access_key_id: SecretStr | None = None
    secret_access_key: SecretStr | None = None

    @field_validator("profile")
    @classmethod
    def validate_profile(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().strip():
            raise ValueError("Profile must not be empty")

        return value

    @field_validator("access_key_id", "secret_access_key")
    @classmethod
    def validate_key_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None

        text = value.get_secret_value()
        if not text.strip():
            raise ValueError("Credential must not be empty")

        if (
            text.startswith(("{", "[", "s3://"))
            or text.startswith(
                ("AWS_ACCESS_KEY_ID=", "AWS_SECRET_ACCESS_KEY=")
            )
            or "\n" in text
        ):
            raise ValueError(
                "Enter raw key values only; do not include "
                "AWS_ACCESS_KEY_ID=..., JSON, an S3 URI, or a profile name"
            )

        return value

    @model_validator(mode="after")
    def validate_auth_mode(self) -> Self:
        has_key = self.access_key_id is not None
        has_secret = self.secret_access_key is not None

        if has_key != has_secret:
            raise ValueError(
                "Provide both access_key_id and secret_access_key"
            )

        if self.profile is not None and has_key:
            raise ValueError(
                "Choose a profile or an explicit key pair, not both"
            )

        if self.profile is None and not has_key:
            raise ValueError(
                "Provide a profile or both explicit credential fields"
            )

        return self


class S3DatasetStorage:
    """Read audio objects from a bucket beneath a configured prefix."""

    def __init__(
        self,
        config: S3DatasetStorageConfig | Mapping[str, object],
        secrets: BaseModel | Mapping[str, object] | None = None,
    ) -> None:
        self._config = validate_schema_input(config, S3DatasetStorageConfig)
        if secrets is None:
            self._secrets = None
        else:
            # Iterating a Pydantic model preserves SecretStr values; model_dump masks them.
            values = dict(secrets)
            try:
                self._secrets = S3DatasetStorageSecrets.model_validate(values)
            except ValidationError as error:
                raise StorageConfigurationError(
                    f"Invalid S3 credentials: {error}"
                ) from None
        self._filesystem = self._build_filesystem(self._config, self._secrets)

    @staticmethod
    def _build_filesystem(
        config: S3DatasetStorageConfig,
        secrets: S3DatasetStorageSecrets | None,
    ) -> S3FileSystem:
        """Build s3fs options from validated config and credentials."""
        profile = (
            secrets.profile.get_secret_value()
            if secrets is not None and secrets.profile is not None
            else None
        )
        key = (
            secrets.access_key_id.get_secret_value()
            if secrets is not None and secrets.access_key_id is not None
            else None
        )
        secret = (
            secrets.secret_access_key.get_secret_value()
            if secrets is not None and secrets.secret_access_key is not None
            else None
        )
        client_kwargs = {
            name: value
            for name, value in (
                ("endpoint_url", config.endpoint_url),
                ("region_name", config.region),
            )
            if value is not None
        }
        config_kwargs = (
            {"s3": {"addressing_style": config.addressing_style}}
            if config.addressing_style != "auto"
            else None
        )
        return S3FileSystem(
            key=key,
            secret=secret,
            profile=profile,
            client_kwargs=client_kwargs or None,
            config_kwargs=config_kwargs,
        )

    @property
    def config(self) -> S3DatasetStorageConfig:
        """Return the validated, immutable storage configuration."""
        return self._config

    def _root(self) -> str:
        if self._config.prefix:
            return f"{self._config.bucket}/{self._config.prefix}"
        return self._config.bucket

    def _full_key(self, locator: str) -> str:
        if (
            not isinstance(locator, str)
            or not locator
            or locator.startswith("/")
            or "\\" in locator
            or "://" in locator
            or any(part in {".", ".."} for part in locator.split("/"))
            or any(not part for part in locator.split("/"))
        ):
            raise InvalidLocatorError(self, str(locator), "Invalid S3 locator")
        return f"{self._root()}/{locator}"

    def normalize_locator(self, locator: str) -> str:
        """Validate and return a relative object key."""
        self._full_key(locator)
        return locator

    @staticmethod
    def _is_missing_bucket(error: BaseException) -> bool:
        current: BaseException | None = error
        while current is not None:
            if isinstance(current, ClientError):
                code = str(current.response.get("Error", {}).get("Code", ""))
                if code == "NoSuchBucket":
                    return True
            current = current.__cause__
        return False

    def list_locators(self) -> list[str]:
        """List supported audio objects recursively relative to the prefix."""
        try:
            keys = self._filesystem.find(self._root())
        except FileNotFoundError as error:
            if self._is_missing_bucket(error):
                raise StorageUnavailableError("S3 listing failed") from error
            return []
        except Exception as error:
            if isinstance(error, PermissionError) or (
                isinstance(error, ClientError)
                and str(error.response.get("Error", {}).get("Code", ""))
                in {"AccessDenied", "Forbidden", "Unauthorized"}
            ):
                raise StoragePermissionError(
                    "S3 listing access denied"
                ) from error
            raise StorageUnavailableError("S3 listing failed") from error
        root = f"{self._root()}/"
        locators: list[str] = []
        for key in keys:
            if not key.startswith(
                root
            ) or not files.is_supported_audio_extension(key):
                continue
            locator = key[len(root) :]
            try:
                self.normalize_locator(locator)
            except InvalidLocatorError:
                continue
            locators.append(locator)
        return sorted(locators)

    def has_locator(self, locator: str) -> bool:
        """Check object existence before opening it.

        Later lazy read or seek failures propagate from the underlying stream.
        """
        self._full_key(locator)
        key = (
            f"{self._config.prefix}/{locator}"
            if self._config.prefix
            else locator
        )
        try:
            response = self._filesystem.call_s3(
                "list_objects_v2",
                Bucket=self._config.bucket,
                Prefix=key,
                MaxKeys=1,
            )
            return any(
                item.get("Key") == key for item in response.get("Contents", [])
            )
        except FileNotFoundError as error:
            if self._is_missing_bucket(error):
                raise StorageUnavailableError("S3 lookup failed") from error
        except Exception as error:
            if isinstance(error, PermissionError) or (
                isinstance(error, ClientError)
                and str(error.response.get("Error", {}).get("Code", ""))
                in {"AccessDenied", "Forbidden", "Unauthorized"}
            ):
                raise StoragePermissionError(
                    "S3 lookup access denied"
                ) from error
            raise StorageUnavailableError("S3 lookup failed") from error
        return False

    def check_status(self) -> StorageStatus:
        """Probe access to the configured bucket or prefix."""
        try:
            self._filesystem.call_s3(
                "list_objects_v2",
                Bucket=self._config.bucket,
                Prefix=(
                    f"{self._config.prefix}/" if self._config.prefix else ""
                ),
                MaxKeys=1,
            )
        except FileNotFoundError as error:
            if self._is_missing_bucket(error) or not self._config.prefix:
                unavailable = StorageUnavailableError("S3 status check failed")
                return StorageStatus(healthy=False, error=unavailable)
            return StorageStatus(healthy=True)
        except Exception as error:
            if isinstance(error, PermissionError) or (
                isinstance(error, ClientError)
                and str(error.response.get("Error", {}).get("Code", ""))
                in {"AccessDenied", "Forbidden", "Unauthorized"}
            ):
                storage_error = StoragePermissionError(
                    "S3 status check access denied"
                )
            else:
                storage_error = StorageUnavailableError(
                    "S3 status check failed"
                )
            return StorageStatus(healthy=False, error=storage_error)
        return StorageStatus(healthy=True)

    def open_recording(self, locator: str) -> BinaryIO:
        """Open an object as a seekable binary reader.

        Lazy read and seek failures propagate from the underlying stream.
        """
        key = self._full_key(locator)
        if not self.has_locator(locator):
            raise RecordingNotFoundError(
                storage=self, locator=locator, message="Recording not found"
            )
        try:
            return self._filesystem.open(key, "rb")
        except FileNotFoundError as error:
            if self._is_missing_bucket(error):
                raise StorageUnavailableError("S3 read failed") from error
            raise RecordingNotFoundError(
                storage=self, locator=locator, message="Recording not found"
            ) from error
        except Exception as error:
            if isinstance(error, PermissionError) or (
                isinstance(error, ClientError)
                and str(error.response.get("Error", {}).get("Code", ""))
                in {"AccessDenied", "Forbidden", "Unauthorized"}
            ):
                raise StoragePermissionError(
                    "S3 read access denied"
                ) from error
            raise StorageUnavailableError("S3 read failed") from error

    def update_config(
        self, config: S3DatasetStorageConfig | Mapping[str, object]
    ) -> Self:
        """Validate and apply a complete replacement configuration."""
        replacement = validate_schema_input(config, S3DatasetStorageConfig)
        updated = type(self)(replacement, self._secrets)
        self._config, self._filesystem = updated._config, updated._filesystem
        return self

    @classmethod
    def from_config(
        cls,
        config: S3DatasetStorageConfig | Mapping[str, object],
        secrets: BaseModel | Mapping[str, object] | None = None,
    ) -> Self:
        """Construct an S3 backend with separately supplied credentials."""
        return cls(config, secrets)
