"""HTTP tests for storage-backed audio responses."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas


@pytest.fixture(autouse=True)
def _signed_in(client: TestClient, cookies: dict[str, str]) -> None:
    """Send the session cookie with every request in this module."""
    client.cookies.update(cookies)


def _audio_url(
    action: str, recording: schemas.Recording, dataset: schemas.Dataset | None
) -> str:
    if dataset is None:
        return f"/api/v1/audio/{action}/"
    return (
        f"/api/v1/audio/datasets/{dataset.uuid}/recordings/"
        f"{recording.uuid}/{action}/"
    )


class TestStreamRecordingAudio:
    @pytest.mark.parametrize(
        "scoped", [False, True], ids=["global", "dataset"]
    )
    def test_streams_complete_recording_with_default_options(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
        scoped: bool,
    ) -> None:
        expected, expected_rate = sf.read(dataset_dir / "test_audio.wav")
        response = client.get(
            _audio_url(
                "stream", dataset_recording, dataset if scoped else None
            ),
            params=None
            if scoped
            else {"recording_uuid": str(dataset_recording.uuid)},
            headers={"Range": "bytes=0-"},
        )

        assert response.status_code == 206
        assert response.headers["Content-Type"] == "audio/wav"
        assert response.headers["Accept-Ranges"] == "bytes"
        size = len(response.content)
        assert (
            response.headers["Content-Range"] == f"bytes 0-{size - 1}/{size}"
        )
        decoded, rate = sf.read(BytesIO(response.content))
        assert rate == expected_rate
        np.testing.assert_array_equal(decoded, expected)

    @pytest.mark.parametrize(
        "scoped", [False, True], ids=["global", "dataset"]
    )
    async def test_applies_time_expansion_once(
        self,
        client: TestClient,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        scoped: bool,
    ) -> None:
        samples = np.arange(8_000, dtype=np.int16)
        sf.write(dataset_dir / "expanded.wav", samples, 8_000)
        recording = await api.datasets.register_recording(
            session, dataset, "expanded.wav", time_expansion=2
        )
        await session.commit()

        response = client.get(
            _audio_url("stream", recording, dataset if scoped else None),
            params={
                "recording_uuid": str(recording.uuid),
                "start_time": 0.125,
                "end_time": 0.25,
            },
            headers={"Range": "bytes=0-"},
        )

        assert response.status_code == 206
        assert response.headers["Content-Range"] == "bytes 0-4043/4044"
        decoded, rate = sf.read(BytesIO(response.content), dtype="int16")
        assert rate == 16_000
        np.testing.assert_array_equal(decoded, samples[2_000:4_000])

    def test_returns_not_found_for_unbound_recording(
        self, client: TestClient, recording: schemas.Recording
    ) -> None:
        response = client.get(
            _audio_url("stream", recording, None),
            params={"recording_uuid": str(recording.uuid)},
            headers={"Range": "bytes=0-"},
        )
        assert response.status_code == 404


class TestDownloadRecordingAudio:
    @pytest.mark.parametrize(
        "scoped", [False, True], ids=["global", "dataset"]
    )
    def test_downloads_original_audio_with_default_options(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
        scoped: bool,
    ) -> None:
        expected, expected_rate = sf.read(dataset_dir / "test_audio.wav")
        response = client.get(
            _audio_url(
                "download", dataset_recording, dataset if scoped else None
            ),
            params=None
            if scoped
            else {"recording_uuid": str(dataset_recording.uuid)},
        )

        assert response.status_code == 200
        assert response.headers["Content-Type"] == "audio/wav"
        assert response.headers["Content-Disposition"] == (
            f"attachment; filename={dataset_recording.uuid}.wav"
        )
        decoded, rate = sf.read(BytesIO(response.content))
        assert rate == expected_rate
        np.testing.assert_array_equal(decoded, expected)


class TestDownloadDatasetRecordingAudio:
    async def test_resamples_and_filters_bound_audio(
        self,
        client: TestClient,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
    ) -> None:
        time = np.arange(16_000) / 16_000
        passband = 0.3 * np.sin(2 * np.pi * 200 * time)
        stopband = 0.3 * np.sin(2 * np.pi * 2_000 * time)
        sf.write(dataset_dir / "tones.wav", passband + stopband, 16_000)
        # Metadata is created through the binding; the download uses that binding.
        recording = await api.datasets.register_recording(
            session, dataset, "tones.wav"
        )
        await session.commit()

        response = client.get(
            _audio_url("download", recording, dataset),
            params={"resample": True, "samplerate": 8_000, "high_freq": 1_000},
        )

        assert response.status_code == 200
        assert response.headers["Content-Disposition"] == (
            f"attachment; filename={recording.uuid}.wav"
        )
        decoded, rate = sf.read(BytesIO(response.content))
        assert rate == 8_000
        assert decoded.shape == (8_000,)
        middle = slice(2_000, 6_000)
        np.testing.assert_allclose(
            decoded[middle], passband[::2][middle], atol=0.005
        )

    def test_returns_not_found_when_bound_file_is_missing(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        (dataset_dir / "test_audio.wav").unlink()

        response = client.get(
            _audio_url("download", dataset_recording, dataset)
        )

        assert response.status_code == 404

    def test_returns_service_unavailable_when_storage_is_unavailable(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        dataset_dir.rename(dataset_dir.with_name("unmounted"))

        response = client.get(
            _audio_url("download", dataset_recording, dataset)
        )

        assert response.status_code == 503
