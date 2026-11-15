# Database Recording and Storage Redesign: Architecture and Python API

> Companion to [Database Recording and Storage Redesign](2026-07-08-database-recording-storage-redesign.md).
> This document specifies the Python API and implementation boundaries.
> Examples describe the intended shape, not exact final signatures.

## Scope and principles

- `Recording` is global metadata and identity, not a file location.
  `DatasetRecording` binds a recording to one dataset and one storage-relative locator.
  Each dataset has one storage configuration.
- Storage implementations locate, list, open, and write audio objects.
  Domain objects such as clips remain storage-agnostic.
- Python dataset creation configures storage but does not scan it.
  Scanning and registration are explicit Python API operations.
- Code must be well typed and pass the type checker.
  Use generics where they clarify backend-specific configuration types.
- This phase implements local filesystem storage.
  Other backends must be able to implement the same protocol without changing dataset or audio APIs.

## Storage architecture

### Protocol, configuration, and registry

Core storage code lives under `whombat.core.storages`.
The backend protocol lives in `whombat.core.storages.types`; the registry and factory live in `whombat.core.storages.registry`.
The protocol uses structural typing (`Protocol`), not required ABC inheritance.
Split modules by responsibility without artificial fragmentation.

Each backend defines a Pydantic configuration model.
Configurations include `schema_version: int` and `storage_type: str`, plus backend-specific fields.
Prefer flat, clearly named fields unless a nested value is justified.
The local filesystem config owns an **absolute** root path, including paths on external drives.
There is no global application audio/storage root in the target API.
A temporarily unmounted root can be structurally valid even when unavailable.

Persist the storage type both as a `DatasetStorage` column and in the serialized config.
Validate agreement on every create, update, and load; reject mismatches.
Write both values in one database transaction.
Reject unknown storage types and unsupported config versions rather than interpreting them as another type.
Config-version migrations are deferred until another version is needed.
Do not store credentials in exportable config JSON.

Register each type under a stable key with its config schema and implementation factory.
Explicitly bootstrap the built-in local backend before loading saved configurations.
Expose a registration hook for future backends; automatic discovery of installed plugins is outside this phase.

```python
from whombat.core import build_storage
from whombat.core.storages import register_builtin_storages

register_builtin_storages()
storage = build_storage(config)  # config includes type and schema version
```

Every storage implementation provides `update_config(new_config)` as part of the core storage protocol. Implement and test this operation before adding the dataset API wrapper. It validates a complete replacement against the backend's Pydantic schema, rejects a change of `storage_type`, and replaces the instance's configuration only after validation succeeds. It does not access the database. `storage.config` exposes the resulting validated configuration for inspection; callers do not mutate its fields directly.

```python
storage = build_storage(config)
storage.update_config(new_config)  # validate and update this instance; no DB write
validated_config = storage.config
```

`api.datasets.update_storage_config` is a convenience wrapper: instantiate the dataset's storage, call its `update_config`, then persist the validated config and matching type column using the caller's session. It does not reimplement backend validation or commit the transaction. Changing a local root preserves its storage-relative recording locators. Deleting a dataset deletes its one-to-one storage configuration.

### Locators and discovery

A **locator** identifies an object relative to one storage.
It is neither a universal URI nor a recording identity.
Backends define and validate their locator syntax.
Local filesystem locators must not be absolute or escape the configured root through `..` or symlinks.

Listing is read-only discovery of supported audio objects; it does not register database recordings.
Start with a simple iterable for local storage.
Local scanning recursively discovers supported audio files beneath the configured root.

```python
locators = storage.list_locators()  # iterable of locator strings
exists = storage.has_locator(locator)  # False only if the object is absent
```

A backend also provides `generate_locator(metadata)` for new uploads.
The canonical recording hash should inform the generated locator when the backend permits it; shared naming helpers may be used across backends.
Neither generated nor caller-supplied locators may overwrite unrelated content.

### File access and errors

`open_recording(locator)` returns a context manager for a seekable binary reader accepted by `soundfile`.
It must not require loading the entire encoded recording into memory.
The caller closes the reader.
A future remote backend may use buffered range reads while preserving this contract.

```python
import soundfile as sf

with storage.open_recording(locator) as file_obj:
    info = sf.info(file_obj)
    file_obj.seek(0)
    samples, sample_rate = sf.read(file_obj, start=15000, stop=18000)
```

Storage operations distinguish malformed or unsafe locators (`InvalidLocatorError`), missing objects (`RecordingNotFoundError`), unavailable backends (`StorageUnavailableError`), and denied access (a permission error).
`has_locator` returns `False` only for absence; it propagates other errors.
`check_status()` returns a diagnostic snapshot, including health and an optional error, but is not a prerequisite for an operation or a guarantee that it will succeed.

