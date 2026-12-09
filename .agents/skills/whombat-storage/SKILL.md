---
name: whombat-storage
description: Use when working on Whombat dataset storage, including the local and S3 backends, saved storage credentials, locators, or implementing a new storage type.
---

# Whombat dataset storage

A dataset's recordings can live on a local disk or in S3-compatible storage.
A storage backend hides where the audio is, so the Python API reads audio the same way everywhere.
The code is in `back/src/whombat/core/storages/`.

## Concepts

- A **storage type** has a config model (with `storage_type` and `schema_version`), a backend class implementing `DatasetStorage`, and optionally a secrets model for credentials.
- A **locator** is the string a backend uses to identify one audio file, such as a relative path or object key.
- `build_storage(config, secrets=...)` turns saved settings into a backend.
  Registration happens in `core/storages/__init__.py`.

For the concepts in full, read `back/docs/developer_guide/understanding/audio-storage.md`.
Decisions are in `docs/adr/0001-s3-dataset-storage-and-encrypted-credentials.md`.

## Rules

- Go through `DatasetStorage` and `build_storage`; don't open recording files directly from API or route code.
- Saved credentials are encrypted.
  Never log, return, or print secrets, and keep them out of normal serialization and error messages.
- Use the storage exceptions in `core/storages/exceptions.py`: `InvalidLocatorError`, `RecordingNotFoundError`, `StorageUnavailableError`, `StoragePermissionError`, and `StorageConfigurationError`.
  All are `StorageError`s.
  Routes turn them into HTTP statuses; see `whombat-rest-api`.
- Validate locators as relative: reject absolute paths, URIs, and traversal.
- Backends run on Linux, macOS, and Windows; avoid POSIX-only path assumptions.

## Implementing a new storage type

The step-by-step guide is `back/docs/developer_guide/guides/storage-type.md`; follow it rather than restating it here.
In outline:

1. Define the config model with `storage_type` and `schema_version`, plus a secrets model if the service needs credentials.
2. Implement the backend: validate config, discover recordings, check status, test and open locators, and return seekable readers.
3. Register it with `register_dataset_storage_type` in `register_built_in_dataset_storage_types`.
4. If settings or secrets are saved in new ways, add a migration (`whombat-migration`) and follow `back/docs/developer_guide/guides/storage-secrets.md`.
5. Test it with `whombat-testing`: see `tests/test_core/test_storages/` (`test_filesystem.py`, `test_s3.py`, `test_registry.py`).
   Integration tests against a service double use the `s3_integration` marker.
6. If users pick the storage in the web app, add its option beside `front/src/lib/components/datasets/storages/` (`whombat-frontend-architecture`).
7. Document it in the Developer Guide (`whombat-docs`).
