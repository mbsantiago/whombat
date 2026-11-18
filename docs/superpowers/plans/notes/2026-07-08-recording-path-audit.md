# Recording Storage: Current Code and Migration Risks

Whombat currently resolves audio using `Recording.path`, a dataset recording's path, and the application-wide `audio_dir`. The [storage redesign plan](../2026-07-08-recording-storage-python-api-revised.md) moves file access to dataset storage and its recording bindings. Migrating safely requires an inventory of path readers and a clear picture of the existing database migration.

## Current data model

- `DatasetStorage` already has a one-to-one relationship with `Dataset`. `DatasetRecording` already enforces one binding per `(dataset, recording)` pair.
- `Dataset.audio_dir` and `Recording.path` remain required fields. `DatasetRecording.path` holds a path within its dataset.
- `Recording.uuid` defaults to UUID4. Recording creation calculates an unprefixed MD5 hash. `core/files.py:get_file_info` calls `compute_md5_checksum` although its docstring says SHA-256.
- `DatasetStorage` stores `storage_type` in a column and `base_path` in JSON. The JSON currently contains only the path. `schemas/datasets.py` requires the directory to exist at creation time, which affects removable drives.
- `core/storages/registry.py` combines the registry and a path-based storage protocol. `core/storages/filesystem.py` implements `resolve_path`, `list_audio_files`, and `get_recording_path`. The new design adds `update_config`, a managed binary reader, upload operations, and typed errors.
- `system/settings.py` supplies the application-wide `audio_dir`. Migration needs its existing value to interpret stored relative paths.

## Code that uses paths and the global root

File names in this section are relative to `back/src/whombat/`.

| Workflow | Current code | Required change |
| --- | --- | --- |
| Dataset creation and registration | `api/datasets.py`: `create`, `add_file`, `add_recording`, `add_recordings`, `get_state`; `routes/datasets.py`: `create_dataset` | Python `create` currently scans and registers every discovered file. Registration uses recording and dataset paths, sometimes with the global root. Separate dataset creation from explicit locator registration and scanning. |
| Recording creation and lookup | `api/recordings.py`: `get_media_info`, `get_by_path`, `create`, `create_many`, `update`, `from_soundevent`, `to_soundevent`, `_assemble_recording_data` | Replace path-based identity and MD5 file creation with recording metadata and storage-backed registration. |
| Audio and spectrogram generation | `api/audio.py`, `api/spectrograms.py`, `routes/audio.py`, `routes/spectrograms.py` | Global routes construct paths from `settings.audio_dir / recording.path`. Preliminary dataset-scoped routes pass a resolved filesystem `Path` to audio functions. Read from storage-backed file objects. |
| Dataset import and export | `api/datasets.py`: `from_soundevent`, `to_soundevent`, `to_dataframe`, `import_dataset`, `export_dataset`; `api/io/aoef/datasets.py`; `routes/datasets.py` | Build exports from dataset bindings; verify files before importing bindings. `DatasetAPI.import_dataset` currently commits its caller's session and needs caller-owned transactions. |
| Recording AOEF import | `api/io/aoef/recordings.py`: `import_recordings`, `_get_existing_recordings_by_path`, `_get_recording_hash`, `_create_recordings`, `check_recording`, `normalize_audio_path` | Separate recording metadata import from verification of dataset locators. Current import also deduplicates by path. |
| Workflow exports | `routes/annotation_projects.py`, `routes/evaluation_sets.py`, `routes/model_runs.py` and their `api/io/aoef/` helpers | Replace the global-root argument with recording identity and dataset context. |
| Filters and schemas | `filters/recordings.py`, `filters/annotation_tasks.py`, `schemas/recordings.py`, `schemas/datasets.py` | Filters select `Recording.path`; schemas expose or require the old path fields. Update them after stored data and callers move to bindings. |
| Test setup | `back/tests/conftest.py`, dataset/recording/audio tests, route tests, migration tests | Fixtures create recordings from paths, and tests expect Python dataset creation to scan. Update expectations alongside each API change. |

