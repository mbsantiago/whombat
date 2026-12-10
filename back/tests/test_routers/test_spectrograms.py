"""HTTP tests for spectrogram rendering from recording bindings."""

from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas


@pytest.fixture(autouse=True)
def _signed_in(client: TestClient, cookies: dict[str, str]) -> None:
    """Send the session cookie with every request in this module."""
    client.cookies.update(cookies)


class TestGetSpectrogram:
    @pytest.mark.parametrize(
        "scoped", [False, True], ids=["global", "dataset"]
    )
    def test_returns_png_with_default_options(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        scoped: bool,
    ) -> None:
        url = "/api/v1/spectrograms/"
        params: dict[str, str | float] = {"start_time": 0, "end_time": 0.1}
        if scoped:
            url += (
                f"datasets/{dataset.uuid}/recordings/{dataset_recording.uuid}/"
            )
        else:
            params["recording_uuid"] = str(dataset_recording.uuid)

        response = client.get(url, params=params)

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        with Image.open(BytesIO(response.content)) as image:
            assert image.format == "PNG"
            image.load()

    @pytest.mark.parametrize(
        "scoped", [False, True], ids=["global", "dataset"]
    )
    async def test_renders_low_frequencies_at_the_bottom_after_resampling(
        self,
        client: TestClient,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        scoped: bool,
    ) -> None:
        time = np.arange(1_600) / 16_000
        sf.write(
            dataset_dir / "tone.wav",
            0.5 * np.sin(2 * np.pi * 400 * time),
            16_000,
        )
        recording = await api.datasets.register_recording(
            session, dataset, "tone.wav"
        )
        await session.commit()
        url = "/api/v1/spectrograms/"
        if scoped:
            url += f"datasets/{dataset.uuid}/recordings/{recording.uuid}/"

        response = client.get(
            url,
            params={
                "recording_uuid": str(recording.uuid),
                "start_time": 0,
                "end_time": 0.1,
                "resample": True,
                "samplerate": 8_000,
                "pcen": False,
            },
        )

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        with Image.open(BytesIO(response.content)) as image:
            assert image.size == (9, 101)
            column = np.asarray(image)[:, 4, 0]
            assert (
                column.argmax() == 90
            )  # 400 Hz is bin 10 of 101, flipped vertically.
            assert column[90] == 255

    def test_renders_short_silent_clip_as_a_dark_single_column(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        response = client.get(
            f"/api/v1/spectrograms/datasets/{dataset.uuid}/recordings/{dataset_recording.uuid}/",
            params={"start_time": -0.01, "end_time": 0, "min_dB": -300},
        )

        assert response.status_code == 200
        with Image.open(BytesIO(response.content)) as image:
            assert image.width == 1
            np.testing.assert_array_equal(np.asarray(image)[..., :3], 0)