Storage supports writing uploaded bytes to a locator and reports whether it created a new object.
Storage writes are not part of a database transaction.

## Dataset Python API

### Creation and configuration

```python
from whombat import api

dataset = await api.datasets.create(
    session, name="dataset name", storage=storage_config, description="description"
)
storage = await api.datasets.get_storage(session, dataset)
updated = await api.datasets.update_storage_config(session, dataset, new_config)
# Internally: storage.update_config(new_config), then persist storage.config.
```

`create` stores the dataset and its storage config without scanning or registering recordings.
Neither `storage.update_config` nor `api.datasets.update_storage_config` can change the storage type; both use the backend's validated replacement config.
These methods use the caller's session and do not commit it.

The web app's default scan-after-creation workflow is separate from this Python API contract.

### Registration and scanning

Registering an existing locator opens the object, computes its canonical hash and media metadata, creates or reuses a global `Recording`, then persists a `DatasetRecording` binding.
It does not copy or upload bytes.
Remove the old `add_file` versus `add_recording` distinction.

```python
recording = await api.datasets.register_recording(session, dataset, locator)
report = await api.datasets.register_recordings(session, dataset, locators)
report = await api.datasets.scan_and_register_recordings(session, dataset)

report.registered     # new bindings: recording and locator
report.already_bound  # existing bindings, including their Recording
report.duplicates     # duplicate-content locators, including their Recording
report.failures       # per-locator errors with locator and reason
```

`register_recording` returns a `Recording` or raises.
Both batch methods return a typed `RegistrationReport` with counts and the categories above.
Continue after individual file failures and keep successful changes pending in the caller's transaction.
A storage-wide discovery failure raises instead of returning a completed scan report.

Sort discovered locators lexicographically.
For identical bytes in one dataset, the first locator wins on initial scan; subsequent scans retain the existing binding even if a newly discovered duplicate sorts earlier.
Report duplicates rather than replacing bindings.
Repeated scans must not create duplicate bindings.
Removing a binding is separate from deleting its underlying storage object:

```python
await api.datasets.remove_recording(session, dataset, locator)
await api.datasets.remove_recordings(session, dataset, locators)
```

**Transactions:** API methods never commit or roll back the caller's outer transaction.
Batch registration isolates database writes per locator, for example with nested transactions, so a per-file error does not leave a half-created recording/binding pair.
Successful entries remain pending until the caller commits.
Opening a SQLAlchemy savepoint may flush unrelated pending changes before the per-locator savepoint starts.
The caller is responsible for flushing its own changes when necessary; failures in that preliminary flush propagate as session errors, not per-locator failures.
The caller decides whether to roll back the outer transaction.

### Uploads

`upload_recording` writes bytes to storage, then registers the file and returns the resulting identity and locator:

```python
upload = await api.datasets.upload_recording(session, dataset, blob, locator=None)
upload.recording     # global Recording, pending in the caller's transaction
upload.locator       # actual storage-relative locator
upload.created_new   # whether this call created an object in storage
```

If registration fails after a new object was written, the method deletes only that newly created object.
It must not delete or overwrite a preexisting object.
If cleanup fails, raise an error containing the orphaned locator and both failure causes.
A later caller rollback does **not** remove a successfully uploaded object; document this and provide explicit, guarded cleanup for an unregistered upload.
Cleanup must refuse to remove a preexisting or still-referenced object.
Transactional storage promotion is outside this phase.

## Recording identity and migration

New recordings use `sha256:<lowercase hex>` of the original encoded file bytes as their canonical hash.
Derive their public UUID deterministically from the normalized, algorithm-prefixed hash using one fixed project namespace.
Metadata-only creation of a new SHA-256 recording requires that canonical hash and may leave it unbound; reading its audio then fails clearly.
Legacy MD5 recordings imported without verifiable files are the migration exception.
Registration must not bind a file whose computed hash disagrees with an existing recording's claimed identity.

```python
recording = await api.recordings.create(
    session, hash=canonical_hash, duration=duration,
    samplerate=samplerate, channels=channels,
)
recording = await api.recordings.get_by_hash(session, canonical_hash)
recording = await api.recordings.get_by_id(session, recording_id)
```

A recording cannot be looked up globally by a locator: locators are only meaningful within a storage.
Locator searches must use dataset/storage context or explicitly return multiple matches.

During migration, prefix legacy hashes as `md5:<lowercase hex>`.
Rehash accessible legacy recordings to SHA-256 and replace their public UUID with the SHA-256-derived UUID.
Previous UUIDs remain lookup aliases **only during migration**.
An unreadable legacy recording retains its MD5 hash and old UUID until it becomes accessible or is removed by the user.
Users may remove unbound, unusable legacy recordings; an automated purge command is outside this phase.
Normal new registration computes SHA-256 only; it does not compute MD5 to search for legacy rows.

