"""Test the database API module."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, schemas


class TestCreateUser:
    async def test_create_user(self, session: AsyncSession):
        """Test creating a user."""
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="foo@bar.com",
        )

        assert isinstance(user, schemas.SimpleUser)
        assert user.username == "test"
        assert user.email == "foo@bar.com"

    async def test_create_user_with_is_superuser(self, session: AsyncSession):
        """Test creating a user with is_superuser set to True."""
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="foo@gmail.com",
            is_superuser=True,
        )

        assert isinstance(user, schemas.SimpleUser)
        assert user.username == "test"
        assert user.email == "foo@gmail.com"
        assert user.is_superuser is True

    @pytest.mark.parametrize(
        ("username", "email"),
        [
            ("existing", "new@example.com"),
            ("new_user", "existing@example.com"),
        ],
    )
    async def test_create_user_raises_for_duplicate_identity(
        self,
        session: AsyncSession,
        username: str,
        email: str,
    ):
        await api.users.create(
            session,
            username="existing",
            password="password",
            email="existing@example.com",
        )

        with pytest.raises(exceptions.UserAlreadyExists):
            await api.users.create(
                session,
                username=username,
                password="password",
                email=email,
            )


class TestGetUserByUsername:
    async def test_get_user_by_username(self, session: AsyncSession):
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="foo@gmail.com",
        )

        queried_user = await api.users.get_by_username(
            session,
            username="test",
        )

        assert queried_user.id == user.id

    async def test_raises_not_found_when_getting_user_by_username(
        self,
        session: AsyncSession,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await api.users.get_by_username(session, username="test")


class TestGetUser:
    async def test_get_user_by_id(self, session: AsyncSession):
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="foo@gmail.com",
        )

        queried_user = await api.users.get(session, user.id)

        assert user == queried_user

    async def test_raises_not_found_when_getting_user_by_id(
        self,
        session: AsyncSession,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await api.users.get(session, uuid.uuid4())


class TestGetUserByEmail:
    async def test_get_user_by_email(self, session: AsyncSession):
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="foo@bar.com",
        )

        queried_user = await api.users.get_by_email(
            session,
            email="foo@bar.com",
        )

        assert user == queried_user

    async def test_raises_not_found_when_getting_user_by_email(
        self,
        session: AsyncSession,
    ):
        with pytest.raises(exceptions.NotFoundError):
            await api.users.get_by_email(session, email="foo@bar.com")


class TestGetManyUsers:
    async def test_get_all_users(self, session: AsyncSession):
        await api.users.create(
            session=session,
            username="test",
            password="test",
            email="test1@whombat.com",
        )
        await api.users.create(
            session=session,
            username="test2",
            password="test",
            email="test2@whombat.com",
        )

        users, _ = await api.users.get_many(session=session)

        assert len(users) == 2
        assert all(isinstance(user, schemas.SimpleUser) for user in users)

        users, _ = await api.users.get_many(session=session, limit=1)

        assert len(users) == 1
        assert users[0].username == "test2"

        users, _ = await api.users.get_many(session=session, offset=1)

        assert len(users) == 1
        assert users[0].username == "test"


class TestUpdateUser:
    async def test_update_user(self, session: AsyncSession):
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="test@whombat.com",
        )

        updated_user = await api.users.update(
            session,
            user,
            data=schemas.UserUpdate(email="foo@whombat.com"),
        )

        assert updated_user.email == "foo@whombat.com"
        queried_user = await api.users.get(session, user.id)
        assert queried_user.email == "foo@whombat.com"


class TestDeleteUser:
    async def test_delete_user(self, session: AsyncSession):
        user = await api.users.create(
            session=session,
            username="test",
            password="test",
            email="foo@whombat.com",
        )

        await api.users.get(session, user.id)
        await api.users.delete(session, user)

        with pytest.raises(exceptions.NotFoundError):
            await api.users.get(session, user.id)


class TestSearchUsers:
    async def test_search_users_matches_case_insensitive_partial_name(
        self,
        session: AsyncSession,
    ):
        await api.users.create(
            session,
            username="forest_bird",
            password="password",
            email="bird@example.com",
            name="Forest Bird",
        )

        users = await api.users.search(session, query="FOREST")

        assert [user.username for user in users] == ["forest_bird"]


class TestCountActiveAdmins:
    async def test_count_active_admins_excludes_inactive_admins_and_regular_users(
        self,
        session: AsyncSession,
    ):
        await api.users.create(
            session,
            username="active_admin",
            password="password",
            email="active-admin@example.com",
            is_superuser=True,
        )
        await api.users.create(
            session,
            username="inactive_admin",
            password="password",
            email="inactive-admin@example.com",
            is_superuser=True,
            is_active=False,
        )
        await api.users.create(
            session,
            username="regular_user",
            password="password",
            email="regular-user@example.com",
        )

        assert await api.users.count_active_admins(session) == 1
