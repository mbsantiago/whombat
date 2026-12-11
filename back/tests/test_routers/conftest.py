from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.system import create_app
from whombat.system.settings import Settings, get_settings


@pytest.fixture(scope="session")
def _shared_app() -> tuple[FastAPI, Settings]:
    """Build the FastAPI app once per worker.

    Creating the app builds the dependency graph of every route, which costs
    far more than the rest of a typical router test. Routers capture the
    settings instance they are built with, so the app is built around a single
    instance that the ``client`` fixture refreshes for every test.
    """
    app_settings = Settings(
        db_dialect="sqlite",
        db_name=":memory:",
        open_on_startup=False,
        log_to_file=False,
        log_to_stdout=True,
    )
    return create_app(app_settings), app_settings


@pytest.fixture
async def client(
    settings: Settings,
    _shared_app: tuple[FastAPI, Settings],
):
    """Fixture to initialize the test database."""
    app, app_settings = _shared_app

    for name in Settings.model_fields:
        setattr(app_settings, name, getattr(settings, name))

    app.dependency_overrides[get_settings] = lambda: app_settings

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def cookies(client: TestClient, user: schemas.SimpleUser) -> dict[str, str]:
    """Fixture to get the cookies from a logged in user."""
    response = client.post(
        "/api/v1/auth/login",
        data={
            "username": user.username,
            "password": "password",
        },
    )

    assert response.status_code == 204
    name, value = response.headers["set-cookie"].split(";")[0].split("=")
    return {name: value}


@pytest.fixture
async def alternate_recording_dataset(
    session: AsyncSession,
    dataset_dir: Path,
    dataset_recording: schemas.Recording,
    tmp_path: Path,
) -> schemas.Dataset:
    root = tmp_path / "alternate"
    root.mkdir()
    (root / "other_audio.wav").write_bytes(
        (dataset_dir / "test_audio.wav").read_bytes()
    )
    dataset = await api.datasets.create(
        session,
        name="Alternate dataset",
        storage=schemas.DatasetStorageCreate(
            config={
                "storage_type": "local",
                "schema_version": 1,
                "base_dir": root,
            }
        ),
    )
    await api.datasets.add_recording(
        session, dataset, dataset_recording, "other_audio.wav"
    )
    await session.commit()
    return dataset
