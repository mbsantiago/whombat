"""S3 storage integration tests against a threaded Moto HTTP server."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from s3fs import S3FileSystem

from whombat.core.storages.exceptions import (
    RecordingNotFoundError,
    StorageUnavailableError,
)
from whombat.core.storages.s3 import S3DatasetStorage

pytestmark = pytest.mark.s3_integration

REGION = "us-west-2"
ACCESS_KEY = "whombat-test-access"
SECRET_KEY = "whombat-test-secret"


@pytest.fixture(scope="module")
def moto_s3_endpoint() -> Iterator[str]:
    moto_server = pytest.importorskip("moto.server")
    server = moto_server.ThreadedMotoServer(
        ip_address="127.0.0.1",
        port=0,
        verbose=False,
    )
    server.start()
    try:
        _, port = server.get_host_and_port()
        yield f"http://localhost:{port}"
    finally:
        server.stop()


@pytest.fixture
def missing_bucket_storage(moto_s3_endpoint: str) -> S3DatasetStorage:
    return S3DatasetStorage(
        {
            "storage_type": "s3",
            "schema_version": 1,
            "bucket": f"whombat-missing-{uuid4().hex}",
            "endpoint_url": moto_s3_endpoint,
            "region": REGION,
            "addressing_style": "path",
        },
        {
            "access_key_id": ACCESS_KEY,
            "secret_access_key": SECRET_KEY,
        },
    )


@pytest.fixture
def s3_storage(
    moto_s3_endpoint: str,
) -> Iterator[tuple[S3DatasetStorage, S3FileSystem, str]]:
    bucket = f"whombat-test-{uuid4().hex}"
    prefix = "surveys"
    root = f"{bucket}/{prefix}"
    filesystem = S3FileSystem(
        key=ACCESS_KEY,
        secret=SECRET_KEY,
        client_kwargs={
            "endpoint_url": moto_s3_endpoint,
            "region_name": REGION,
        },
        config_kwargs={"s3": {"addressing_style": "path"}},
    )
    filesystem.mkdir(bucket)

    try:
        storage = S3DatasetStorage(
            {
                "storage_type": "s3",
                "schema_version": 1,
                "bucket": bucket,
                "prefix": prefix,
                "endpoint_url": moto_s3_endpoint,
                "region": REGION,
                "addressing_style": "path",
            },
            {
                "access_key_id": ACCESS_KEY,
                "secret_access_key": SECRET_KEY,
            },
        )
        yield storage, filesystem, root
    finally:
        filesystem.rm(bucket, recursive=True)


def test_s3_server_lists_audio_objects_within_prefix(
    s3_storage: tuple[S3DatasetStorage, S3FileSystem, str],
) -> None:
    storage, filesystem, root = s3_storage
    filesystem.pipe(f"{root}/nested/call.wav", b"audio")
    filesystem.pipe(f"{root}/notes.txt", b"text")
    filesystem.pipe(f"{root}-old/escape.wav", b"outside")

    assert storage.list_locators() == ["nested/call.wav"]


def test_s3_server_opens_and_seeks_recording(
    s3_storage: tuple[S3DatasetStorage, S3FileSystem, str],
) -> None:
    storage, filesystem, root = s3_storage
    filesystem.pipe(f"{root}/call.wav", b"sample-audio")

    with storage.open_recording("call.wav") as recording:
        assert recording.read(6) == b"sample"
        assert recording.seek(0) == 0
        assert recording.read() == b"sample-audio"


def test_s3_server_reports_missing_object(
    s3_storage: tuple[S3DatasetStorage, S3FileSystem, str],
) -> None:
    storage, filesystem, root = s3_storage
    filesystem.pipe(f"{root}/present.wav", b"audio")

    assert storage.has_locator("missing.wav") is False


def test_s3_server_reports_missing_recording(
    s3_storage: tuple[S3DatasetStorage, S3FileSystem, str],
) -> None:
    storage, _, _ = s3_storage

    with pytest.raises(RecordingNotFoundError):
        storage.open_recording("missing.wav")


def test_s3_server_reports_missing_bucket_as_unavailable(
    missing_bucket_storage: S3DatasetStorage,
) -> None:
    status = missing_bucket_storage.check_status()

    assert status.healthy is False
    assert isinstance(status.error, StorageUnavailableError)


@pytest.mark.parametrize(
    "operation",
    [
        pytest.param("list", id="list-locators"),
        pytest.param("has", id="check-locator"),
        pytest.param("open", id="open-recording"),
    ],
)
def test_s3_server_reports_missing_bucket_for_locator_operations(
    missing_bucket_storage: S3DatasetStorage,
    operation: str,
) -> None:
    with pytest.raises(StorageUnavailableError):
        if operation == "list":
            missing_bucket_storage.list_locators()
        elif operation == "has":
            missing_bucket_storage.has_locator("missing.wav")
        else:
            missing_bucket_storage.open_recording("missing.wav")
