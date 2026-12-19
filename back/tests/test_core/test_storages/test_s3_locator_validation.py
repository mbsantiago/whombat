"""Tests that S3 discovery returns only locators accepted by storage."""

import pytest

from whombat.core.storages.exceptions import InvalidLocatorError
from whombat.core.storages.s3 import S3DatasetStorage

pytestmark = pytest.mark.usefixtures("s3_client_timeouts")


class ListingFileSystem:
    def __init__(self, keys: list[str]) -> None:
        self.keys = keys

    def find(self, path: str) -> list[str]:
        return self.keys


def test_list_locators_filters_invalid_path_components(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filesystem = ListingFileSystem(
        [
            "bird-audio/surveys/nested/call.wav",
            "bird-audio/surveys/nested//call.wav",
            "bird-audio/surveys//call.wav",
        ]
    )
    monkeypatch.setattr(
        S3DatasetStorage,
        "_build_filesystem",
        staticmethod(lambda _config, _secrets: filesystem),
    )
    storage = S3DatasetStorage(
        {
            "storage_type": "s3",
            "schema_version": 1,
            "bucket": "bird-audio",
            "prefix": "surveys",
        }
    )

    assert storage.list_locators() == ["nested/call.wav"]
    with pytest.raises(InvalidLocatorError):
        storage.normalize_locator("nested//call.wav")
