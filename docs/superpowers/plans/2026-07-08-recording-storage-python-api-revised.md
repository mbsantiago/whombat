# Recording Storage Redesign: Revised Implementation Plan

> Implements [the redesign spec](../specs/2026-07-08-database-recording-storage-redesign.md) and its [Python API companion](../specs/2026-07-08-database-recording-storage-redesign-architecture.md). **Supersedes** `2026-07-08-recording-storage-redesign.md` for future implementation. That earlier plan describes `Path`-only storage access, a global audio root, implicit Python dataset scanning, and permanent path assumptions that are no longer the target. No implementation work is claimed by this plan.

## Starting point (verified in the current tree)

- Already present: `models.DatasetStorage` one-to-one with a dataset, `DatasetRecording` uniqueness on `(dataset_id, recording_id)`, storage registry/local filesystem prototype under `core/storages/`, and preliminary dataset-scoped audio/spectrogram routes. Keep these foundations and evolve them; do not re-create them.
- The current storage protocol is in `core/storages/registry.py` and exposes `resolve_path`, `list_audio_files`, `get_recording_path`, and `from_config`; the local config has only `base_path`. Neither supports `update_config`, a managed binary reader, upload, typed errors, or version/type discriminators inside config.
- `DatasetAPI.create` currently scans and registers immediately. `DatasetAPI.add_file/add_recording/add_recordings` and `RecordingAPI.create/create_many` rely on `Recording.path`, `Dataset.audio_dir`, and/or ambient `settings.audio_dir`. `DatasetAPI.import_dataset` commits its own session.
- `Recording.uuid` defaults to UUID4, `Recording.hash` contains unprefixed MD5, and both `Recording.path` and `DatasetRecording.path` exist. `core/files.py` calls `compute_md5_checksum` despite its SHA-256 docstring. Several legacy routes still read `settings.audio_dir / recording.path`.
- Alembic revision `2579e911fbdb` has **already** added `dataset_storage`, storing `json_object('base_path', audio_dir)`, and deletes orphan recording rows. Its comments/checkmarks in the old plan are not a reliable indicator of what is still pending; inspect actual migrations and tests. Do not edit an already-shipped migration to change databases that have already applied it.
- Current AOEF import/export and `soundevent` conversions assume file paths. Workflow exports are not yet lean. Existing tests and fixtures create recordings from paths and assume Python dataset creation scans files.

## Cross-cutting rules

1. Build storage core methods first, then dataset wrappers. `storage.update_config(new_config)` is the validation and instance-update primitive; `api.datasets.update_storage_config` invokes it and persists the validated replacement without committing.
2. Use the caller-provided `AsyncSession` throughout. No Python API method commits or rolls back the caller's outer transaction. Per-file failures in a batch must not poison successful entries; document that starting a savepoint may flush unrelated caller changes before the savepoint.
3. Keep local storage roots **absolute** in persisted runtime config. Remove the global application audio-root setting from the final model. Locators are storage-relative and must be contained within the root, including after symlink resolution.
4. New content hashes are `sha256:<lowercase hex>` of original encoded bytes; new UUIDs derive from a single fixed project namespace and the normalized prefixed hash. Legacy MD5 rows are prefixed `md5:` and upgraded only when their files are accessible. Old UUID aliases exist during migration, not permanently.
5. Keep existing installations resolvable throughout transition. Do not drop a path column, remove the old setting, or delete a legacy row before its data and dependent references have been safely mapped. Storage writes cannot be rolled back with SQL transactions.
6. Focus this plan on the Python API and necessary backend compatibility. **Do not implement the web-app dataset creation/scan workflow in this plan**; it is deferred to the Aven task “Design web-app dataset creation and scan workflow”. Other route adapters may be updated where required by Python API changes.

## 0. Baseline and migration-safety inventory

**Inspect:** `models/{dataset,recording}.py`, `schemas/{datasets,recordings}.py`, `core/storages/`, `api/{datasets,recordings,audio,spectrograms}.py`, `api/io/aoef/`, `routes/{audio,spectrograms,datasets}.py`, `system/settings.py`, current Alembic history, and `back/tests/conftest.py`. Extend the existing path audit at `docs/superpowers/plans/notes/2026-07-08-recording-path-audit.md` to cover settings and storage prototype call sites.

