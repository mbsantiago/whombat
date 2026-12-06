from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whombat.system import create_app
from whombat.system.settings import Settings


@pytest.fixture
async def static_client(
    test_settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    package_root = tmp_path / "whombat"
    statics_dir = package_root / "statics"
    user_guide_dir = package_root / "user_guide"
    statics_dir.mkdir(parents=True)
    user_guide_dir.mkdir()
    (statics_dir / "index.html").write_text("app shell")
    (statics_dir / "app.js").write_text("app script")

    monkeypatch.setattr("whombat.system.app.routes.ROOT_DIR", package_root)
    app = create_app(test_settings)

    with TestClient(app) as client:
        yield client


def test_frontend_serves_spa_routes(static_client: TestClient):
    response = static_client.get(
        "/projects/123",
        headers={"accept": "text/html"},
    )

    assert response.status_code == 200
    assert response.text == "app shell"


def test_frontend_serves_existing_assets(static_client: TestClient):
    response = static_client.get("/app.js")

    assert response.status_code == 200
    assert response.text == "app script"


def test_frontend_does_not_fallback_for_missing_assets(
    static_client: TestClient,
):
    response = static_client.get("/missing.js")

    assert response.status_code == 404