The soundevent conversion chain also passes `audio_dir` through these modules under `api/`: `annotation_projects.py`, `annotation_tasks.py`, `clip_annotations.py`, `clip_evaluations.py`, `clip_predictions.py`, `clips.py`, `evaluation_sets.py`, `evaluations.py`, `model_runs.py`, `sound_event_annotations.py`, `sound_event_evaluations.py`, `sound_event_predictions.py`, `sound_events.py`, and `user_runs.py`. Trace each argument to its final file read or export before changing the caller.

This search finds candidate usages during later stages:

```sh
rg -n 'Recording\.path|recording\.path|\.audio_dir|audio_dir\b|base_path|resolve_path\(' back/src/whombat
```

The initial scan returned **263 matches** across code, signatures, and comments. The workflow table identifies the affected behavior.

## Existing migration: loss of unbound recordings

Alembic revision `2579e911fbdb` creates `dataset_storage` and copies `dataset.audio_dir` into JSON as `{"base_path": "<relative path>"}`. It then logs and **deletes every recording without a `dataset_recording` row**. `tests/test_database/test_migrations.py:test_upgrade_deletes_orphan_recordings_and_logs_warning` asserts this behavior.

Revision `2579e911fbdb` was introduced on this feature branch and can be corrected in place before the feature ships. Its backfill should preserve unbound recordings and produce the intended storage config. Update the migration test to expect preservation. A database that already ran the current branch revision has lost any deleted rows; restoring those rows and their related data requires a pre-upgrade backup. The migration log records identifiers and paths.

The [Python fixture generator](../../../../back/tests/test_database/fixtures/recording_storage_stage0.py) demonstrates the migration with synthetic data. Run it from `back/` and supply a new output directory:

```sh
python tests/test_database/fixtures/recording_storage_stage0.py /tmp/whombat-stage0-example
```

With the migration as currently written, `pre-storage.sqlite` has two recordings, including one unbound recording; `post-storage.sqlite` has one recording and a storage config containing `{"base_path":"field/audio"}`. After the feature-branch migration is corrected, the generator should show two recordings after migration. The bundled `back/whombat.db` is at revision `2579e911fbdb` and has zero datasets and recordings, so the generated files provide populated examples for migration tests.

## Test baseline

| Check | Result |
| --- | --- |
| Dataset, recording and audio API tests | **90 passed** |
| Migration tests | **7 passed** |
| Ruff (`src` and `tests`) | Passed |
| ty (`src`) | Passed; reported an invalid virtualenv home path |
| Alembic head | `2579e911fbdb` |

In this workspace, the `uv` shim lacks its executable and the virtualenv's Python link points to a missing location. The installed Python 3.14 can use the virtualenv packages through `PYTHONPATH`. The installed `pytest-alembic` collector fails with this pytest version; loading its fixtures alone runs the migration tests.

To repeat the passing tests from `back/`:

```sh
export PYTHONPATH="$PWD/.venv/lib/python3.14/site-packages:$PWD/src"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p pytest_asyncio.plugin \
  tests/test_api/test_datasets.py tests/test_api/test_recordings.py \
  tests/test_api/test_audio.py -q
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest \
  -p pytest_asyncio.plugin -p pytest_alembic.plugin.fixtures \
  tests/test_database/test_migrations.py -q
.venv/bin/ruff check src tests
.venv/bin/ty check src
python -m alembic heads
```

## Approved recording UUID scheme

A shared namespace gives the same SHA-256 recording the same UUID across installations. The approved project namespace is `uuid5(NAMESPACE_URL, "https://github.com/mbsantiago/whombat/recordings")`, yielding `e4fb3188-3350-5ec0-89e6-8816f025fc5a`. Derive the recording UUID with `uuid5(project_namespace, canonical_hash)`, where `canonical_hash` is `sha256:` followed by 64 lowercase hexadecimal characters representing the original encoded file bytes.

| Example bytes | Canonical hash | Derived UUID |
| --- | --- | --- |
| Empty input | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `e7ba1f21-f6c8-568e-92ac-b85689bc1309` |
| ASCII `abc` | `sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad` | `97672329-1f06-5d81-a8d1-715d40b3aa78` |

These examples supply golden vectors for the hashing implementation. The namespace is approved for implementation; changing it later changes derived recording UUIDs.
