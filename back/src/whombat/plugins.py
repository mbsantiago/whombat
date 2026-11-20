"""Functions to load plugin modules."""

import importlib
import pkgutil
import warnings
from types import ModuleType
from typing import Generator, Sequence

from fastapi import APIRouter, FastAPI
from fastapi.params import Depends
from fastapi.routing import APIRoute, APIWebSocketRoute
from fastapi.staticfiles import StaticFiles

__all__ = [
    "load_plugins",
    "add_plugin_routes",
    "get_plugin_page_url",
    "plugin_has_pages",
    "add_plugin_pages",
]


def load_plugins() -> Generator[tuple[str, ModuleType], None, None]:
    """Load all plugins in the plugins directory.

    Will load all modules in the python path that start with 'whombat_'.

    Returns
    -------
    dict[str, ModuleType]
        A dictionary mapping plugin names to plugin modules.
    """
    for _, name, _ in pkgutil.iter_modules():
        if not name.startswith("whombat_"):
            continue

        try:
            module = importlib.import_module(name)
        except Exception:
            warnings.warn(
                f"Plugin {name} could not be imported.", stacklevel=2
            )
            continue

        if not hasattr(module, "__description__"):
            warnings.warn(
                f"Plugin {name} has no __description__ attribute.",
                stacklevel=2,
            )
            continue

        if not hasattr(module, "__version__"):
            warnings.warn(
                f"Plugin {name} has no __version__ attribute.", stacklevel=2
            )

        yield name[8:], module


def _find_unsupported_routes(router: APIRouter) -> list[str]:
    """Find routes whose dependencies FastAPI does not apply.

    FastAPI attaches the dependencies given to ``include_router`` only to
    routes it created itself. Plain Starlette routes (``add_route``,
    ``mount``) are forwarded as they are, so they would bypass authentication.
    """
    unsupported = []
    for route in router.routes:
        nested = getattr(route, "original_router", None)
        if isinstance(nested, APIRouter):
            unsupported.extend(_find_unsupported_routes(nested))
        elif not isinstance(route, (APIRoute, APIWebSocketRoute)):
            unsupported.append(getattr(route, "path", repr(route)))
    return unsupported


def add_plugin_routes(
    app: FastAPI,
    name: str,
    plugin: ModuleType,
    dependencies: Sequence[Depends] | None = None,
) -> None:
    """Add a plugin's route to the app.

    Parameters
    ----------
    app : FastAPI
        The base app to add the plugin's route to.
    name : str
        The name of the plugin.
    plugin : ModuleType
        The plugin module.
    dependencies : Sequence[Depends], optional
        Dependencies applied to every route of the plugin, such as the
        authentication requirement.

    Notes
    -----
    The plugin module must have a `router` attribute that is an
    `APIRouter` instance. If this attribute is not present, or is not
    an `APIRouter` instance, the plugin's routes will not be added.

    When `dependencies` are given, the routes must be created with FastAPI's
    route decorators (or `add_api_route`), because FastAPI cannot apply
    dependencies to plain Starlette routes. A router containing any other
    kind of route is not added, and a warning is issued, so that no plugin
    route can bypass authentication.
    """
    router = getattr(plugin, "router", None)
    if not isinstance(router, APIRouter):
        return
    unsupported = _find_unsupported_routes(router)
    if dependencies and unsupported:
        warnings.warn(
            f"Plugin {name} was not added because its routes {unsupported} "
            "are not FastAPI routes and cannot be protected by authentication. "
            "Register them with FastAPI route decorators or add_api_route.",
            stacklevel=2,
        )
        return
    app.include_router(
        router,
        prefix=f"/plugins/routes/{name}",
        dependencies=dependencies,
    )


def get_plugin_page_url(name: str) -> str:
    """Get the URL of a plugin's page.

    Parameters
    ----------
    name : str
        The name of the plugin.

    Returns
    -------
    str
        The URL of the plugin's page.
    """
    return f"/plugins/pages/{name}/"


def plugin_has_pages(plugin: ModuleType) -> bool:
    """Check if a plugin has pages.

    Parameters
    ----------
    plugin : ModuleType
        The plugin module.

    Returns
    -------
    bool
        True if the plugin has pages, False otherwise.

    Notes
    -----
    The plugin module must have a `has_pages` attribute that is `True`.
    If this is the case it is assumed that the plugin has a `statics`
    directory that contains the plugin's pages.
    """
    return bool(getattr(plugin, "has_pages", False))


def add_plugin_pages(app: FastAPI, name: str, plugin: ModuleType) -> None:
    """Add a plugin's pages to the app.

    Parameters
    ----------
    app : FastAPI
        The base app to add the plugin's pages to.
    name : str
        The name of the plugin.
    plugin : ModuleType
        The plugin module.

    Notes
    -----
    The plugin module must have a `has_pages` attribute that is `True`.
    If this is the case it is assumed that the plugin has a `statics`
    directory that contains the plugin's pages. This directory is
    mounted to the app's static files.
    """
    if not plugin_has_pages(plugin):
        return

    app.mount(
        get_plugin_page_url(name),
        StaticFiles(packages=[(plugin.__name__, "statics")], html=True),
        name=f"{name}",
    )
