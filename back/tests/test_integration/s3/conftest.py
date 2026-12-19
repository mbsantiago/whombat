"""Shared fixtures for S3 integration tests."""

from collections.abc import Iterator
from threading import Event, Thread

import pytest


@pytest.fixture(scope="module")
def moto_s3_endpoint() -> Iterator[str]:
    """Start Moto lazily on localhost for the duration of an integration module."""
    moto_server = pytest.importorskip("moto.server")
    werkzeug = pytest.importorskip("werkzeug.serving")
    app = moto_server.DomainDispatcherApplication(
        moto_server.create_backend_app
    )
    # Bind in the fixture thread so a bind failure surfaces immediately.
    try:
        server = werkzeug.make_server(
            "127.0.0.1",
            0,
            app,
            threaded=True,
            request_handler=moto_server.MotoRequestHandler,
        )
    except SystemExit as error:
        pytest.fail(f"Moto could not bind a local test socket: {error}")
    server.timeout = 0.1
    stopped = Event()

    def serve() -> None:
        while not stopped.is_set():
            server.handle_request()

    worker = Thread(target=serve, name="moto-s3-test", daemon=True)
    with server:
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            stopped.set()
            worker.join(timeout=5)
            if worker.is_alive():
                pytest.fail("Moto server did not stop within 5 seconds.")
