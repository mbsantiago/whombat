"""Tests for how plugin routes are protected."""

from types import ModuleType, SimpleNamespace

import pytest
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.responses import PlainTextResponse

from whombat.plugins import add_plugin_routes


def _deny() -> None:
    raise HTTPException(status_code=401)


async def _plain_endpoint(request) -> PlainTextResponse:
    return PlainTextResponse("plain")


class _Plugin(ModuleType):
    module: SimpleNamespace


def _plugin(router: APIRouter) -> ModuleType:
    plugin = _Plugin("whombat_demo")
    plugin.module = SimpleNamespace(router=router)
    return plugin


def _add(router: APIRouter) -> TestClient:
    app = FastAPI()
    add_plugin_routes(
        app, "demo", _plugin(router), dependencies=[Depends(_deny)]
    )
    return TestClient(app)


def test_plugin_routes_apply_the_given_dependencies():
    router = APIRouter()

    @router.get("/data")
    def data() -> str:
        return "data"

    client = _add(router)

    assert client.get("/plugins/routes/demo/data").status_code == 401


def test_nested_plugin_routes_apply_the_given_dependencies():
    router = APIRouter()
    child = APIRouter()

    @child.get("/data")
    def data() -> str:
        return "data"

    router.include_router(child, prefix="/child")
    client = _add(router)

    assert client.get("/plugins/routes/demo/child/data").status_code == 401


def test_plain_starlette_routes_are_not_added_and_warn():
    router = APIRouter()
    router.add_route("/data", _plain_endpoint)

    with pytest.warns(UserWarning, match="cannot be protected"):
        client = _add(router)

    assert client.get("/plugins/routes/demo/data").status_code == 404


def test_plain_starlette_routes_in_nested_routers_are_not_added():
    router = APIRouter()
    child = APIRouter()
    child.add_route("/data", _plain_endpoint)
    router.include_router(child, prefix="/child")

    with pytest.warns(UserWarning, match="cannot be protected"):
        client = _add(router)

    assert client.get("/plugins/routes/demo/child/data").status_code == 404
