"""Tests for bulk metadata scanning through dataset storage."""

from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO

import numpy as np
import pytest
import soundfile as sf

from whombat.core.audio.exceptions import InvalidAudioFileError
from whombat.core.metadata import scan_recordings_metadata
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
    StorageUnavailableError,
)
from whombat.core.storages.filesystem import LocalFilesystemStorage


def write_wav(path: Path) -> None:
    """Write a short encoded recording for storage-backed scans."""
    samples = np.asarray([0.0, 0.5, -0.5, 0.0], dtype=np.float32)
    sf.write(path, samples, 8000)


def test_scan_supplied_locators_in_order(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage({"base_dir": tmp_path})
    write_wav(tmp_path / "a.wav")
    write_wav(tmp_path / "b.wav")

    results = scan_recordings_metadata(storage, iter(["b.wav", "a.wav"]))

    assert [result.locator for result in results] == ["b.wav", "a.wav"]
    for result in results:
        assert result.error is None
        assert result.metadata is not None
        assert result.metadata.hash == (
            f"sha256:{sha256((tmp_path / result.locator).read_bytes()).hexdigest()}"
        )
        assert result.metadata.media_info.samplerate_hz == 8000
    assert scan_recordings_metadata(storage, []) == []


def test_scan_reports_each_failure_and_closes_readers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    storage = LocalFilesystemStorage({"base_dir": tmp_path})
    (tmp_path / "invalid.wav").write_bytes(b"not audio")
    write_wav(tmp_path / "good.wav")
    opened: list[BinaryIO] = []
    original_open: Callable[[str], BinaryIO] = storage.open_recording

    def tracked_open(locator: str) -> BinaryIO:
        reader = original_open(locator)
        opened.append(reader)
        return reader

    monkeypatch.setattr(storage, "open_recording", tracked_open)

    results = scan_recordings_metadata(
        storage,
        ["missing.wav", "../unsafe.wav", "invalid.wav", "good.wav"],
    )

    assert isinstance(results[0].error, RecordingNotFoundError)
    assert isinstance(results[1].error, InvalidLocatorError)
    assert isinstance(results[2].error, InvalidAudioFileError)
    assert results[3].metadata is not None
    assert results[3].error is None
    assert all(result.metadata is None for result in results[:3])
    assert len(opened) == 2
    assert all(reader.closed for reader in opened)


def test_unavailable_storage_is_reported_per_locator(
    tmp_path: Path,
) -> None:
    root = tmp_path / "missing-root"
    storage = LocalFilesystemStorage({"base_dir": root})

    result = scan_recordings_metadata(storage, ["recording.wav"])[0]
    assert isinstance(result.error, StorageUnavailableError)
    assert result.metadata is None

    root.mkdir()
    write_wav(root / "recording.wav")
    recovered = scan_recordings_metadata(storage, ["recording.wav"])[0]
    assert recovered.error is None
    assert recovered.metadata is not None


def test_scan_rejects_invalid_worker_count(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage({"base_dir": tmp_path})

    with pytest.raises(ValueError, match="max_workers"):
        scan_recordings_metadata(storage, [], max_workers=0)