- [ ] Record current DB head, model/schema fields, local config payloads, hash/UUID formats, and all direct `Recording.path`/`Dataset.audio_dir`/`settings.audio_dir` uses. Categorize usages as identity, file access, export, route, filter, fixture, or migration. Include `filters/recordings.py` and workflow APIs; a text search after each stage is an exit gate.
- [ ] Back up representative pre-`2579e911fbdb` and post-`2579e911fbdb` databases for upgrade tests. Verify what the old orphan-deletion migration actually did. **No new migration can resurrect rows deleted by an already-applied revision**: document backup-based recovery for affected installations and ensure later migrations never delete unbound recordings.
- [ ] Capture baseline focused tests and existing failures before edits: from `back/`, run `uv run pytest tests/test_database/test_migrations.py tests/test_api/test_datasets.py tests/test_api/test_recordings.py tests/test_api/test_audio.py -q`; also run `uv run ruff check src tests` and `uv run ty check src` (verify local CLI syntax). Do not treat preexisting failures as regressions.
- [ ] Decide and freeze the project UUID namespace and exact UUID derivation input (`sha256:<lowercase hex>`); add golden-vector tests before writing production hashes. Freeze the Python report/result/exception shapes from the companion spec.

**Gate:** audit accounts for every old path/root reader; backup fixtures and golden-vector expectations exist.

## 1. Implement the storage protocol and local backend (before dataset API)

**Files:** `core/storages/types.py` (new), `core/storages/registry.py`, `core/storages/filesystem.py`, `core/storages/__init__.py`, `core/__init__.py`, new `tests/test_core/test_storages.py` (or corresponding existing test layout).

- [ ] Define a typed, structural `Storage[ConfigT]` protocol and typed errors for invalid locator, missing object, inaccessible storage, and permission denial. Define status as a diagnostic snapshot; an operation must still raise its own error. Move protocol definitions out of `registry.py`, keeping registry/factory there.
- [ ] Define Pydantic config with `storage_type` and `schema_version`; local config accepts an absolute root even when its drive is currently unmounted. Reject unsupported versions/type mismatches; avoid using `DirectoryPath` where it would reject an unmounted but valid root. Existing legacy rows without these fields need a separate DB upgrade in step 2.
- [ ] **Implement `LocalFilesystemStorage.update_config(new_config)` first.** Validate a full replacement using its registered schema; reject type changes; leave the old instance unchanged on validation error; update only the in-memory instance on success. Expose the validated config read-only. Write unit tests for valid root changes, invalid config, wrong type/version, and unchanged state on failure.
- [ ] Implement `list_locators()` as a local iterable, `has_locator()` (False only for absence), `generate_locator(metadata)` (hash-informed), `open_recording(locator)` as a closing context manager for a seekable binary reader, a write operation that reports whether it created an object, and guarded removal of an unregistered upload. Prevent absolute/`..`/symlink escapes and overwrite races. Test traversal and symlink cases, external-drive roots, missing roots, file-not-found versus permission/backend errors, lazy seek and close, and a hash-based generated locator.
- [ ] Make `build_storage(config)` validate through registry schema, explicitly register built-in local storage at bootstrap rather than relying on import side effects, and test unknown type/version/mismatched registration. During the stage-1-to-stage-2 transition, support reading existing unversioned local config **only through an explicit legacy adapter**; do not mistake it for a valid versioned config or prevent pre-migration databases from loading. Remove that adapter once step 2 normalizes all stored configs. Keep the existing `resolve_path` only as transitional glue until callers use `open_recording`.

**Gate:** core storage tests and type checks pass; neither storage config update nor factory accesses the database or global audio settings.

## 2. Persist config safely and remove implicit Python create-time scanning

**Files:** `models/dataset.py`, `schemas/datasets.py`, `api/datasets.py`, `migrations/versions/<new_revision>_normalize_local_storage_config.py`, `tests/test_database/test_migrations.py`, `tests/test_api/test_datasets.py`, `tests/conftest.py`.

