"""HTTP REST routes for administrator user-management operations."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from whombat import api, exceptions, models, schemas
from whombat.routes.dependencies.auth import get_users_api
from whombat.routes.dependencies.session import Session
from whombat.routes.dependencies.settings import WhombatSettings

__all__ = ["get_admin_users_router"]


def get_admin_users_router(settings: WhombatSettings) -> APIRouter:
    """Create routes for authenticated administrators to manage accounts.

    Parameters
    ----------
    settings
        Whombat settings used to configure authentication.

    Returns
    -------
    APIRouter
        The admin user-management routes.
    """
    router = APIRouter()
    current_admin = get_users_api(settings).current_user(
        active=True,
        superuser=True,
    )

    @router.get("/", response_model=list[schemas.SimpleUser])
    async def list_users(
        session: Session,
        _admin: Annotated[models.User, Depends(current_admin)],
        search: Annotated[str | None, Query()] = None,
    ) -> list[schemas.SimpleUser]:
        """List users, optionally matching a partial search string."""
        return await api.users.search(session, query=search)

    @router.post(
        "/",
        response_model=schemas.SimpleUser,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_user(
        data: schemas.AdminUserCreate,
        session: Session,
        _admin: Annotated[models.User, Depends(current_admin)],
    ) -> schemas.SimpleUser:
        """Create an active, non-admin account."""
        try:
            user = await api.users.create(
                session,
                username=data.username,
                password=data.password,
                email=data.email,
                name=data.name,
                is_active=True,
                is_superuser=False,
            )
        except exceptions.UserAlreadyExists as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this username or email already exists.",
            ) from error

        await session.commit()
        return user

    @router.put("/{user_id}/password", response_model=schemas.SimpleUser)
    async def replace_password(
        user_id: UUID,
        data: schemas.AdminUserPasswordUpdate,
        session: Session,
        _admin: Annotated[models.User, Depends(current_admin)],
    ) -> schemas.SimpleUser:
        """Set a replacement password for an account."""
        user = await _get_user_or_404(session, user_id)
        updated_user = await api.users.update(
            session,
            user,
            schemas.UserUpdate(password=cast(str, data.password)),
        )
        await session.commit()
        return updated_user

    @router.patch("/{user_id}/status", response_model=schemas.SimpleUser)
    async def set_user_status(
        user_id: UUID,
        data: schemas.AdminUserStatusUpdate,
        session: Session,
        _admin: Annotated[models.User, Depends(current_admin)],
    ) -> schemas.SimpleUser:
        """Activate an account or deactivate a non-admin account."""
        user = await _get_user_or_404(session, user_id)
        if data.is_active is False and user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Administrator accounts cannot be deactivated.",
            )

        updated_user = await api.users.update(
            session,
            user,
            schemas.UserUpdate(is_active=cast(bool, data.is_active)),
        )
        await session.commit()
        return updated_user

    @router.patch(
        "/{user_id}/administrator", response_model=schemas.SimpleUser
    )
    async def set_user_administrator_status(
        user_id: UUID,
        data: schemas.AdminUserAdminUpdate,
        session: Session,
        admin: Annotated[models.User, Depends(current_admin)],
    ) -> schemas.SimpleUser:
        """Promote an active user or allow an admin to demote themselves."""
        user = await _get_user_or_404(session, user_id)
        is_superuser = cast(bool, data.is_superuser)

        if is_superuser and not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reactivate the user before promoting them.",
            )
        if not is_superuser and user.is_superuser and user.id != admin.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Administrators can only demote themselves.",
            )
        if not is_superuser and user.id == admin.id:
            active_admin_count = await api.users.count_active_admins(session)
            if active_admin_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="The installation must have at least one active administrator.",
                )

        updated_user = await api.users.update(
            session,
            user,
            schemas.UserUpdate(is_superuser=is_superuser),
        )
        await session.commit()
        return updated_user

    return router


async def _get_user_or_404(
    session: Session,
    user_id: UUID,
) -> schemas.SimpleUser:
    """Load a user or raise an HTTP 404 response.

    Parameters
    ----------
    session
        The database session to use.
    user_id
        The account identifier.

    Returns
    -------
    schemas.SimpleUser
        The requested account.

    Raises
    ------
    HTTPException
        If no account has the requested identifier.
    """
    try:
        return await api.users.get(session, user_id)
    except exceptions.NotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        ) from error
