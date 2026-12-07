# Dataset Storage

A dataset's storage settings tell Whombat where to look for its audio.
The storage backend uses those settings to find and open files.
Use this reference to look up the operations a backend provides or the errors it can report.
For a walkthrough, see [Implementing a Storage Type](../developer_guide/guides/storage-type.md).

## Backend interface

::: whombat.core.storages.types.DatasetStorage options: heading_level: 3

::: whombat.core.storages.types.StorageStatus options: heading_level: 3

## Built-in local storage

::: whombat.core.storages.filesystem.LocalDatasetStorageConfig options: heading_level: 3 members: []

::: whombat.core.storages.filesystem.LocalFilesystemStorage options: heading_level: 3 members: []

## Built-in S3-compatible storage

::: whombat.core.storages.s3.S3DatasetStorageConfig options: heading_level: 3 members: []

::: whombat.core.storages.s3.S3DatasetStorageSecrets options: heading_level: 3 members: []

::: whombat.core.storages.s3.S3DatasetStorage options: heading_level: 3 members: []

## Creating and registering backends

::: whombat.core.storages.registry.build_storage options: heading_level: 3

::: whombat.core.storages.registry.register_dataset_storage_type options: heading_level: 3

## Errors

::: whombat.core.storages.exceptions options: show_root_heading: false heading_level: 3 members: - StorageError - InvalidLocatorError - RecordingNotFoundError - StorageUnavailableError - StoragePermissionError - StorageConfigurationError - StorageResolutionError