- [ ] Add a forward Alembic revision to normalize existing `dataset_storage.config` payloads: keep `storage_type` column; add matching `storage_type` and `schema_version` in JSON; convert the old `base_path` to an **absolute** local root using legacy `settings.audio_dir` plus each dataset's old `audio_dir` where appropriate. Inspect real old payload/path combinations first; never blindly prefix an already absolute path. Abort with a repairable audit when a root cannot be reconstructed. Use SQLAlchemy/Python migration logic compatible with SQLite and PostgreSQL (the old `json_object` backfill is SQLite-specific).
- [ ] Preserve `Dataset.audio_dir` and `DatasetRecording.path` for this compatibility stage. Treat the dataset-recording path as the storage-relative locator and avoid exposing the obsolete root as the source of truth. Do not assume orphan rows are invalid; metadata-only recordings are supported.
- [ ] Make `DatasetAPI.create(session, ..., storage=...)` persist the dataset/config **without listing files**. Keep the one-to-one relationship and type/config agreement. Update fixtures/tests that currently expect implicit scanning; add a test that a directory containing audio yields zero dataset bindings after Python `create`.
- [ ] Implement `DatasetAPI.get_storage` and `update_storage_config`: instantiate backend from the DB config, call its **core `update_config`**, persist `storage.config` and type together in the caller's session, never commit. Test root changes, no lost locators, invalid replacements leaving DB unchanged, and temporary root unavailability.
- [ ] Identify routes that currently rely on implicit Python `create` scanning and document the behavior change as a rollout dependency on the deferred web-app dataset/scan task. Do **not** implement route-level scan orchestration, progress, or UI changes here, and do not put scanning back into Python `create`. Avoid shipping a broken web create flow by coordinating the eventual rollout with that deferred task.

**Gate:** existing DB upgrade is non-destructive and resolvable; Python `create` is side-effect-free with respect to recordings; core config update is the single validation path.

## 3. Registration, reporting, upload, and identity for new recordings

**Files:** `api/datasets.py`, `api/recordings.py`, `schemas/{datasets,recordings}.py`, `core/files.py`, `core/storages/`, `tests/test_api/{test_datasets,test_recordings}.py`, new core hashing tests.

- [ ] Add streaming SHA-256 over encoded file bytes and deterministic UUID derivation with golden vectors. Prefix normalized hashes. Replace new-file registration's MD5/path code; keep MD5 verification only for legacy migration/import. Untangle `RecordingAPI.create` into metadata-only creation requiring a canonical hash and dataset registration from bytes, rather than trying to read `Recording.path`. Existing methods may need short-lived adapters until call sites migrate.
- [ ] Implement `register_recording(session, dataset, locator)` returning a global `Recording`, using storage validation/open, media info/hash extraction, global hash-based upsert/reuse, and exactly one dataset binding. Never silently change a bound locator. Test same content in two datasets, missing/unsafe locators, unreadable audio, identity mismatch, and metadata-only unbound rows.
- [ ] Implement `RegistrationReport` with `registered`, `already_bound`, `duplicates`, `failures`, counts and associated `Recording` on already-bound/duplicate entries. `register_recordings` takes supplied locators; `scan_and_register_recordings` enumerates local locators recursively, sorts lexically, and reuses the registration primitive. Continue after per-file failures. Preserve the first binding for duplicate bytes in one dataset; preserve it on retry, and log/report duplicates. Storage-wide discovery failures raise.
- [ ] Isolate database changes for each locator with a savepoint or equivalent, without committing or rolling back the outer session. Explicitly test the `begin_nested()` pre-savepoint flush of caller pending changes: if that flush fails, propagate a session error, not a per-file report entry. Test caller commit versus rollback, partial success, duplicate retries, and concurrent same-hash/locator uniqueness races.
- [ ] Implement `upload_recording` atop storage's locator generation/write plus registration. Return `UploadResult(recording, locator, created_new)`. Reject collisions without overwriting; if registration fails after creating an object, delete only the newly created object and report cleanup failure with orphan locator. Provide guarded manual cleanup for a caller who later rolls back DB changes; tests must verify rollback does not delete bytes automatically, nor does cleanup delete a preexisting/referenced file.
- [ ] Add `remove_recording(s)` as dataset-binding removal, separate from storage-object deletion. Review global-recording deletion behavior: removing the last binding must not automatically delete metadata-only recordings, clips, or workflow references.

**Gate:** new registrations and uploads never require `Recording.path` or `settings.audio_dir`; transactions are caller-owned and partial reports are accurate.

## 4. Migrate existing MD5 identities without losing relationships

