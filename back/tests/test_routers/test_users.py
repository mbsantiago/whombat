"""Tests for user-account routes."""

from types import SimpleNamespace
from typing import cast

from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi_users import exceptions as fastapi_users_exceptions

from whombat.routes.dependencies.users import get_user_manager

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


async def test_first_regular_registration_creates_an_active_non_admin(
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
    assert response.json()["is_superuser"] is False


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


def set_manager(client: TestClient, manager: object) -> None:
    async def override_manager():
        yield manager

    cast(FastAPI, client.app).dependency_overrides[get_user_manager] = (
        override_manager
    )


def manager_that_raises(error: Exception):
    async def create(*args, **kwargs):
        raise error

    return SimpleNamespace(
        user_db=SimpleNamespace(has_user=lambda: _no_users()),
        create=create,
    )


async def _no_users() -> bool:
    return False


def test_first_user_duplicate_is_conflict(client: TestClient):
    set_manager(
        client,
        manager_that_raises(fastapi_users_exceptions.UserAlreadyExists()),
    )

    response = client.post(
        "/api/v1/users/first/",
        json={
            "username": "test",
            "name": "Test",
            "email": "test@example.com",
            "password": "password1",
        },
    )

    assert response.status_code == 409


def test_first_user_invalid_password_returns_safe_validation_detail(
    client: TestClient,
):
    set_manager(
        client,
        manager_that_raises(
            fastapi_users_exceptions.InvalidPasswordException(
                reason="Password is too weak"
            )
        ),
    )

    response = client.post(
        "/api/v1/users/first/",
        json={
            "username": "test",
            "name": "Test",
            "email": "test@example.com",
            "password": "password1",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Password is too weak"


def test_first_user_unexpected_error_is_not_exposed(
    client: TestClient,
    caplog,
):
    set_manager(client, manager_that_raises(RuntimeError("database secret")))

    response = client.post(
        "/api/v1/users/first/",
        json={
            "username": "test",
            "name": "Test",
            "email": "test@example.com",
            "password": "password1",
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Could not create account."
    assert "Unexpected first user creation failure" in caplog.text
    assert "database secret" not in response.text
