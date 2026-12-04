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
The local filesystem config owns an **absolute** root path, including paths on external drives. A `~/...` input expands to an absolute path before validation and persistence.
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
storage = build_storage(config)  # model or mapping with type and version
```

Every storage implementation provides `update_config(new_config)` as part of the core storage protocol.
Implement and test this operation before adding the dataset API wrapper.
It accepts a backend config model or a mapping of config fields, validates the complete replacement against the backend's Pydantic schema, rejects a change of `storage_type`, and replaces the instance's configuration only after validation succeeds.
It does not access the database.
`storage.config` exposes the resulting validated configuration for inspection; callers do not mutate its fields directly.

```python
storage = build_storage(config)
storage.update_config(new_config)  # validate and update this instance; no DB write
validated_config = storage.config
```

`api.datasets.update_storage_config` is a convenience wrapper: instantiate the dataset's storage, call its `update_config`, then persist the validated config and matching type column using the caller's session.
It does not reimplement backend validation or commit the transaction.
Changing a local root preserves its storage-relative recording locators.
Deleting a dataset deletes its one-to-one storage configuration.

### Locators and discovery

A **locator** identifies an object relative to one storage.
It is neither a universal URI nor a recording identity.
Backends define and validate their locator syntax.
Local filesystem operations accept relative locators and concrete absolute paths within the configured root. They normalize accepted paths to storage-relative locators before persistence or export and reject paths that escape the root through `..` or symlinks. Home aliases such as `~/audio.wav` are invalid locator inputs.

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

### Audio reads

`whombat.core.audio.load_audio(reader, start_time=..., end_time=..., time_expansion=...)` reads a time interval from a caller-owned seekable binary stream and returns `(samples, samplerate)`. Samples have frame and channel axes; the sample rate reflects the recording's time expansion. Requested intervals use half-open sample boundaries and receive zero padding beyond the encoded file, including negative clip starts. `load_audio_bytes(reader, start, frames=..., ...)` produces bounded PCM WAV chunks with the same padding behavior, and `generate_wav_header` builds their header. Core audio reads use `soundfile` and NumPy directly.

`whombat.api.audio.load_recording(session, recording, ...)` selects an accessible dataset binding using `RecordingAPI.resolve_storage`, with an optional explicit `dataset` selecting its binding. `load_clip(session, clip, ...)` reads the clip interval, optionally narrowed by the caller or scoped to a dataset. `load_dataset_recording(session, dataset, locator, ...)` reads from that dataset's persisted storage and accepts unregistered locators for preview. Its optional time expansion overrides bound metadata; an unbound locator defaults to a factor of one. These methods return `(samples, samplerate)` and accept `start_time` and `end_time` to select the requested interval. `load_clip_bytes(session, clip, ...)` opens the selected storage object and returns PCM WAV chunks.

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

### Recording metadata and dataset bindings

`api.recordings.create(session, metadata)` stores global recording metadata supplied as `RecordingCreate`. It rejects an existing identity. `api.recordings.get_or_create` reuses an existing identity, and `api.recordings.create_from_file(session, file)` scans encoded audio bytes and saves their metadata. These methods use the caller's transaction; metadata can exist without a dataset binding.

`api.datasets.register_recording(session, dataset, path)` opens an existing file through dataset storage, computes its canonical hash and media metadata, creates or reuses a global `Recording`, then persists its dataset binding. `api.datasets.add_recording(session, dataset, recording, path)` binds an existing recording at a supplied path after verifying the encoded bytes against its stored hash by default; `verify=False` accepts a trusted locator without reading the file. `api.datasets.add_recordings(session, dataset, entries)` bulk-binds `(recording, locator)` pairs of existing metadata at trusted locators without reading files. Neither binding operation creates recording metadata or copies audio bytes. Public `path` arguments accept storage-relative paths or absolute paths within the configured local root; storage normalizes them to a string locator for persistence. `add_file` is replaced by these operations.

```python
recording = await api.recordings.create(session, metadata)
recording = await api.recordings.create_from_file(session, file)
recording = await api.datasets.register_recording(session, dataset, path)
await api.datasets.add_recording(session, dataset, recording, path)
report = await api.datasets.add_recordings(session, dataset, [(recording, path)])
report = await api.datasets.register_recordings(session, dataset, paths)
report = await api.datasets.scan_and_register_recordings(session, dataset)