**Files:** new Alembic revision(s) for prefix/alias schema, a resumable migration service under `api/` or `core/`, `models/recording.py`, relationship models, `tests/test_database/test_migrations.py`, new migration service tests.

- [ ] Prefix existing unprefixed MD5 hashes (`md5:<lowercase hex>`) with collision audits. Add a **temporary** old-UUID alias mapping for rows upgraded to deterministic SHA-256 UUIDs. Decide migration cutoff in release procedure; aliases are not permanent. Keep unavailable legacy rows with their MD5 hash and original UUID, report them, and never auto-delete them.
- [ ] Audit `(dataset_id, recording_id)` bindings and actual file availability. Rehash only accessible legacy objects through their dataset storage reader, using SHA-256 of encoded bytes. For each successfully rehashed row, atomically update hash and UUID, retaining the old UUID as migration-only alias. Make the process idempotent/resumable and avoid long-held DB locks while hashing large files.
- [ ] If the SHA-256 hash already belongs to a different recording, merge into that survivor transactionally: repoint all FKs and membership/association rows (clips, annotations, events, workflow data, notes/tags/owners/features), union compatible collections, retain survivor's populated scalar fields, fill empty values, report scalar conflicts, transfer legacy-only dataset bindings, and transfer old UUID as a temporary alias. For a duplicate dataset binding choose the readable SHA-256 locator, else the readable legacy locator; defer merge if neither works. Persist an audit/recovery record of unselected locators. If a merge fails, neither row nor its references may be partially changed.
- [ ] Test aliases, unresolved MD5 rows, a later duplicate discovered after SHA-256 registration, multi-dataset bindings, metadata conflicts, FK/unique-constraint collisions, merge rollback, and fixture DB upgrades. Preserve any legacy-import UUID-to-new-UUID mapping during the alias window.

**Gate:** all accessible legacy recordings are reconciled; unresolved rows are reported and retain existing identity; no associated data is lost. The previous migration's historical orphan deletion is explicitly documented as a backup-recovery limitation.

## 5. Resolve bindings and move audio decoding behind storage

**Files:** `core/storages/resolver.py` (new), `api/recordings.py`, `core/audio.py` (new), `api/audio.py`, `api/spectrograms.py`, `api/__init__.py`, `routes/{audio,spectrograms}.py`, associated API/route tests.

- [ ] Implement pure candidate ordering on `(storage tier, stable dataset UUID)` and DB-aware resolution returning **binding + storage + locator**. Explicit dataset must fail if missing/unopenable; without it try provenance, report a failed preference, then deterministic local-first fallback. Check actual accessibility, not just type or query order. Include attempted candidates and typed errors when none work. Retain old resolver adapters only while remaining routes migrate.
- [ ] Implement synchronous `core.audio` functions on a caller-owned seekable reader for media info, full audio, and frame/time-bounded decoded samples. Preserve existing audio-parameter processing (`time_expansion`, resampling, filtering, WAV/PCM stream encoding) when extracting path-bound logic from `api/audio.py`. Test cursor behavior, closing, frame/time versus byte offsets, large-file bounded reads, and existing stream Range behavior.
- [ ] Export an `AudioAPI` instance as `api.audio` with async `read_recording`, `read_clip`, `read_samples`, `read_bytes`. It resolves source and opens/closes the reader, offloading blocking I/O/decoding as appropriate; raw `read_bytes` is encoded source bytes, not generated WAV/PCM bytes. Keep generated WAV/PCM streaming in a separate route helper.
- [ ] Refactor spectrogram calculation to consume resolver-backed audio/Core audio without ambient root or `Recording.path`. Convert preliminary dataset-scoped routes and legacy global routes to the same API: explicit dataset routes never fall back, global/workflow routes do. Preserve current route contract for the existing client as far as possible, but do not leave old direct path resolution.
- [ ] Test multiple datasets, missing explicit binding, missing file, failed provenance then fallback, deterministic UUID tie-breaking, no available source, audio chunk and spectrogram correctness, and no full-file buffering of local audio on bounded reads.

**Gate:** file-backed Python and route operations are storage-backed; searches find no direct audio loads via `Recording.path`.

## 6. Redesign dataset import/export and workflow artifacts

