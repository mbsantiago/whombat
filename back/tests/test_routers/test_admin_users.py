"""Tests for the administrator user-management API."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas

ADMIN_USERS_URL = "/api/v1/admin/users/"


async def _login(
    client: TestClient,
    username: str,
    password: str = "password",
) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        data={"username": username, "password": password},
    )
    assert response.status_code == 204
    name, value = response.headers["set-cookie"].split(";")[0].split("=")
    return {name: value}


async def _create_admin(session: AsyncSession) -> schemas.SimpleUser:
    user = await api.users.create(
        session,
        username="admin",
        password="password",
        email="admin@whombat.com",
        is_superuser=True,
    )
    await session.commit()
    return user


def _assert_forbidden_admin_request(
    client: TestClient,
    cookies: dict[str, str],
    method: str,
    path: str,
    body: dict,
) -> None:
    response = client.request(method, path, json=body, cookies=cookies)
    assert response.status_code == 403


class TestListUsers:
    async def test_admin_user_list_requires_authentication(
        self, client: TestClient
    ):
        response = client.get(ADMIN_USERS_URL)

        assert response.status_code == 401

    async def test_non_admin_cannot_list_admin_users(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ):
        response = client.get(ADMIN_USERS_URL, cookies=cookies)

        assert response.status_code == 403

    async def test_admin_can_search_users_case_insensitively(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        await api.users.create(
            session,
            username="forest_bird",
            password="password",
            email="bird@example.com",
            name="Forest Bird",
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.get(
            ADMIN_USERS_URL,
            params={"search": "FOREST"},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        users = response.json()
        assert len(users) == 1
        assert users[0]["username"] == "forest_bird"
        assert users[0]["is_active"] is True
        assert users[0]["is_superuser"] is False
        assert "hashed_password" not in users[0]


class TestCreateUser:
    async def test_admin_can_create_active_non_admin_user(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        cookies = await _login(client, "admin")

        response = client.post(
            ADMIN_USERS_URL,
            json={
                "username": "new_user",
                "name": "New User",
                "email": "new@example.com",
                "password": "Password123",
                "password_confirm": "Password123",
            },
            cookies=cookies,
        )

        assert response.status_code == 201, response.text
        created = response.json()
        assert created["username"] == "new_user"
        assert created["is_active"] is True
        assert created["is_superuser"] is False
        assert "hashed_password" not in created
        assert (
            client.post(
                "/api/v1/auth/login",
                data={"username": "new_user", "password": "Password123"},
            ).status_code
            == 204
        )

    async def test_admin_cannot_create_an_account_as_an_admin(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        cookies = await _login(client, "admin")

        response = client.post(
            ADMIN_USERS_URL,
            json={
                "username": "new_admin",
                "name": "New Admin",
                "email": "new-admin@example.com",
                "password": "Password123",
                "password_confirm": "Password123",
                "is_superuser": True,
            },
            cookies=cookies,
        )

        assert response.status_code == 422

    async def test_non_admin_cannot_create_user(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ):
        _assert_forbidden_admin_request(
            client,
            cookies,
            "post",
            ADMIN_USERS_URL,
            {
                "username": "x",
                "name": "X",
                "email": "x@example.com",
                "password": "Password123",
                "password_confirm": "Password123",
            },
        )

    @pytest.mark.parametrize(
        ("username", "email"),
        [
            ("existing", "new@example.com"),
            ("new_user", "existing@example.com"),
        ],
    )
    async def test_admin_cannot_create_duplicate_identity(
        self,
        client: TestClient,
        session: AsyncSession,
        username: str,
        email: str,
    ):
        await _create_admin(session)
        await api.users.create(
            session,
            username="existing",
            password="password",
            email="existing@example.com",
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.post(
            ADMIN_USERS_URL,
            json={
                "username": username,
                "name": "Duplicate User",
                "email": email,
                "password": "Password123",
                "password_confirm": "Password123",
            },
            cookies=cookies,
        )

        assert response.status_code == 409

    async def test_admin_creation_rejects_weak_password(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        cookies = await _login(client, "admin")

        response = client.post(
            ADMIN_USERS_URL,
            json={
                "username": "new_user",
                "name": "New User",
                "email": "new@example.com",
                "password": "weak",
                "password_confirm": "weak",
            },
            cookies=cookies,
        )

        assert response.status_code == 422

    async def test_admin_creation_rejects_mismatched_password_confirmation(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        cookies = await _login(client, "admin")

        response = client.post(
            ADMIN_USERS_URL,
            json={
                "username": "new_user",
                "name": "New User",
                "email": "new@example.com",
                "password": "Password123",
                "password_confirm": "Different123",
            },
            cookies=cookies,
        )

        assert response.status_code == 422


class TestDefaultUserRoutes:
    async def test_default_users_route_does_not_expose_admin_mutations(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        admin = await _create_admin(session)
        target = await api.users.create(
            session,
            username="target",
            password="password",
            email="target@example.com",
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.delete(
            f"/api/v1/users/{target.id}",
            cookies=cookies,
        )

        assert response.status_code in {404, 405}
        assert await api.users.get(session, target.id)
        assert admin.is_superuser is True

        patch_response = client.patch(
            f"/api/v1/users/{target.id}",
            json={"is_superuser": True},
            cookies=cookies,
        )
        assert patch_response.status_code in {404, 405}


class TestReplacePassword:
    async def test_admin_can_replace_a_users_password(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        target = await api.users.create(
            session,
            username="target",
            password="password",
            email="target@example.com",
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.put(
            f"{ADMIN_USERS_URL}{target.id}/password",
            json={"password": "NewPassword123"},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert (
            client.post(
                "/api/v1/auth/login",
                data={"username": "target", "password": "password"},
            ).status_code
            != 204
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                data={"username": "target", "password": "NewPassword123"},
            ).status_code
            == 204
        )

    async def test_non_admin_cannot_replace_password(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ):
        _assert_forbidden_admin_request(
            client,
            cookies,
            "put",
            f"{ADMIN_USERS_URL}00000000-0000-0000-0000-000000000000/password",
            {"password": "Password123"},
        )

    async def test_admin_password_replacement_rejects_weak_password(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        target = await api.users.create(
            session,
            username="target",
            password="password",
            email="target@example.com",
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.put(
            f"{ADMIN_USERS_URL}{target.id}/password",
            json={"password": "weak"},
            cookies=cookies,
        )

        assert response.status_code == 422


class TestUserStatus:
    async def test_admin_can_deactivate_a_non_admin_user(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        target = await api.users.create(
            session,
            username="target",
            password="password",
            email="target@example.com",
        )
        await session.commit()
        target_cookies = await _login(client, "target")
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{target.id}/status",
            json={"is_active": False},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["is_active"] is False
        assert (
            client.get("/api/v1/users/me", cookies=target_cookies).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                data={"username": "target", "password": "password"},
            ).status_code
            != 204
        )

    async def test_admin_can_reactivate_a_non_admin_user(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        target = await api.users.create(
            session,
            username="inactive_user",
            password="password",
            email="inactive@example.com",
            is_active=False,
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{target.id}/status",
            json={"is_active": True},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["is_active"] is True
        assert (
            client.post(
                "/api/v1/auth/login",
                data={"username": "inactive_user", "password": "password"},
            ).status_code
            == 204
        )

    async def test_admin_can_reactivate_an_inactive_admin(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        inactive_admin = await api.users.create(
            session,
            username="inactive_admin",
            password="password",
            email="inactive-admin@example.com",
            is_active=False,
            is_superuser=True,
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{inactive_admin.id}/status",
            json={"is_active": True},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["is_active"] is True
        assert response.json()["is_superuser"] is True

    async def test_admin_cannot_deactivate_another_admin(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        another_admin = await api.users.create(
            session,
            username="another_admin",
            password="password",
            email="another-admin@example.com",
            is_superuser=True,
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{another_admin.id}/status",
            json={"is_active": False},
            cookies=cookies,
        )

        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == "Administrator accounts cannot be deactivated."
        )

    async def test_non_admin_cannot_change_user_status(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ):
        _assert_forbidden_admin_request(
            client,
            cookies,
            "patch",
            f"{ADMIN_USERS_URL}00000000-0000-0000-0000-000000000000/status",
            {"is_active": False},
        )


class TestAdministratorStatus:
    async def test_admin_cannot_demote_another_admin(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        another_admin = await api.users.create(
            session,
            username="another_admin",
            password="password",
            email="another-admin@example.com",
            is_superuser=True,
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{another_admin.id}/administrator",
            json={"is_superuser": False},
            cookies=cookies,
        )

        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == "Administrators can only demote themselves."
        )

    async def test_last_active_admin_cannot_demote_themselves(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        admin = await _create_admin(session)
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{admin.id}/administrator",
            json={"is_superuser": False},
            cookies=cookies,
        )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "The installation must have at least one active administrator."
        )

    async def test_admin_can_demote_themselves_when_another_admin_remains(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        admin = await _create_admin(session)
        await api.users.create(
            session,
            username="another_admin",
            password="password",
            email="another-admin@example.com",
            is_superuser=True,
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{admin.id}/administrator",
            json={"is_superuser": False},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["is_superuser"] is False

    async def test_non_admin_cannot_change_administrator_status(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ):
        _assert_forbidden_admin_request(
            client,
            cookies,
            "patch",
            f"{ADMIN_USERS_URL}00000000-0000-0000-0000-000000000000/administrator",
            {"is_superuser": True},
        )

    async def test_admin_can_promote_an_active_non_admin(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        target = await api.users.create(
            session,
            username="target",
            password="password",
            email="target@example.com",
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{target.id}/administrator",
            json={"is_superuser": True},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["is_superuser"] is True

    async def test_admin_must_reactivate_a_user_before_promoting_them(
        self,
        client: TestClient,
        session: AsyncSession,
    ):
        await _create_admin(session)
        target = await api.users.create(
            session,
            username="inactive_user",
            password="password",
            email="inactive@example.com",
            is_active=False,
        )
        await session.commit()
        cookies = await _login(client, "admin")

        response = client.patch(
            f"{ADMIN_USERS_URL}{target.id}/administrator",
            json={"is_superuser": True},
            cookies=cookies,
        )

        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == "Reactivate the user before promoting them."
        )
