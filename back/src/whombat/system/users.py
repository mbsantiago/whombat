"""User Management."""

from uuid import UUID

from fastapi import Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import BaseUserManager, UUIDIDMixin, exceptions
from fastapi_users import schemas as fastapi_users_schemas
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from sqlalchemy import false, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import models
from whombat.schemas.users import UserCreate as PublicUserCreate
from whombat.schemas.users import UserCreateForManager

__all__ = [
    "UserDatabase",
    "UserManager",
]

# TODO: Manage this secret better and make it cryptographically secure
SECRET = "SECRET"
FIRST_USER_LOCK_KEY = 1464351053


class UserDatabase(SQLAlchemyUserDatabase):
    """FastAPIUsers database class with SQLAlchemy."""

    async def has_user(self) -> bool:
        """Check if the database has a user.

        Returns
        -------
        bool
            True if the database has a user, False otherwise.
        """
        statement = select(self.user_table)
        return (await self.session.execute(statement)).first() is not None

    async def get_by_username(self, username: str) -> models.User | None:
        """Get a user by username.

        Parameters
        ----------
        username: str
            The username of the user.

        Returns
        -------
        User
            The user object.

        Raises
        ------
        UserNotExists
            If the user does not exist.
        """
        statement = select(self.user_table).where(
            self.user_table.username == username
        )
        return await self._get_user(statement)


class UserManager(
    UUIDIDMixin,
    BaseUserManager[models.User, UUID],
):
    """UserManager class.

    This class is used to manage users in the database. It is a subclass of the
    BaseUserManager class from the fastapi-users package.
    """

    user_db: UserDatabase  # type: ignore

    def __init__(
        self,
        *args,
        reset_password_token_secret: str = SECRET,
        verification_token_secret: str = SECRET,
        **kwargs,
    ):
        """Initialize the UserManager class."""
        super().__init__(*args, **kwargs)
        self.reset_password_token_secret = reset_password_token_secret
        self.verification_token_secret = verification_token_secret

    async def create(
        self,
        user_create: fastapi_users_schemas.BaseUserCreate | PublicUserCreate,
        safe: bool = False,
        request: Request | None = None,
    ) -> models.User:
        """Create an account, making public signup's first account an admin."""
        if isinstance(user_create, fastapi_users_schemas.BaseUserCreate):
            user_data = (
                user_create.create_update_dict()
                if safe
                else user_create.create_update_dict_superuser()
            )
        else:
            user_data = user_create.create_update_dict()
        manager_user_create = UserCreateForManager(**user_data)

        if safe:
            await self._lock_first_user_creation()
            if not await self.user_db.has_user():
                user_data = manager_user_create.create_update_dict()
                user_data.update(is_active=True, is_superuser=True)
                manager_user_create = UserCreateForManager(**user_data)
                safe = False

        return await super().create(
            manager_user_create,
            safe=safe,
            request=request,
        )

    async def create_first_user(
        self,
        user_create: PublicUserCreate,
    ) -> models.User | None:
        """Create the first account as an administrator, if none exists."""
        await self._lock_first_user_creation()
        if await self.user_db.has_user():
            return None

        first_user = UserCreateForManager(
            **user_create.create_update_dict(),
            is_active=True,
            is_superuser=True,
        )
        return await super().create(first_user, safe=False)

    async def _lock_first_user_creation(self) -> None:
        """Serialize first-user checks until the account transaction commits."""
        session = self.user_db.session
        dialect = session.get_bind().dialect.name

        if dialect == "postgresql":
            await session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": FIRST_USER_LOCK_KEY},
            )
            return

        if dialect == "sqlite":
            # SQLite serializes writers; this no-op update starts that lock.
            await session.execute(
                update(models.User)
                .where(false())
                .values(is_active=models.User.is_active)
            )

    async def get_by_username(self, username: str) -> models.User:
        """Get a user by username.

        Parameters
        ----------
        username: str
            The username of the user.

        Returns
        -------
        User
            The user object.

        Raises
        ------
        UserNotExists
            If the user does not exist.
        """
        user = await self.user_db.get_by_username(username)
        if not user:
            raise exceptions.UserNotExists()
        return user

    async def authenticate(
        self, credentials: OAuth2PasswordRequestForm
    ) -> models.User | None:
        """Authenticate a user.

        Parameters
        ----------
        credentials: OAuth2PasswordRequestForm
            The user credentials.

        Returns
        -------
        User
            The user object.

        Raises
        ------
        ValueError
            If the username or password is incorrect.
        """
        try:
            user = await self.get_by_username(credentials.username)
        except exceptions.UserNotExists:
            # Run the hasher to mitigate timing attack
            # Inspired from Django: https://code.djangoproject.com/ticket/20760
            self.password_helper.hash(credentials.password)
            return None

        (
            verified,
            updated_password_hash,
        ) = self.password_helper.verify_and_update(
            credentials.password, user.hashed_password
        )

        if not verified:
            return None

        # Update password hash to a more robust one if needed
        if updated_password_hash is not None:
            await self.user_db.update(
                user, {"hashed_password": updated_password_hash}
            )

        return user


async def is_first_user(session: AsyncSession) -> bool:
    """Check if this is the first user.

    Returns
    -------
    bool
        True if the database does not have a user, False otherwise.
    """
    user_db = UserDatabase(session, models.User)
    return not (await user_db.has_user())