report.registered  # new bindings: recording and locator
report.already_bound  # existing bindings, including their Recording
report.duplicates  # duplicate-content locators, including their Recording
report.failures  # per-locator errors with locator and reason
```

`register_recording` returns a `Recording` or raises. Repeating registration at the same bound path returns that recording; another path with the same hash raises a duplicate error. `add_recording` is also idempotent for the same recording and bound path, and raises when that recording already has a different path in the dataset. `update_recording_path(session, dataset, recording, new_path)` explicitly changes that binding to a normalized path. It keeps the recording identity and metadata intact.
Both batch methods return a typed `RegistrationReport` with counts and the categories above. `register_recordings` composes `core.metadata.scan_recordings_metadata`, `api.recordings.create_many`, and `api.datasets.add_recordings`; its report categories have no prescribed iteration order. `add_recordings` normalizes locators, reports per-binding failures, and uses the caller's assurance that each locator contains the supplied recording. Continue after individual file failures and keep successful changes pending in the caller's transaction.
A storage-wide discovery failure raises instead of returning a completed scan report.

Bulk database creation associates returned `Recording` objects with their canonical hashes. `CreateOutcome` carries its key and input values; batch registration report entries carry their locators. Created objects and report category lists have an unspecified order, so callers associate results by hash or locator.

Sort discovered locators lexicographically.
For identical bytes in one dataset, batch registration retains the first supplied locator and an initial scan retains the first discovered locator; subsequent scans retain the existing binding even if a newly discovered duplicate sorts earlier.
Report duplicates while retaining the bound path. Repeated scans retain the same bindings.
Removing a binding leaves its underlying storage object and global recording metadata in place:

```python
await api.datasets.remove_recording(session, dataset, path)
await api.datasets.remove_recordings(session, dataset, paths)
```

Recordings remain global metadata objects after their final binding is removed or their dataset is deleted. Dependent clips, events, and workflow data continue to reference the same recording. File-backed reads require a usable dataset binding; metadata lookup remains available for an unbound recording. The Python API keeps recording metadata and dataset bindings separate throughout creation and deletion.

**Transactions:** API methods use the caller's outer transaction. Bulk creation isolates individual database failures and retains successful metadata and bindings. A metadata row can remain globally usable when its dataset binding fails. Successful entries remain pending until the caller commits.
Opening a SQLAlchemy savepoint may flush unrelated pending changes before the per-locator savepoint starts.
The caller is responsible for flushing its own changes when necessary; failures in that preliminary flush propagate as session errors, not per-locator failures.
The caller decides whether to roll back the outer transaction.

### Uploads

`upload_recording` writes bytes to storage, then registers the file and returns the resulting identity and locator:

```python
upload = await api.datasets.upload_recording(session, dataset, blob, locator=None)
upload.recording  # global Recording, pending in the caller's transaction
upload.locator  # actual storage-relative locator
upload.created_new  # whether this call created an object in storage
```

If registration fails after a new object was written, the method deletes only that newly created object.
It must not delete or overwrite a preexisting object.
If cleanup fails, raise an error containing the orphaned locator and both failure causes.
A later caller rollback does **not** remove a successfully uploaded object; document this and provide explicit, guarded cleanup for an unregistered upload.
Cleanup must refuse to remove a preexisting or still-referenced object.
Transactional storage promotion is outside this phase.

## Python result and error contracts

This section defines the public result and exception shapes used by storage, registration, upload, resolution, and import APIs.

### Registration reports

Batch registration and bulk binding return reports whose category lists have unspecified order. Successful entries retain the locator and resulting `Recording`; duplicate entries identify both the duplicate locator and the locator of the binding retained for that recording.

Single registration returns the recording when it creates a binding or finds the same path already bound. It raises an appropriate exception for a missing or unreadable file, a different path with the same content already bound, or a database error. Batch registration returns a full report and continues after individual path failures.

```python
recording = await api.datasets.register_recording(session, dataset, path)
```
Each supplied locator has one outcome in the report:

1. A new binding appears in `registered`.
2. A retry at the bound path appears in `already_bound`.
3. A different path for content already bound in the dataset appears in `duplicates`. Within one batch, the first supplied path is registered and later paths are duplicates.
4. An individual failure appears in `failures` with a readable message, a stable error code, and the original exception.

```python
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class RegistrationEntry:
    locator: str
    recording: Recording


@dataclass(frozen=True)
class DuplicateEntry:
    locator: str
    recording: Recording
    retained_locator: str


@dataclass(frozen=True)
class RegistrationFailure:
    locator: str
    code: str
    message: str
    error: Exception
    stage: Literal["locator", "scan", "metadata", "binding"]


