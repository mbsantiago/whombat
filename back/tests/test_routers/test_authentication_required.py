"""Tests that REST routes require a signed-in user unless explicitly public."""

import pytest
from fastapi.testclient import TestClient

# Routes that must stay reachable without a session. Adding a route here is a
# deliberate decision to expose it publicly.
PUBLIC_ROUTES = {
    ("GET", "/api/v1/health"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/logout"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/forgot-password"),
    ("POST", "/api/v1/auth/reset-password"),
    ("POST", "/api/v1/auth/request-verify-token"),
    ("POST", "/api/v1/auth/verify"),
    ("POST", "/api/v1/users/first/"),
}


def _api_routes(client: TestClient) -> list[tuple[str, str]]:
    paths = client.app.openapi()["paths"]  # type: ignore
    return sorted(
        (method.upper(), path)
        for path, operations in paths.items()
        if path.startswith("/api/v1/")
        for method in operations
    )


def test_every_non_public_route_rejects_anonymous_requests(
    client: TestClient,
):
    routes = _api_routes(client)
    assert routes, "No API routes found"

    unprotected = []
    for method, path in routes:
        if (method, path) in PUBLIC_ROUTES:
            continue
        url = path.replace("{", "").replace("}", "")
        response = client.request(method, url)
        if response.status_code != 401:
            unprotected.append((method, path, response.status_code))

    assert not unprotected, (
        "These routes answer anonymous requests. Add them to the protected "
        f"router, or to PUBLIC_ROUTES if they must be public: {unprotected}"
    )


def test_public_routes_list_has_no_stale_entries(client: TestClient):
    existing = set(_api_routes(client))

    assert PUBLIC_ROUTES <= existing


@pytest.mark.parametrize("path", ["/docs", "/openapi.json"])
def test_api_docs_stay_public(client: TestClient, path: str):
    assert client.get(path).status_code == 200
