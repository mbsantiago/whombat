import pytest
from fastapi.testclient import TestClient

from whombat.system import create_app
from whombat.system.settings import Settings, get_settings


@pytest.fixture
async def client(settings: Settings):
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        yield client


def test_dataset_scoped_spectrogram_route_reads_from_dataset_binding(
    client: TestClient,
    dataset,
    dataset_recording,
):
    response = client.get(
        f"/api/v1/spectrograms/datasets/{dataset.uuid}/recordings/{dataset_recording.uuid}/",
        params={"start_time": 0, "end_time": 1},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