@dataclass(frozen=True)
class RegistrationCounts:
    registered: int
    already_bound: int
    duplicates: int
    failures: int


@dataclass
class RegistrationReport:
    registered: list[RegistrationEntry]
    already_bound: list[RegistrationEntry]
    duplicates: list[DuplicateEntry]
    failures: list[RegistrationFailure]

    @property
    def counts(self) -> RegistrationCounts: ...
```

A per-locator failure is represented in `failures`.
Storage-wide discovery failures and failures opening the caller's SQLAlchemy transaction/savepoint raise to the caller and do not produce a completed report.
I.e. if the full operation fails (not due to individual locators) then the function should raise an appropriate exception.

### Upload result and cleanup errors

When an upload occurrs

```python
result = await api.datasets.upload_recording(session, dataset, blob)
```

it should return info about the operation, including whether it did create a new recording (because it may be that it was already present and no new recording was necessary) and the assigned locator (which could be automatically assigned if not user-provided)

```python
@dataclass(frozen=True)
class UploadResult:
    recording: Recording
    locator: str
    created_new: bool
```

The function should raise appropriate exceptions if the upload process itself fails.
If the upload succeeds but the registration fails, it should use the same exceptions as the register_recording function and clean up the uploaded recording (in fact it should use the register_recording function).
If cleanup itself fails, it should raise `UploadCleanupError` with `locator`, `registration_error`, and `cleanup_error` attributes and chain the registration error as the cause.
Explicit cleanup of an upload whose database transaction was rolled back returns a success result or raises a typed cleanup error; it refuses removal when the object pre-existed or is referenced by a binding.

### Error hierarchy

Storage operation errors distinguish malformed or unsafe locators, absent objects, unavailable storage, and denied access.
Proposed public hierarchy:

```python
class StorageError(Exception): ...


class InvalidLocatorError(StorageError): ...


class RecordingNotFoundError(StorageError): ...


class StorageUnavailableError(StorageError): ...


class StoragePermissionError(StorageError): ...


class RegistrationError(Exception): ...


class RecordingIdentityMismatchError(RegistrationError): ...


class StorageResolutionError(StorageError): ...


class UploadCleanupError(Exception): ...
```

All exceptions should inherit from a common whombat exception but can also inherit from other built in exceptions whenever appropriate.
Preserve the original exception through exception chaining, expose stable `code` values for errors serialized into reports, and catch only expected storage/recording errors as per-locator failures.
Programming errors and caller-session failures propagate.

When a trying to resolve a recording storage, it may fail to do so, even in the case where there are datasets (and so storages) that do have it registered.
In this cases it should throw a meaningful exception, `StorageResolutionError`, which carries ordered attempts so callers can diagnose resolution without parsing its message:

```python
@dataclass(frozen=True)
class ResolutionAttempt:
    dataset_uuid: UUID
    locator: str
    error: StorageError


class StorageResolutionError(StorageError):
    attempts: tuple[ResolutionAttempt, ...]
```

The exception contains failed candidates only; successful resolution returns the selected binding, storage, and locator.

### Dataset import report

Each exported recording has one import outcome. Verified files become dataset bindings; missing, unreadable, or mismatched files appear in the returned report and create no recording or binding for that item. The caller can inspect the report and roll back the import for an exact copy, or commit the available subset. Import completeness is reported at import time. Existing recordings in the database remain unchanged when their exported locator fails verification.

```python
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class ImportEntry:
    source_uuid: UUID
    source_hash: str
    locator: str
    recording: Recording | None
    binding: DatasetRecording | None
    error: Exception | None


@dataclass
class DatasetImportReport:
    dataset: Dataset
    entries: list[ImportEntry]