**Files:** `api/datasets.py`, `api/io/aoef/{datasets,recordings}.py`, `api/{annotation_projects,evaluation_sets,model_runs}.py`, `api/io/aoef/{annotation_projects,evaluation_sets,model_runs}.py`, route adapters, schema and IO tests.

- [ ] Define a portable dataset export descriptor (storage type/version **without absolute root**) and relative locators alongside recording identity/metadata. Inspect whether current `soundevent` AOEF `DatasetObject` can represent this; if not, introduce a documented Whombat envelope/adapter instead of quietly inserting unsupported AOEF fields. Retain legacy import compatibility where feasible.
- [ ] Change Python dataset import to require a caller-supplied local storage config with absolute root. Import all exported identities/metadata; verify each available file's hash before binding; report missing/mismatched locators as unbound recordings plus per-file errors. For an MD5 export, verify MD5 only on this legacy path, compute SHA-256 and report old-to-new mapping; unavailable legacy files remain MD5-identified. No Python import commits internally. Update CSV and `to_soundevent` conversions to get locators from bindings rather than global `Recording.path`.
- [ ] Make annotation-project, evaluation-set and model-run exports lean by default (recording identity plus workflow data). Imports resolve local identities by public UUID or prefixed hash, including migration aliases while active; clearly report unresolved references and do not invent dataset provenance. Keep dataset exports rich. Add round-trip tests, portable-root tests, missing-file partial import, and compatibility tests for existing AOEF fixtures.
- [ ] Add optional dataset provenance to the appropriate membership/task records only where necessary for later byte resolution. Core media objects remain global. Prefer explicit dataset > stored provenance > deterministic fallback; verify provenance does not redefine identity.

**Gate:** dataset exports contain no absolute local root; lean workflow artifacts round-trip; unresolved imports are reported and no unverified binding is created.

## 7. Remove legacy fields and cut over

**Files:** `models/{dataset,recording}.py`, `schemas/{datasets,recordings}.py`, `filters/recordings.py`, `system/settings.py`, `api/` and `routes/` callers, later Alembic revision(s), fixtures and docs.

- [ ] Finish a repository-wide path/root audit; migrate `Recording.path`, `Dataset.audio_dir`, old file-path filter/query fields, `get_by_path`, direct `settings.audio_dir` usage, and old `add_file`/path-based methods. Keep only the dataset-scoped locator; consider a schema/API compatibility window for existing client requests.
- [ ] Before dropping either old column, assert every formerly resolvable path has been mapped to a verified dataset binding or a documented, recoverable exception. Audit records without bindings; preserve metadata-only records. Do **not** repeat the earlier orphan-deletion behavior. Only then remove `Recording.path`, `Dataset.audio_dir`, the global audio root setting, and compatibility adapters in forward migrations.
- [ ] Remove temporary UUID-alias lookup/data at a documented migration cutover, while leaving still-unresolved MD5 rows with their existing UUIDs. Document that old UUIDs of upgraded rows cease to resolve after cutover. Do not claim links remain permanently portable across that identity change.
- [ ] Update backend reference/user docs and migration guidance, including absolute local config roots, portable exports, explicit Python scanning, session ownership, upload rollback cleanup, aliases, and backup recovery. Keep web-app UX changes tracked separately.

**Gate:** no remaining direct path/root accesses outside migration compatibility; tests verify upgraded and fresh databases, and `Recording.path` can be dropped without losing an accessible audio source.

## Validation and rollout

- Per stage: focused tests for touched core/API/migration modules, `uv run ruff check src tests`, `uv run ty check src`, and active diagnostics on changed Python files. Run commands from `back/`.
- Before cutover: `uv run pytest tests/test_database tests/test_api tests/test_routers tests/test_filters -q`, then `uv run pytest tests -q`; compare with baseline. Verify SQLite upgrades from both pre- and post-storage revisions, and PostgreSQL migration compatibility if supported in deployment.
- Run a dry-run upgrade audit on backed-up real databases: list unresolved MD5 rows, orphan metadata-only rows, missing paths, duplicate hashes, alias conflicts, and ambiguous root reconstruction. Require operator-visible output and a recovery/abort path before destructive steps.
- Rollout in stages: ship compatible schema/core first, migrate byte readers and imports, verify real data, then remove legacy fields/aliases in a separately gated release. The older implementation plan is not an execution checklist for these new semantics.
