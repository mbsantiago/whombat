# Implementing a Storage Type

Whombat datasets can keep audio in different places: on a local disk, a mounted drive, or a service such as Amazon S3.
A storage type connects one of these sources to Whombat, so the Python API can read audio without knowing where the files are stored.

This guide explains the settings, backend code, and registration needed to add a storage type.
The built-in [`LocalFilesystemStorage`][whombat.core.storages.filesystem.LocalFilesystemStorage] backend is a working example to refer to as you build your own.

## 1. Storage Settings

Each storage type has settings that users provide when they create a dataset.
A local filesystem storage needs a folder path.
A cloud storage type may need a bucket name and information about how to access it.
Whombat checks the settings and saves them with the dataset so it can reach the files later.

You can define these settings with a Pydantic model.
This is a Python class that lists the allowed settings and checks their values.
Each model needs a `storage_type` name so Whombat can select the right backend, and a `schema_version` number so saved settings can be interpreted as the format evolves.

For example:

```python
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ArchiveStorageConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    storage_type: Literal["archive"] = "archive"
    schema_version: Literal[1] = 1
    endpoint: str
    container: str
```

The fields describe a fictional archive service.
Replace them with the information your backend needs.
Use simple values such as strings and numbers so Whombat can save and load the settings.
When you change the settings format, plan how existing datasets will continue to work and advance `schema_version` as part of that change.

## 2. Teach the backend how to reach audio

A backend implements [`DatasetStorage`][whombat.core.storages.types.DatasetStorage], the set of operations Whombat uses to find and open audio.
This lets the audio API read from a local folder or a network service through the same operations.

A **locator** is the string a backend uses to identify one audio file.
The local filesystem backend uses a path such as `survey-1/dawn.wav`; a cloud backend could use an object key.
When you register a recording in a dataset, Whombat saves the locator so it can open that copy again.
For more on this relationship, see [Dataset Storages](../understanding/audio-storage.md).

The following class shows how to validate the saved settings and prepare the backend.
It continues the `ArchiveStorageConfig` example above:

```python
from collections.abc import Mapping
from typing import Self

from whombat.core.storages import DatasetStorage


class ArchiveStorage(DatasetStorage[ArchiveStorageConfig]):
    def __init__(
        self,
        config: ArchiveStorageConfig | Mapping[str, object],
    ) -> None:
        # Validate and store the settings supplied for this dataset.
        self._config = ArchiveStorageConfig.model_validate(config)

        # Set up any client or other state this storage backend needs.

    @property
    def config(self) -> ArchiveStorageConfig:
        return self._config

    @classmethod
    def from_config(
        cls,
        config: ArchiveStorageConfig | Mapping[str, object],
    ) -> Self:
        return cls(config)

    def update_config(
        self,
        config: ArchiveStorageConfig | Mapping[str, object],
    ) -> Self:
        replacement = ArchiveStorageConfig.model_validate(config)
        self._config = replacement
        return self
```

With the settings in place, decide how your backend will discover files, check whether they are available, and open them for reading.

| Operation | Purpose | What to keep in mind |
| --- | --- | --- |
| [`list_locators`][whombat.core.storages.types.DatasetStorage.list_locators] | Discover audio files the backend can see. | Return locators for all supported audio files in the configured storage, including files that have yet to be registered in the dataset. |
| [`normalize_locator`][whombat.core.storages.types.DatasetStorage.normalize_locator] | Give each file a consistent identifier for saving and looking it up later. | Check the input and return the same string for equivalent ways of naming the file. For example, the local backend can turn an absolute path and a path within the storage folder into the same saved locator. Other backends define the form that fits their storage. |
| [`has_locator`][whombat.core.storages.types.DatasetStorage.has_locator] | Check whether a particular file is present. | Return `False` for a missing file in reachable storage. Raise a storage error when permissions or an outage prevent the check. |
| [`check_status`][whombat.core.storages.types.DatasetStorage.check_status] | Check whether the storage itself is accessible. | Return a [`StorageStatus`][whombat.core.storages.types.StorageStatus], which reports whether the check succeeded and includes the error if it failed. |
| [`open_recording`][whombat.core.storages.types.DatasetStorage.open_recording] | Open an audio file for Whombat to read. | Return a binary reader over the encoded audio that lets the decoder move to different positions in the file. The caller closes it. |
| [`update_config`][whombat.core.storages.types.DatasetStorage.update_config] | Change the settings of an existing backend. | Validate the complete replacement before applying it. |

Use [`InvalidLocatorError`][whombat.core.storages.exceptions.InvalidLocatorError] for an invalid locator, [`RecordingNotFoundError`][whombat.core.storages.exceptions.RecordingNotFoundError] for a missing file, [`StorageUnavailableError`][whombat.core.storages.exceptions.StorageUnavailableError] for storage Whombat cannot reach, and [`StoragePermissionError`][whombat.core.storages.exceptions.StoragePermissionError] when access is denied.
Each is also a [`StorageError`][whombat.core.storages.exceptions.StorageError], so callers can handle storage failures with one exception type.

## 3. Register the new type

After implementing the backend, use [`register_dataset_storage_type`][whombat.core.storages.registry.register_dataset_storage_type] to register its settings model and class.
Whombat uses this registration to build the right backend when it loads a dataset's saved storage settings:

```python
from whombat.core.storages import register_dataset_storage_type

register_dataset_storage_type(ArchiveStorageConfig, ArchiveStorage)
```

When Whombat needs to open a recording, it calls [`build_storage`][whombat.core.storages.registry.build_storage] to turn the dataset's saved storage settings into a backend it can use.
The function reads `storage_type`, looks up the registered model and class, validates the settings, and creates an instance of the backend.
Register your class during application startup so Whombat can find it when it needs it.
The built-in filesystem backend is registered in `whombat.core.storages`.

## 4. Check the behavior people rely on

Once the type is registered, use automated tests to check that it works with Whombat.
A useful end-to-end test is to load a recording through the Python API using saved settings for your backend.
Add smaller tests for behavior that is easier to check directly, such as how the backend handles a missing file or a change to its settings:

- Valid settings can be saved and loaded, and an invalid replacement leaves the current settings unchanged.
- Equivalent locators are saved in the same form, and invalid locators are rejected.
- Listing finds supported audio files, including files that are yet to be registered.
- Missing files, unavailable storage, and denied access produce clear results.
- Opened readers can seek, return the encoded audio, and close cleanly.
- `build_storage` creates the backend from both a settings object and the dictionary Whombat saves.