```

A successful entry contains a `recording` and verified `binding`; a failed entry contains an `error` and leaves both fields empty. Compare `source_uuid` and `source_hash` with the successful entry's recording to detect a legacy-to-current identity mapping. Artifact-wide, storage-wide, database, and caller-session failures raise. The caller owns the transaction.

### Migration reports

The resumable legacy identity migration reports unresolved rows, merges, scalar conflicts, locator substitutions, and recovery/audit details.
Use a separate migration report with recording UUIDs, hashes, attempted locators, outcome, and recovery notes; persist migration audit records when changes to identities, bindings, or references occur.

### Operational logging

Use structured logs for storage config changes, scans, batch registration, uploads and cleanup, dataset imports, storage resolution failures, and identity migration. Include the operation, dataset/recording UUID where available, outcome, counts, and stable error codes. Log a batch summary at `INFO` and an incomplete-import summary at `WARNING`. Log actionable item failures with a bounded number of per-item warnings; keep the full list in the returned report. Log unexpected operation failures and failed upload cleanup at `ERROR` with exception details. Keep routine per-file successes at `DEBUG` to avoid noisy scans.

Log database changes as **pending in the caller's transaction**; an API return or log entry does not imply a commit. Import warnings describe the report returned to the caller, including failed-item counts, so a later rollback is not misrepresented as a completed import. Record identity merges and recovery details in the migration audit as well as operational logs. Logs support diagnosis; the returned import report is the import-time source of completeness information.

Avoid logging audio bytes, credentials, absolute storage roots, and full locator lists. Include individual locators only when diagnosing a specific failure and apply the application's path/redaction policy. Never rely on logs to reconstruct failed imports or deleted data.

## Recording identity and migration

New recordings use `sha256:<lowercase hex>` of the original encoded file bytes as their canonical hash.
Derive their public UUID with UUIDv5 from the normalized, algorithm-prefixed hash using the fixed project namespace `e4fb3188-3350-5ec0-89e6-8816f025fc5a`, itself UUIDv5 of `https://github.com/mbsantiago/whombat/recordings` in `NAMESPACE_URL`.
Recording creation stores canonical metadata in the caller's transaction, including metadata scanned through `create_from_file`. Dataset registration verifies bytes through dataset storage, creates or reuses canonical metadata, and binds the recording in that same transaction. A recording's hash stays fixed through ordinary Python API updates.

```python
recording = await api.recordings.create(session, metadata)
recording = await api.recordings.create_from_file(session, file)
recording = await api.datasets.register_recording(session, dataset, path)
recording = await api.recordings.get_by_hash(session, recording_hash)
recording = await api.recordings.get_by_id(session, recording_id)
```

A recording cannot be looked up globally by a locator: locators are only meaningful within a storage.
Locator searches must use dataset/storage context or explicitly return multiple matches.

During migration, prefix legacy hashes as `md5:<lowercase hex>`.
Rehash accessible legacy recordings to SHA-256 and replace their public UUID with the SHA-256-derived UUID.
Previous UUIDs remain lookup aliases **only during migration**.
An unreadable legacy recording with a dataset binding retains its MD5 hash and old UUID until its bytes become accessible or the user removes its binding. The feature-branch storage migration deletes unbound legacy rows without dependent work. Unbound rows with dependent work stop the upgrade for repair.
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
Resolution selects a **locator, dataset and its storage**, not a storage alone.

1. An explicit dataset is authoritative: if its binding or file is unavailable, fail without falling back.
2. Otherwise try stored workflow provenance.
   Report its failure if it cannot be used, then try other bindings.
3. Prefer available local bindings over remote bindings.
   Within a tier, use stable dataset UUID order, never database query order.

If none can be opened, raise a storage-resolution error listing attempted bindings and typed failures.

```python
resolved = await api.recordings.resolve_storage(session, recording)
dataset = resolved.dataset
locator = resolved.locator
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
    session,
    exported,
    storage=LocalDatasetStorageConfig(
        storage_type="local", schema_version=1, root=Path("/mnt/audio")
    ),
)
```

For each exported locator, verify its file against the exported hash before creating or reusing a recording and its dataset binding. Missing, unreadable, or mismatched files create neither a recording nor a binding for that import item; report the failure so the caller can roll back for an exact copy or commit the available subset. For a legacy MD5 export with an accessible file, verify the MD5, then compute SHA-256 and create or reuse the corresponding recording; report the old-to-new identity mapping and use migration-only UUID aliases where needed. Imported database changes remain pending until the caller commits.

## Implementation audit

- Remove global audio-directory settings from target file-resolution paths.
  Audit `api.datasets`, `api.recordings`, `api.audio`, `api.spectrograms`, workflow APIs, import/export helpers, routes, schemas, and `system.settings` for `audio_dir` arguments or implicit settings lookups; use storage context or binding resolution instead.
- Before removing the legacy setting, resolve existing relative `Dataset.audio_dir` and `Recording.path` against it and migrate each dataset to an absolute local storage root with relative locators.
  Preserve existing file resolvability.
- Inspect each legacy `audio_dir` parameter before removal: it may represent storage context, import/export remapping, or a compatibility path.
