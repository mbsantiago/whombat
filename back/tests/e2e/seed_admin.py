"""Create the administrator used by frontend end-to-end tests."""

import asyncio

from whombat import api, exceptions, schemas
from whombat.system.database import init_database
from whombat.system.settings import get_settings


async def seed_admin() -> None:
    """Initialize the test database and ensure its administrator exists."""
    settings = get_settings()
    await init_database(settings)

    async with api.create_session(settings=settings) as session:
        try:
            admin = await api.users.get_by_username(session, "e2e-admin")
        except exceptions.NotFoundError:
            await api.users.create(
                session,
                username="e2e-admin",
                password="AdminPassword123",
                email="e2e-admin@example.org",
                is_active=True,
                is_superuser=True,
            )
        else:
            await api.users.update(
                session,
                admin,
                schemas.UserUpdate(
                    password="AdminPassword123",
                    is_active=True,
                    is_superuser=True,
                ),
            )

        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed_admin())
