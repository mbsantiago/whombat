"""REST API routes for administrator operations."""

from fastapi import APIRouter

from whombat.routes.admin.users import get_admin_users_router
from whombat.routes.dependencies.settings import WhombatSettings

__all__ = ["get_admin_router"]


def get_admin_router(settings: WhombatSettings) -> APIRouter:
    """Create the root router for administrator REST endpoints.

    Parameters
    ----------
    settings
        Whombat settings used to configure authentication.

    Returns
    -------
    APIRouter
        The administrator router with its resource subrouters.
    """
    router = APIRouter()
    router.include_router(
        get_admin_users_router(settings),
        prefix="/users",
        tags=["Admin Users"],
    )
    return router
