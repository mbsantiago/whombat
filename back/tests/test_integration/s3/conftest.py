"""Shared fixtures for S3 integration tests."""

from collections.abc import Iterator

import pytest


@pytest.fixture(scope="module")
def moto_s3_endpoint() -> Iterator[str]:
    """Start Moto lazily on localhost for the duration of an integration module."""
    moto_server = pytest.importorskip("moto.server")
    server = moto_server.ThreadedMotoServer(
        ip_address="127.0.0.1", port=0, verbose=False
    )
    server.start()
    try:
        _, port = server.get_host_and_port()
        yield f"http://localhost:{port}"
    finally:
        server.stop()