If rehashing a legacy row finds an existing SHA-256 recording, merge the legacy row into that survivor in a transaction.
Move dependent references and legacy-only dataset bindings; preserve populated scalar metadata on the SHA-256 row, fill missing values from the legacy row, union compatible notes/tags/owners/features without duplicates, and report conflicting nonempty scalars.
If both rows are bound to one dataset, keep the SHA-256 locator when readable; otherwise use the readable legacy locator and report the substitution.
Defer the merge if neither locator is readable.
Record unselected locators in a migration audit/recovery report.
A failed merge leaves both rows and their references intact.
Keep the legacy UUID as a migration-only alias to the survivor.

## Resolution and audio API

### Binding resolution

The database-aware API retrieves candidate `DatasetRecording` bindings; pure preference ordering lives in `whombat.core.storages.resolver`.
Resolution selects a **binding and its storage**, not a storage alone, because the binding supplies the locator.

1. An explicit dataset is authoritative: if its binding or file is unavailable, fail without falling back.
2. Otherwise try stored workflow provenance.
   Report its failure if it cannot be used, then try other bindings.
3. Prefer available local bindings over remote bindings.
   Within a tier, use stable dataset UUID order, never database query order.

If none can be opened, raise a storage-resolution error listing attempted bindings and typed failures.

```python
resolved = await api.recordings.resolve_storage(session, recording)
locator = resolved.binding.locator
storage = resolved.storage
```

### Core and API audio

`whombat.core.audio` contains synchronous, storage- and database-agnostic `soundfile` decoding functions that accept an already-open seekable binary reader.
They do not close it.
Export an `AudioAPI` instance as `whombat.api.audio`; it resolves the binding, opens and closes the reader, and invokes core audio.
The async API must offload potentially blocking file I/O/decoding rather than running it on the event loop.

```python
from whombat import api
from whombat.core import audio as core_audio

wave = await api.audio.read_recording(session, recording, dataset=dataset)
wave = await api.audio.read_recording(session, recording)  # resolver fallback
wave = await api.audio.read_clip(session, clip)
wave = await api.audio.read_samples(
    session, recording, start_frame=15000, frame_count=3000, dataset=dataset
)
encoded_bytes = await api.audio.read_bytes(
    session, recording, byte_offset=0, byte_count=65536, dataset=dataset
)

# Core audio has no database or storage-resolution dependency.
media_info = core_audio.get_media_info(file_obj)
wave = core_audio.read(file_obj, start_time=None, end_time=None)
```

`read_samples` returns decoded audio with frame-based arguments; `read_bytes` returns original encoded file bytes at byte offsets.
Neither is the existing HTTP endpoint's generated WAV/PCM range response.

## Dataset import and export

Dataset exports include recording identities and metadata, storage-relative locators, and a portable storage descriptor (type and schema version).
They **omit** the source machine's absolute local root.
The descriptor is not a complete runtime config.
Local imports require a caller-supplied config with a new absolute root; never infer one from the export or global settings.

```python
from pathlib import Path

exported = await api.datasets.export_dataset(session, dataset)
imported = await api.datasets.import_dataset(
    session, exported,
    storage=LocalDatasetStorageConfig(
        storage_type="local", schema_version=1, root=Path("/mnt/audio")
    ),
)
```

Import the exported recording identities and metadata, including when their files are unavailable.
For each locator, verify the file against the exported hash **before** creating a dataset binding.
Missing or mismatched files leave an unbound recording and produce a per-locator failure in the import report.
For a legacy MD5 export with an accessible file, compute MD5 once to verify the exported identity, then compute SHA-256 and create or reuse the corresponding recording; report the old-to-new identity mapping and use migration-only UUID aliases where needed.
An unavailable legacy file remains MD5-identified until it can be verified.
Imported database changes remain pending until the caller commits.

## Implementation audit

- Remove global audio-directory settings from target file-resolution paths.
  Audit `api.datasets`, `api.recordings`, `api.audio`, `api.spectrograms`, workflow APIs, import/export helpers, routes, schemas, and `system.settings` for `audio_dir` arguments or implicit settings lookups; use storage context or binding resolution instead.
- Before removing the legacy setting, resolve existing relative `Dataset.audio_dir` and `Recording.path` against it and migrate each dataset to an absolute local storage root with relative locators.
  Preserve existing file resolvability.
- Inspect each legacy `audio_dir` parameter before removal: it may represent storage context, import/export remapping, or a compatibility path.
