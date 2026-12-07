"""Tests for storage-backed audio loading through the Python API."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, schemas
from whombat.core.storages.exceptions import (
    RecordingNotFoundError,
    StoragePermissionError,
    StorageUnavailableError,
)
from whombat.core.storages.filesystem import LocalFilesystemStorage
from whombat.core.storages.s3 import (
    S3DatasetStorage,
    S3DatasetStorageSecrets,
)


class TestLoadRecording:
    async def test_reads_s3_recording_with_stored_credentials_without_dataset(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        dataset_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from cryptography.fernet import Fernet

        key = Fernet.generate_key().decode("ascii")
        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", f'["{key}"]')
        s3_dataset = await api.datasets.create(
            session,
            name="s3 dataset",
            storage=schemas.DatasetStorageCreate(
                config={
                    "storage_type": "s3",
                    "schema_version": 1,
                    "bucket": "test-bucket",
                    "region": "us-east-1",
                },
                secrets=S3DatasetStorageSecrets(
                    access_key_id="test-access-key",
                    secret_access_key="test-secret-key",
                ),
            ),
        )
        await api.datasets.remove_recording(session, dataset, "test_audio.wav")
        await api.datasets.add_recording(
            session,
            s3_dataset,
            dataset_recording,
            "test_audio.wav",
            verify=False,
        )
        source = (dataset_dir / "test_audio.wav").read_bytes()
        observed = {}

        def open_recording(storage: S3DatasetStorage, locator: str) -> BytesIO:
            secrets = storage._secrets
            assert secrets is not None
            assert secrets.access_key_id is not None
            assert secrets.secret_access_key is not None
            observed["credentials"] = {
                "profile": secrets.profile,
                "access_key_id": secrets.access_key_id.get_secret_value(),
                "secret_access_key": secrets.secret_access_key.get_secret_value(),
            }
            assert locator == "test_audio.wav"
            return BytesIO(source)

        monkeypatch.setattr(
            S3DatasetStorage, "_build_filesystem", lambda *_args: object()
        )
        monkeypatch.setattr(
            S3DatasetStorage, "has_locator", lambda *_args: True
        )
        monkeypatch.setattr(S3DatasetStorage, "open_recording", open_recording)
        samples, samplerate = await api.audio.load_recording(
            session, dataset_recording
        )

        expected, expected_rate = sf.read(
            dataset_dir / "test_audio.wav", always_2d=True
        )
        assert observed["credentials"] == {
            "profile": None,
            "access_key_id": "test-access-key",
            "secret_access_key": "test-secret-key",
        }
        assert samplerate == expected_rate
        np.testing.assert_array_equal(samples, expected)

    async def test_reads_bound_recording_interval(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        expected, _ = sf.read(dataset_dir / "test_audio.wav", always_2d=True)
        samples, samplerate = await api.audio.load_recording(
            session, dataset_recording, start_time=0.01, end_time=0.02
        )
        assert samplerate == 22_100
        first_frame = round(0.01 * samplerate)
        last_frame = round(0.02 * samplerate)
        np.testing.assert_array_equal(
            samples, expected[first_frame:last_frame]
        )

    async def test_reads_full_recording_by_default(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        expected, rate = sf.read(
            dataset_dir / "test_audio.wav", always_2d=True
        )
        samples, samplerate = await api.audio.load_recording(
            session, dataset_recording
        )
        assert samplerate == rate
        np.testing.assert_array_equal(samples, expected)

    async def test_explicit_dataset_selects_its_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
        tmp_path: Path,
    ) -> None:
        other_dir = tmp_path / "other"
        other_dir.mkdir()
        original = dataset_dir / "test_audio.wav"
        alternate = other_dir / "alternate.wav"
        alternate.write_bytes(original.read_bytes())
        other = await api.datasets.create(
            session,
            name="other",
            storage=schemas.DatasetStorageCreate(
                config={
                    "storage_type": "local",
                    "schema_version": 1,
                    "base_dir": other_dir,
                },
            ),
        )
        await api.datasets.add_recording(
            session, other, dataset_recording, "alternate.wav"
        )
        expected, _ = sf.read(original, always_2d=True)
        sf.write(
            alternate, np.zeros_like(expected), dataset_recording.samplerate
        )

        samples, _ = await api.audio.load_recording(
            session, dataset_recording, dataset=other
        )
        np.testing.assert_array_equal(samples, np.zeros_like(expected))
        assert (
            await api.datasets.get_recording_locator(
                session, other, dataset_recording
            )
            == "alternate.wav"
        )
        assert dataset.id != other.id

    @pytest.mark.parametrize(
        "failure", [StorageUnavailableError, StoragePermissionError]
    )
    async def test_uses_an_accessible_binding_after_a_storage_error(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        failure: type[Exception],
    ) -> None:
        other_dir = tmp_path / "accessible"
        other_dir.mkdir()
        source = dataset_dir / "test_audio.wav"
        alternate = other_dir / "alternate.wav"
        alternate.write_bytes(source.read_bytes())
        other = await api.datasets.create(
            session,
            name="accessible",
            storage=schemas.DatasetStorageCreate(
                config={
                    "storage_type": "local",
                    "schema_version": 1,
                    "base_dir": other_dir,
                }
            ),
        )
        await api.datasets.add_recording(
            session, other, dataset_recording, "alternate.wav"
        )
        expected, expected_rate = sf.read(alternate, always_2d=True)
        has_locator = LocalFilesystemStorage.has_locator

        def check_locator(
            storage: LocalFilesystemStorage, locator: str
        ) -> bool:
            if storage.base_dir == dataset_dir:
                raise failure("storage unavailable")
            return has_locator(storage, locator)

        monkeypatch.setattr(
            LocalFilesystemStorage, "has_locator", check_locator
        )

        samples, samplerate = await api.audio.load_recording(
            session, dataset_recording
        )

        assert samplerate == expected_rate
        np.testing.assert_array_equal(samples, expected)

    @pytest.mark.parametrize(
        "failure", [StorageUnavailableError, StoragePermissionError]
    )
    async def test_reports_storage_error_when_no_binding_is_accessible(
        self,
        session: AsyncSession,
        dataset_recording: schemas.Recording,
        monkeypatch: pytest.MonkeyPatch,
        failure: type[Exception],
    ) -> None:
        def inaccessible(
            _storage: LocalFilesystemStorage, _locator: str
        ) -> bool:
            raise failure("storage unavailable")

        monkeypatch.setattr(
            LocalFilesystemStorage, "has_locator", inaccessible
        )

        with pytest.raises(failure, match="storage unavailable"):
            await api.audio.load_recording(session, dataset_recording)

    async def test_missing_binding_raises_not_found(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        recording: schemas.Recording,
    ) -> None:
        with pytest.raises(exceptions.NotFoundError, match="binding"):
            await api.audio.load_recording(session, recording, dataset=dataset)

    async def test_missing_file_raises_recording_not_found(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        (dataset_dir / "test_audio.wav").unlink()
        with pytest.raises(RecordingNotFoundError):
            await api.audio.load_recording(
                session, dataset_recording, dataset=dataset
            )

    async def test_invalid_audio_raises_decode_error(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        (dataset_dir / "test_audio.wav").write_bytes(b"invalid audio")
        with pytest.raises(sf.LibsndfileError):
            await api.audio.load_recording(session, dataset_recording)

    async def test_unavailable_storage_raises_storage_error(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        dataset_dir.rename(dataset_dir.with_name("unmounted"))
        with pytest.raises(StorageUnavailableError):
            await api.audio.load_recording(
                session, dataset_recording, dataset=dataset
            )

    async def test_unbound_metadata_has_no_audio(
        self, session: AsyncSession, recording: schemas.Recording
    ) -> None:
        with pytest.raises(RuntimeError, match="No available storage"):
            await api.audio.load_recording(session, recording)


class TestLoadClip:
    async def test_pads_clip_outside_recording_file(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=-0.02,
            end_time=0.12,
        )
        expected, _ = sf.read(dataset_dir / "test_audio.wav", always_2d=True)
        samples, samplerate = await api.audio.load_clip(session, clip)
        beyond, _ = await api.audio.load_clip(
            session, clip, start_time=0.11, end_time=0.12
        )
        assert samplerate == 22_100
        assert samples.shape == (3_094, 1)
        np.testing.assert_array_equal(samples[:442], 0)
        np.testing.assert_array_equal(samples[442:2_652], expected)
        np.testing.assert_array_equal(samples[2_652:], 0)
        assert beyond.shape == (221, 1)
        np.testing.assert_array_equal(beyond, 0)

    async def test_reads_requested_interval_within_clip(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=0.01,
            end_time=0.07,
        )
        expected, _ = sf.read(dataset_dir / "test_audio.wav", always_2d=True)
        samples, samplerate = await api.audio.load_clip(
            session, clip, dataset=dataset, start_time=0.02, end_time=0.03
        )
        assert samplerate == 22_100
        np.testing.assert_array_equal(samples, expected[442:663])
        whole_clip, _ = await api.audio.load_clip(session, clip)
        np.testing.assert_array_equal(whole_clip, expected[221:1_547])
        with pytest.raises(ValueError, match="within the clip"):
            await api.audio.load_clip(session, clip, start_time=0)


class TestLoadDatasetRecording:
    async def test_reads_explicit_binding(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        assert dataset_recording.id > 0
        expected, _ = sf.read(dataset_dir / "test_audio.wav", always_2d=True)
        samples, samplerate = await api.audio.load_dataset_recording(
            session, dataset, "test_audio.wav", end_time=0.01
        )
        assert samplerate == 22_100
        np.testing.assert_array_equal(samples, expected[:221])

    async def test_previews_unregistered_file_and_accepts_time_expansion(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory,
    ) -> None:
        random_wav_factory(path=dataset_dir / "preview.wav")
        expanded, expanded_rate = await api.audio.load_dataset_recording(
            session, dataset, "preview.wav", time_expansion=2, end_time=0.01
        )
        assert expanded_rate == 44_200
        assert expanded.shape == (442, 1)

    async def test_previews_unregistered_file_at_original_rate(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        random_wav_factory,
    ) -> None:
        random_wav_factory(path=dataset_dir / "preview.wav")
        samples, samplerate = await api.audio.load_dataset_recording(
            session, dataset, "preview.wav", end_time=0.01
        )
        assert samplerate == 22_100
        assert samples.shape == (221, 1)


class TestLoadClipBytes:
    async def test_streams_bound_clip(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=0.01,
            end_time=0.03,
        )
        chunk, start, end, size = await api.audio.load_clip_bytes(
            session, clip, dataset=dataset, frames=100
        )
        assert start == 0
        assert end == len(chunk)
        assert size == 44 + 442 * 2
        assert len(chunk) == 44 + 100 * 2

    async def test_missing_binding_raises_not_found(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session, recording=recording, start_time=0, end_time=0.01
        )
        with pytest.raises(exceptions.NotFoundError, match="binding"):
            await api.audio.load_clip_bytes(session, clip, dataset=dataset)

    async def test_missing_file_raises_recording_not_found(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session, recording=dataset_recording, start_time=0, end_time=0.01
        )
        (dataset_dir / "test_audio.wav").unlink()
        with pytest.raises(RecordingNotFoundError):
            await api.audio.load_clip_bytes(session, clip, dataset=dataset)

    async def test_invalid_audio_raises_decode_error(
        self,
        session: AsyncSession,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=0,
            end_time=0.01,
        )
        (dataset_dir / "test_audio.wav").write_bytes(b"invalid audio")
        with pytest.raises(sf.LibsndfileError):
            await api.audio.load_clip_bytes(session, clip)

    async def test_unavailable_storage_raises_storage_error(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=0,
            end_time=0.01,
        )
        dataset_dir.rename(dataset_dir.with_name("unmounted"))
        with pytest.raises(StorageUnavailableError):
            await api.audio.load_clip_bytes(session, clip, dataset=dataset)
