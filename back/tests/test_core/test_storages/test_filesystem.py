"""Local storage locator validation tests."""

import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
from pydantic import BaseModel, ValidationError

from whombat.core import build_storage
from whombat.core.storages import StorageStatus
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageConfigurationError,
    StorageError,
    StoragePermissionError,
    StorageUnavailableError,
)
from whombat.core.storages.filesystem import (
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
)


class TestLocalFilesystemLocators:
    """Check that local locators address files within their storage root."""

    def test_relative_locator_reads_file(self, tmp_path: Path) -> None:
        root = tmp_path / "audio"
        (root / "nested").mkdir(parents=True)
        (root / "nested" / "recording.wav").write_bytes(b"audio")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=root)
        )

        assert storage.has_locator("nested/recording.wav")
        with storage.open_recording("nested/recording.wav") as reader:
            assert reader.read() == b"audio"
        assert reader.closed

    def test_relative_locator_is_based_on_storage_root(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = tmp_path / "audio"
        root.mkdir(exist_ok=True)
        (root / "recording.wav").write_bytes(b"audio")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=root)
        )
        monkeypatch.chdir(tmp_path)

        assert storage.has_locator("recording.wav")
        with storage.open_recording("recording.wav") as reader:
            assert reader.read() == b"audio"

    def test_successful_access_skips_root_check(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        file = tmp_path / "recording.wav"
        file.write_bytes(b"audio")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )

        def fail_check() -> None:
            raise AssertionError("successful access checked the root")

        monkeypatch.setattr(storage, "_check_root", fail_check)
        assert storage.has_locator("recording.wav")
        with storage.open_recording("recording.wav") as reader:
            assert reader.read() == b"audio"

    def test_missing_locator_is_distinct_from_invalid_locator(
        self, tmp_path: Path
    ) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )

        assert storage.has_locator("missing.wav") is False
        with pytest.raises(RecordingNotFoundError):
            storage.open_recording("missing.wav")

    @pytest.mark.parametrize(
        "locator",
        [
            "../outside.wav",
            "/tmp/outside.wav",
            "~/audio.wav",
            "~user/audio.wav",
        ],
    )
    def test_locator_outside_root_is_rejected(
        self, tmp_path: Path, locator: str
    ) -> None:
        root = tmp_path / "audio"
        root.mkdir(exist_ok=True)
        (tmp_path / "outside.wav").write_bytes(b"outside")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=root)
        )

        with pytest.raises(InvalidLocatorError):
            storage.normalize_locator(locator)
        with pytest.raises(InvalidLocatorError):
            storage.has_locator(locator)
        with pytest.raises(InvalidLocatorError):
            storage.open_recording(locator)

    def test_absolute_path_inside_root_normalizes_to_relative_locator(
        self, tmp_path: Path
    ) -> None:
        file = tmp_path / "recording.wav"
        file.write_bytes(b"audio")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )

        assert storage.normalize_locator(str(file)) == "recording.wav"
        assert storage.normalize_locator("recording.wav") == "recording.wav"
        with storage.open_recording(str(file)) as reader:
            assert reader.read() == b"audio"

    def test_storage_failure_codes_are_stable(self, tmp_path: Path) -> None:
        storage = LocalFilesystemStorage({"base_dir": str(tmp_path)})
        assert (
            storage.failure_code(
                InvalidLocatorError(storage, "../escape", "unsafe")
            )
            == "invalid_locator"
        )
        assert (
            storage.failure_code(
                RecordingNotFoundError(storage, "absent.wav", "missing")
            )
            == "recording_not_found"
        )
        assert storage.failure_code(StorageError("other")) == "storage_error"

    @pytest.mark.parametrize("absolute", [False, True])
    def test_symlink_escape_is_rejected(
        self, tmp_path: Path, absolute: bool
    ) -> None:
        root = tmp_path / "audio"
        root.mkdir(exist_ok=True)
        (tmp_path / "outside.wav").write_bytes(b"outside")
        escape = root / "escape.wav"
        escape.symlink_to(tmp_path / "outside.wav")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=root)
        )
        locator = str(escape) if absolute else "escape.wav"

        with pytest.raises(InvalidLocatorError):
            storage.normalize_locator(locator)
        with pytest.raises(InvalidLocatorError):
            storage.has_locator(locator)
        with pytest.raises(InvalidLocatorError):
            storage.open_recording(locator)


