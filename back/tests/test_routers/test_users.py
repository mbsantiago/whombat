"""Tests for user-account routes."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

FIRST_USER_URL = "/api/v1/users/first/"


def first_user_payload(username: str, email: str) -> dict[str, object]:
    return {
        "username": username,
        "email": email,
        "name": "Instance Administrator",
        "password": "Password123",
    }


async def test_first_user_is_an_active_admin_who_can_access_admin_routes(
    client: TestClient,
):
    response = client.post(
        FIRST_USER_URL,
        json=first_user_payload("first_admin", "first-admin@example.org"),
    )

    assert response.status_code == 200, response.text
    created_user = response.json()
    assert created_user["is_active"] is True
    assert created_user["is_superuser"] is True

    login = client.post(
        "/api/v1/auth/login",
        data={"username": "first_admin", "password": "Password123"},
    )
    assert login.status_code == 204, login.text
    cookie_name, cookie_value = (
        login.headers["set-cookie"]
        .split(";", maxsplit=1)[0]
        .split("=", maxsplit=1)
    )

    admin_users = client.get(
        "/api/v1/admin/users/",
        cookies={cookie_name: cookie_value},
    )

    assert admin_users.status_code == 200, admin_users.text
    assert len(admin_users.json()) == 1
    assert admin_users.json()[0]["is_superuser"] is True


async def test_first_user_route_rejects_creation_after_a_user_exists(
    client: TestClient,
):
    first_response = client.post(
        FIRST_USER_URL,
        json=first_user_payload("first_admin", "first-admin@example.org"),
    )
    assert first_response.status_code == 200, first_response.text

    second_response = client.post(
        FIRST_USER_URL,
        json=first_user_payload("second_admin", "second-admin@example.org"),
    )

    assert second_response.status_code == 401
    assert (
        second_response.json()["detail"]
        == "A first user has already been created."
    )


async def test_first_regular_registration_creates_an_active_admin(
    client: TestClient,
):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": "first_user",
            "email": "first@example.org",
            "password": "Password123",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["is_active"] is True
    assert response.json()["is_superuser"] is True


async def test_concurrent_first_account_routes_create_one_admin(
    client: TestClient,
):
    with ThreadPoolExecutor(max_workers=2) as executor:
        first_user = executor.submit(
            client.post,
            FIRST_USER_URL,
            json=first_user_payload("first_admin", "first-admin@example.org"),
        )
        registration = executor.submit(
            client.post,
            "/api/v1/auth/register",
            json={
                "username": "registered_user",
                "email": "registered@example.org",
                "password": "Password123",
            },
        )
        first_response = first_user.result()
        registration_response = registration.result()

    assert registration_response.status_code == 201, registration_response.text
    if first_response.status_code == 200:
        assert first_response.json()["is_superuser"] is True
        assert registration_response.json()["is_superuser"] is False
    else:
        assert first_response.status_code == 401
        assert registration_response.json()["is_superuser"] is True


async def test_regular_registration_after_setup_creates_non_admin(
    client: TestClient,
):
    first_user = client.post(
        FIRST_USER_URL,
        json=first_user_payload("first_admin", "first-admin@example.org"),
    )
    assert first_user.status_code == 200, first_user.text

    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": "regular_user",
            "email": "regular@example.org",
            "password": "Password123",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["is_active"] is True
    assert response.json()["is_superuser"] is False