class TestLocalStorageStatus:
    """Check root availability without caching the result."""

    def test_existing_directory_is_healthy(self, tmp_path: Path) -> None:
        storage = LocalFilesystemStorage({"base_dir": str(tmp_path)})

        assert storage.check_status() == StorageStatus(healthy=True)

    def test_existing_directory_outside_home_is_healthy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = tmp_path / "external-drive"
        root.mkdir()
        monkeypatch.setattr(
            Path, "home", classmethod(lambda _cls: tmp_path / "other-home")
        )
        assert not root.is_relative_to(Path.home())
        storage = LocalFilesystemStorage({"base_dir": str(root)})

        assert storage.check_status() == StorageStatus(healthy=True)

    def test_missing_root_is_unavailable(self, tmp_path: Path) -> None:
        root = tmp_path / "missing"
        storage = LocalFilesystemStorage({"base_dir": str(root)})

        status = storage.check_status()
        assert status.healthy is False
        assert isinstance(status.error, StorageUnavailableError)
        assert isinstance(status.error.__cause__, FileNotFoundError)

        root.mkdir()
        assert storage.check_status() == StorageStatus(healthy=True)

    def test_file_root_is_unavailable(self, tmp_path: Path) -> None:
        file = tmp_path / "not-a-directory"
        file.write_bytes(b"data")
        storage = LocalFilesystemStorage({"base_dir": str(file)})

        status = storage.check_status()
        assert status.healthy is False
        assert isinstance(status.error, StorageUnavailableError)

    def test_denied_root_stat_reports_permission_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = LocalFilesystemStorage({"base_dir": str(tmp_path)})
        original_stat = Path.stat

        def deny_root_stat(path: Path, *, follow_symlinks: bool = True):
            if path == tmp_path:
                raise PermissionError("denied")
            return original_stat(path, follow_symlinks=follow_symlinks)

        with monkeypatch.context() as patch:
            patch.setattr(Path, "stat", deny_root_stat)
            status = storage.check_status()

        assert status.healthy is False
        assert isinstance(status.error, StoragePermissionError)
        assert isinstance(status.error.__cause__, PermissionError)

    def test_denied_directory_scan_reports_permission_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = LocalFilesystemStorage({"base_dir": str(tmp_path)})

        def deny_scan(_root: Path) -> None:
            raise PermissionError("denied")

        with monkeypatch.context() as patch:
            patch.setattr(
                "whombat.core.storages.filesystem.os.scandir", deny_scan
            )
            status = storage.check_status()

        assert status.healthy is False
        assert isinstance(status.error, StoragePermissionError)
        assert isinstance(status.error.__cause__, PermissionError)

    def test_directory_scan_io_error_reports_unavailability(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = LocalFilesystemStorage({"base_dir": str(tmp_path)})

        def fail_scan(_root: Path) -> None:
            raise OSError("Remote filesystem unavailable")

        with monkeypatch.context() as patch:
            patch.setattr(
                "whombat.core.storages.filesystem.os.scandir", fail_scan
            )
            status = storage.check_status()

        assert status.healthy is False
        assert isinstance(status.error, StorageUnavailableError)
        assert isinstance(status.error.__cause__, OSError)


class TestLocalStorageConfiguration:
    """Validate persisted config, factory inputs, and root changes."""

    def test_config_serializes_discriminators(self, tmp_path: Path) -> None:
        config = LocalDatasetStorageConfig(base_dir=tmp_path / "unmounted")
        assert config.model_dump(mode="json") == {
            "storage_type": "local",
            "schema_version": 1,
            "base_dir": str(tmp_path / "unmounted"),
        }

    def test_config_rejects_relative_root(self) -> None:
        with pytest.raises(ValidationError):
            LocalDatasetStorageConfig(base_dir=Path("relative"))

    def test_config_expands_home_alias(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        config = LocalDatasetStorageConfig(base_dir=Path("~/audio"))
        assert config.base_dir == tmp_path / "audio"
        assert config.model_dump(mode="json")["base_dir"] == str(
            tmp_path / "audio"
        )

    def test_config_rejects_unsupported_version(self, tmp_path: Path) -> None:
        config = LocalDatasetStorageConfig(base_dir=tmp_path)
        with pytest.raises(ValidationError):
            LocalDatasetStorageConfig.model_validate(
                {**config.model_dump(), "schema_version": 2}
            )

    def test_constructor_rejects_invalid_input(self) -> None:
        with pytest.raises(StorageConfigurationError):
            LocalFilesystemStorage(cast(LocalDatasetStorageConfig, None))

    def test_update_config_accepts_mapping(self, tmp_path: Path) -> None:
        storage = LocalFilesystemStorage({"base_dir": str(tmp_path)})
        replacement = tmp_path / "unmounted"
        storage.update_config({"base_dir": str(replacement)})
        assert storage.config.base_dir == replacement
        assert storage.base_dir == replacement

    def test_update_config_rejects_bad_root_without_changing_state(
        self, tmp_path: Path
    ) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )
        with pytest.raises(StorageConfigurationError):
            storage.update_config({"base_dir": "relative"})
        assert storage.config.base_dir == tmp_path
        assert storage.base_dir == tmp_path

    def test_update_config_rejects_type_change_without_changing_state(
        self, tmp_path: Path
    ) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )
        with pytest.raises(StorageConfigurationError):
            storage.update_config(
                {"storage_type": "other", "base_dir": str(tmp_path)}
            )
        assert storage.config.storage_type == "local"
        assert storage.base_dir == tmp_path

    def test_update_config_changes_root(self, tmp_path: Path) -> None:
        first = tmp_path / "first"
        second = tmp_path / "second"
        first.mkdir()
        second.mkdir()
        (second / "new.wav").write_bytes(b"new")
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=first)
        )
        storage.update_config(LocalDatasetStorageConfig(base_dir=second))
        assert storage.config.base_dir == second
        assert storage.base_dir == second
        assert storage.has_locator("new.wav")

    def test_factory_accepts_mapping(self, tmp_path: Path) -> None:
        config = LocalDatasetStorageConfig(base_dir=tmp_path)
        storage = build_storage(config.model_dump())
        assert isinstance(storage, LocalFilesystemStorage)

    def test_python_api_bootstraps_built_in_backend(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from pathlib import Path\n"
                "from whombat.core.storages import *\n"
                "from whombat.core import build_storage\n"
                'storage = build_storage({"storage_type": "local", '
                '"schema_version": 1, "base_dir": str(Path.cwd())})\n'
                "assert isinstance(storage, LocalFilesystemStorage)\n",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr

    def test_factory_rejects_unknown_type(self, tmp_path: Path) -> None:
        config = LocalDatasetStorageConfig(base_dir=tmp_path)
        with pytest.raises(StorageConfigurationError):
            build_storage(config.model_copy(update={"storage_type": "other"}))

    def test_factory_rejects_unsupported_version(self, tmp_path: Path) -> None:
        config = LocalDatasetStorageConfig(base_dir=tmp_path)
        with pytest.raises(StorageConfigurationError):
            build_storage(config.model_copy(update={"schema_version": 2}))

    def test_factory_requires_storage_type(self, tmp_path: Path) -> None:
        class IncompleteConfig(BaseModel):
            base_dir: Path

        with pytest.raises(StorageConfigurationError, match="storage_type"):
            build_storage(IncompleteConfig(base_dir=tmp_path))

    def test_factory_requires_schema_version(self, tmp_path: Path) -> None:
        with pytest.raises(StorageConfigurationError, match="schema_version"):
            build_storage({"storage_type": "local", "base_dir": str(tmp_path)})

    def test_unavailable_root_raises(self, tmp_path: Path) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path / "unmounted")
        )
        with pytest.raises(StorageUnavailableError):
            storage.has_locator("file.wav")
        with pytest.raises(StorageUnavailableError):
            storage.open_recording("file.wav")
        with pytest.raises(StorageUnavailableError):
            storage.list_locators()

    def test_permission_error_is_distinct(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )

        def deny_open(_path: Path, _mode: str) -> None:
            raise PermissionError("denied")

        monkeypatch.setattr(Path, "open", deny_open)
        with pytest.raises(StoragePermissionError):
            storage.open_recording("file.wav")

    def test_root_permission_error_is_not_unavailability(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )
        original_stat = Path.stat

        def deny_root_stat(path: Path, *, follow_symlinks: bool = True):
            if path == tmp_path:
                raise PermissionError("denied")
            return original_stat(path, follow_symlinks=follow_symlinks)

        monkeypatch.setattr(Path, "stat", deny_root_stat)
        with pytest.raises(StoragePermissionError):
            storage.has_locator("file.wav")
        with pytest.raises(StoragePermissionError):
            storage.list_locators()

    def test_lookup_permission_error_is_not_absence(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        storage = LocalFilesystemStorage(
            LocalDatasetStorageConfig(base_dir=tmp_path)
        )
        original_stat = Path.stat

        def deny_file_stat(path: Path, *, follow_symlinks: bool = True):
            if path.name == "file.wav":
                raise PermissionError("denied")
            return original_stat(path, follow_symlinks=follow_symlinks)

        monkeypatch.setattr(Path, "stat", deny_file_stat)
        with pytest.raises(StoragePermissionError):
            storage.has_locator("file.wav")
