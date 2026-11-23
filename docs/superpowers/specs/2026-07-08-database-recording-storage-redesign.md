# Database Recording And Storage Redesign

## Summary

This spec redesigns how recordings are identified, located, and exported.
The current model stores file paths both on `Recording` and on `DatasetRecording`.
That creates ambiguity about which path is authoritative, makes some backend workflows bypass dataset context, and blocks support for non-filesystem storage backends.

The target model separates audio identity from audio location:

- `Recording` becomes a global, storage-agnostic metadata object.
- `DatasetRecording` becomes the dataset-scoped storage binding used to resolve bytes.
- `Dataset` remains the logical collection, but now owns a first-class storage configuration.
- File-backed operations resolve through explicit dataset context when available, and through a deterministic fallback strategy otherwise.
- Dataset exports remain the rich transport for recording metadata plus locator information.
- Annotation project, evaluation set, and model run exports become leaner by default and center on recording identity rather than bundled recording payloads.

This phase introduces the storage abstraction and removes the long-term need for `Recording.path`, but only implements local filesystem storage. S3 and other backends are explicitly deferred.

## Goals

- Remove `Recording.path` from the long-term canonical data model.
- Make recording identity independent of storage location.
- Make dataset-scoped storage binding explicit and first-class.
- Preserve portable URLs and external references across machines.
- Keep core media/domain objects pure and storage-agnostic.
- Improve portability of imports and exports.
- Prepare the schema and API shape for future storage backends.

## Non-Goals

- Implement S3 support in this phase.
- Support multiple storage configurations per dataset in this phase.
- Rework core semantic objects like `Clip`, `SoundEvent`, or `Sequence` to become dataset-bound.
- Design the full future import/export UX for all optional portability modes.

## Current Problems

### Duplicate path concepts

`Recording` currently stores a path, and `DatasetRecording` also stores a path.
This makes it unclear which one should be used to locate audio.

### Dataset context is not consistently enforced

Some backend paths currently resolve files through `Recording.path` instead of through dataset-scoped context.
That conflicts with the desired model where a recording may appear in multiple datasets.

### Dataset is tied directly to a local folder

`Dataset.audio_dir` currently acts as both semantic collection metadata and concrete storage configuration.
That blocks extension to S3 or other storage backends.

### Exports are too heavy and too coupled

Current export formats bundle a large amount of recording information into annotation project, evaluation set, and model run exports.
That improves self-containment, but creates redundancy and makes the model less composable.

## Design Principles

- Identity and location must be separate concerns.
- Core audio objects should remain pure metadata objects.
- Dataset-specific file resolution should live in dataset-scoped bindings.
- Explicit context should win over fallback resolution.
- Fallback resolution should improve portability, not introduce hidden randomness.
- The first phase should land the right structure without over-designing future storage backends.

## Recommended Approach

The selected approach is:

- Keep `Recording` as the canonical global audio object.
- Remove `Recording.path` from the long-term model.
- Make `DatasetRecording` the authoritative dataset-scoped storage binding.
- Introduce a first-class dataset storage concept now, but only support local filesystem behavior in this phase.
- Keep semantic objects like `Clip` attached to `Recording`.
- Preserve optional dataset provenance in collection and workflow contexts without making it the semantic identity.
- Move non-dataset exports toward lean recording-identity-based payloads by default.

This approach preserves the existing conceptual distinction between a recording as a piece of audio and a dataset as a place where that audio is made available.

## Architecture

### Recording

`Recording` becomes the global audio identity and metadata object.
It stores:

- internal numeric database ID
- canonical hash string
- public UUID (deterministic from SHA-256 for new and migrated recordings; unchanged only for unresolved MD5 legacy rows)
- duration, sample rate, channels
- recording date and time
- coordinates
- rights
- global tags, notes, features, and owners

It does not store storage location.

### Dataset

`Dataset` remains the user-facing logical collection.
In this phase, each dataset has exactly one storage configuration.

This preserves the current mental model while decoupling the dataset from a hard-coded local folder concept.

### DatasetStorage

A new first-class `DatasetStorage` concept is introduced.
It is attached one-to-one to a dataset and represents how files for that dataset are resolved.

In this phase, only a local filesystem storage variant is implemented. Its config owns an absolute root directory, including paths on external drives; there is no global application audio/storage root in the target model. Dataset-recording locators are stored relative to this storage root. Local storage operations also accept concrete absolute paths within the root as input and normalize them to relative locators; `..` and symlink escapes are rejected. The schema and service boundary should still be designed so future backends like S3 can be added without reworking the higher-level API.

### DatasetRecording

`DatasetRecording` becomes the authoritative dataset-scoped storage binding between a dataset and a recording.

It stores:

- dataset reference
- recording reference
- dataset-specific locator information

In this phase, the locator is a local relative path inside the dataset storage.

There is exactly one `DatasetRecording` per `(dataset, recording)` pair.

### Core media/domain objects

The following stay pure and storage-agnostic:

- `Recording`
- `Clip`
- `SoundEvent`
- `Sequence`

These objects represent metadata and semantic identity, not a specific storage source.

### Collection and workflow provenance

Collection and workflow contexts may store where a recording was accessed from.
That provenance belongs on the collection or membership side, not on the core audio objects.

Examples include dataset browsing, annotation tasks, evaluation set membership, and model run related membership records.

## External Identifier Strategy

### Recording UUID

New and successfully migrated recordings use a deterministic public UUID derived from their canonical SHA-256 hash (`sha256:<lowercase hex>`). Derive the UUID with UUIDv5 using the normalized algorithm-prefixed hash string as input and the fixed project namespace `e4fb3188-3350-5ec0-89e6-8816f025fc5a` (UUIDv5 of `https://github.com/mbsantiago/whombat/recordings` in `NAMESPACE_URL`). This produces identical UUIDs across installations. Never derive a new UUID from a database-local ID.

When an accessible legacy recording is rehashed, update its public UUID alongside the hash. During migration, resolve its previous UUID through a temporary alias so references can be transitioned. Retire alias lookup and alias rows after migration; old external links to upgraded recordings then intentionally stop resolving. Legacy rows whose bytes cannot be read retain their MD5 hash and existing UUID until they can be migrated or otherwise resolved.

Reasons:

- stable across machines and re-imports
- consistent with the rest of the system using UUIDs
- safer and cleaner in URLs than raw hash strings
- avoids exposing the raw hash representation everywhere

### Recording hash

The canonical hash is algorithm-prefixed. New registrations compute only `sha256:<lowercase hex>` of the original encoded file bytes. During migration, prefix existing MD5 hashes as `md5:<lowercase hex>`, then compute and replace them with SHA-256 when their bytes are available through a dataset binding. Do not compute MD5 for each new registration to search for legacy rows. Unavailable legacy recordings remain MD5-based temporarily; this can produce two rows for identical bytes when a new usable SHA-256 registration cannot be matched to an inaccessible MD5 row. When the legacy bytes become available and yield an existing SHA-256 hash, merge the legacy row into the existing SHA-256 row rather than inserting a duplicate hash. Migrate dependent references and dataset bindings transactionally; temporarily alias the legacy UUID to the surviving row. Preserve populated scalar fields on the surviving SHA-256 row, fill missing values from the legacy row, union compatible tags/notes/owners/features without duplicates, and report conflicting nonempty scalar values. If both rows have a binding in the same dataset, keep the SHA-256 row's locator when it is readable. If that locator is unavailable but the legacy locator is readable, keep the legacy locator instead and report the substitution. If neither locator is readable, do not merge those rows until the binding can be repaired. Record the unselected locator and the decision in the migration audit/recovery report.

### Internal numeric IDs

Internal numeric IDs remain valid for relational convenience inside the database, but are never used as stable external identifiers.

## API And URL Design

### Canonical route style

Resource identity belongs in the path, not in query parameters.
Required dataset context should therefore be encoded in the path for dataset-scoped file-backed operations.

Examples:

- `/datasets/{dataset_uuid}/recordings/{recording_uuid}`
- `/datasets/{dataset_uuid}/recordings/{recording_uuid}/audio`
- `/datasets/{dataset_uuid}/recordings/{recording_uuid}/spectrogram`
- `/datasets/{dataset_uuid}/clips/{clip_uuid}`

This keeps route semantics explicit and portable across machines as long as stable external UUIDs are used.

### Route depth

Paths should stay explicit but shallow.
The design should avoid deeply nested route chains that make a single workflow URL hard to understand.

## Data Model Direction

### Recording

Long-term target:

- keep `id`
- keep `hash`
- derive deterministic public UUIDs from SHA-256 hashes for new and migrated recordings; retain old UUIDs temporarily for unresolved MD5 rows
- remove `path`

### Dataset

Long-term target:

- keep dataset as the logical collection
- remove `Dataset.audio_dir` and the global audio-directory setting from the target file-resolution model
- attach exactly one `DatasetStorage`; local storage config supplies its absolute root

### DatasetStorage

Long-term target:

- one-to-one with dataset in this phase
- typed storage configuration
- local filesystem variant implemented now
- backend-neutral enough to support S3 later

### DatasetRecording

Long-term target:

- unique on `(dataset_id, recording_id)`
- one dataset-specific locator per pair
- authoritative for file resolution in dataset context

This replaces the current effective many-path behavior inside a single dataset. Removing a dataset binding, including the last one, retains the global `Recording` and its dependent work. A recording without bindings remains available for metadata lookup; file-backed operations resolve through an available dataset binding.

### Python creation and binding APIs

`api.recordings.create(session, metadata)` persists supplied `RecordingCreate` metadata and rejects an existing identity. `api.recordings.get_or_create` reuses an existing identity. `api.recordings.create_from_file(session, file)` scans encoded bytes and saves their metadata. These operations can leave global metadata without a dataset binding.

`api.datasets.register_recording(session, dataset, path)` scans an existing file through the dataset's storage, creates or reuses recording metadata, and binds it to that dataset at a normalized path. `api.datasets.add_recording(session, dataset, recording, path)` verifies a file's encoded bytes against existing metadata by default and binds it; `verify=False` accepts a trusted locator. Both calls return the recording on a same-path retry and reject an attempt to bind the same recording at another path. `api.datasets.add_recordings(session, dataset, entries)` bulk-binds trusted `(recording, locator)` pairs, returning per-locator binding outcomes. `api.datasets.register_recordings` composes metadata scanning, bulk metadata creation, and `add_recordings`. `api.datasets.update_recording_path(session, dataset, recording, new_path)` is the explicit operation for changing a bound path. Removing a binding or deleting a dataset retains the global metadata. All database changes remain in the caller's transaction.

### Workflow provenance storage

Where durable provenance is needed for collection objects, store it on membership or workflow records rather than on core media objects.

That provenance is advisory for later resolution and should not redefine semantic identity.

## File Resolution Model

### Explicit dataset context is authoritative

If a file-backed operation is invoked from a dataset-scoped view or route, the specified dataset is the source of truth for resolution.

### Provenance is preferred, not mandatory

Collection and workflow objects may remember which dataset context was used when they were created or assembled. When explicit dataset context is missing, try that provenance first. If its binding or underlying file is unavailable, report the failed preference and try another available binding deterministically. Do not silently hide the provenance failure. Explicit dataset context is authoritative: if its binding or file is unavailable, return an error rather than falling back.

### Deterministic fallback is allowed

If neither explicit dataset context nor valid provenance is available, the system may resolve bytes through any available `DatasetRecording` for the target `Recording`, using a deterministic preference order.

Preferred order:

1. explicit dataset context (never fall back on failure)
2. stored provenance dataset, if available (report failure before falling back)
3. another available binding chosen by a documented deterministic rule, preferring local storage over remote storage

### Why fallback is allowed

This improves portability of annotation project, evaluation set, and model run imports.
Those artifacts should not require the exact original dataset structure in order to remain usable.

### Ambiguity rule

Candidates of the same storage preference tier should be ordered by stable dataset UUID. If a chosen candidate is unavailable, try the next candidate and report failures; if none can be opened, return a storage-resolution error with the attempted bindings. Never choose based on database query order. An ambiguity error is reserved for cases where the documented ordering cannot distinguish candidates.

## Main Workflows

### Dataset creation and explicit recording registration

At the Python API level, creating a dataset stores one storage configuration but does not scan the storage or register recordings. API callers can register individual locators, register a supplied batch, or explicitly invoke scan-and-register. Listing files in a storage does not itself change the database.

At the web-app level, creating a dataset should, by default, invoke scan-and-register immediately after dataset creation. For local filesystem storage, discovery recursively walks supported audio files under the configured root. This is a web-app workflow composed from explicit Python API operations, not implicit behavior of `api.datasets.create`. The current UI has no way to register recordings afterward, so the default must be full scan; an opt-out may be added later alongside a registration UI. Scan failures must be surfaced to the user rather than presenting an empty dataset as a successful import. Keep the dataset and successfully registered recordings if individual files fail; report counts and per-file failures, and allow the scan to be retried. Retrying must not duplicate bindings or silently replace an existing binding's locator. A storage-wide discovery failure should also leave the created dataset in place and report that no scan completed.

For each locator selected for registration:

1. validate that the locator belongs to the dataset's storage and resolves to an available audio file
2. hash the file using the canonical algorithm
3. derive the recording UUID from the SHA-256 hash or reuse an existing SHA-256 recording with that hash
4. create or reuse the global `Recording`
5. create the dataset-scoped `DatasetRecording` binding

The explicit scan-and-register operation applies these steps to discovered files. The web app calls it as part of its default creation workflow; the Python dataset-creation method does not.

Bulk database inserts produce result lists whose order depends on database execution. Creation outcomes carry their keys and input values; batch registration and bulk-binding reports identify entries by locator. Callers associate results by hash or locator; report category lists have unspecified order. Supplied locator order determines the first binding for duplicate content, with scans using lexically sorted locators. Individual metadata or binding failures appear in the report; successfully created global metadata remains available if its binding fails.

### Duplicate content inside one dataset

If multiple files inside the same dataset resolve to the same recording hash:

- import should not fail
- only one `DatasetRecording` binding should be kept: sort discovered locators lexicographically and bind the first on an initial scan
- on subsequent scans, preserve an existing binding's locator even if an earlier-sorting duplicate appears; report other locators as duplicates rather than replacing it
- duplicates should be reported through logging and included in the scan result in this phase
- the model should leave room for future UI surfacing of duplicate-location issues

### Dataset browsing

Dataset pages and related navigation use explicit dataset-scoped routes.
All byte-producing actions from those views resolve through that dataset.

### Annotation projects

Annotation projects continue to reference pure domain objects.
Where the workflow needs a preferred source for audio resolution, that provenance can be stored on membership or task-related records.

When spectrogram or audio access is needed, resolution uses:

1. explicit dataset context if present
2. stored provenance if present
3. deterministic fallback to any available binding

### Evaluation sets and model runs

The same rule applies to evaluation sets and model runs.
Semantic identity stays global, while file resolution uses explicit dataset context first and fallback second.

## Export And Import Direction

### Dataset exports

Dataset exports remain the rich transport for:

- recording identity
- recording metadata
- dataset-scoped locator information
- dataset-specific structure needed to reconstruct the dataset locally

An absolute local storage root is installation-specific and must **not** be included in dataset exports. Export the storage type, configuration schema version, recording identities, and storage-relative locators without the machine's absolute root. Import of a local-backed dataset requires the caller to supply a new absolute root through local storage configuration; fail clearly if none is provided. Before creating a dataset-recording binding, open each locator under that root and verify its file content against the exported recording identity. For a legacy `md5:<digest>` export, compute MD5 to verify that identity **only in this legacy import/migration path**, then compute SHA-256 and create or reuse the SHA-256 recording/UUID. Report old-to-new identity mappings and handle any old UUID as a migration-only alias when applicable. Normal new-file registration still computes SHA-256 only. Missing files and hash mismatches are per-locator failures: report the failed locator and reason, and create neither a recording nor a binding for that import item. Existing database recordings remain unchanged. The caller can roll back for an exact copy or commit the verified subset after reviewing the import report. Report successful bindings and failures per exported item; the caller owns the database commit. This portable export descriptor is not the same as the complete persisted runtime storage config.

### Annotation project, evaluation set, and model run exports

These exports should become leaner by default.
They should primarily transport recording identity and workflow data rather than embedding full recording/location payloads.

This reduces redundancy and makes the formats more composable.

### Optional rich export later

Future work can add a selectable richer or self-contained export mode for cases where standalone portability is more important than compactness.

### Lean import behavior

Lean imports should:

- resolve recordings by public UUID or algorithm-prefixed canonical hash, accepting old UUID aliases for upgraded rows only during migration
- not require the exact original dataset structure
- not fabricate provenance if none is provided
- remain usable as long as matching recordings exist locally through at least one dataset binding

## Error Handling

### Missing dataset binding in explicit context

If a file-backed request is dataset-scoped and no matching `DatasetRecording` exists, the backend should return a clear not-found or invalid-context error.

### Missing underlying file or object

If a `DatasetRecording` exists but the underlying storage locator cannot be resolved, the backend should return a storage-resolution error tied to that dataset context.

### Legacy path usage during migration

Transitional code should fail loudly when an old path tries to resolve audio directly from `Recording.path` without dataset context or supported fallback logic.

### Lean import with unresolved recordings

If imported workflow artifacts reference recordings that do not exist locally, the system should report unresolved recording identities clearly.

## Migration Strategy

### Staged migration

This should be implemented as a staged migration rather than a single cut-over.

Suggested phases:

1. introduce `DatasetStorage`, SHA-256 hashing and deterministic UUID derivation for new recordings
2. prefix existing MD5 hashes, audit their bindings, and rehash accessible legacy files; update the UUID of each upgraded row and temporarily alias its previous UUID
3. leave unreadable legacy rows with their MD5 hash and old UUID; report them instead of fabricating SHA-256 identities. If a later rehash matches an existing SHA-256 row, merge references and bindings into that row transactionally, preserving the former UUID as a migration-only alias
4. add or migrate all file-resolution flows to use dataset bindings and resolution services
5. redesign exports and imports to use lean recording-identity-based non-dataset artifacts
6. remove remaining dependency on `Recording.path` only after the migration safety audit passes
7. retire migration-only UUID aliases at a documented cutover; old links to upgraded rows then cease to resolve

### Migration safety requirement

The storage migration maps legacy recording locations into dataset-scoped storage bindings before removing `Recording.path`. Recordings with dataset bindings keep their resolvable locations for existing installations. Downgrade reconstructs a legacy path from bindings and storage roots where the result is unambiguous; ambiguous recovery stops with a clear error.

### Unbound recording audit

The feature-branch migration audits `Recording` rows without `DatasetRecording` bindings. It binds rows whose legacy location falls under a known dataset root and retains unmatched recording metadata, including rows with dependent work. The audit reports legacy paths that cannot yet be mapped to a dataset and preserves the information needed for repair before removing `Recording.path`. After upgrade, Python API creation and binding removal may leave recordings without bindings.

### Legacy compatibility window

During the transition period, old call sites may still exist.
The implementation plan should include a repo-wide audit of every path that reads `Recording.path`, assumes `Dataset.audio_dir` semantics, or resolves a file through the global audio-directory setting. Migrating existing relative paths must reconstruct their absolute roots from the legacy configuration before removing that setting; do not lose existing resolvability.

## Testing Strategy

The most important tests for this redesign are:

1. dataset import with reused recordings across datasets
2. duplicate-content files within one dataset
3. spectrogram/audio/download resolution from dataset-scoped views
4. spectrogram/audio/download resolution from annotation, evaluation, and model-run views with:
   - explicit dataset context
   - stored provenance only
   - fallback to another available binding
5. lean export/import round trips for annotation projects, evaluation sets, and model runs
6. portable URL behavior using stable external UUIDs
7. migration integrity, especially preservation of existing path resolvability

Tests should verify that:

- recordings deduplicate correctly by hash
- SHA-256-derived recording UUIDs are stable; upgraded legacy UUIDs change with temporary migration-only aliases
- `DatasetRecording` uniqueness is enforced
- metadata creation and file scanning can leave a recording unbound; removing the final binding retains metadata and dependent work
- same-path registration and add-recording retries return the recording; a path change uses `update_recording_path`
- fallback resolution is deterministic
- the system does not silently resolve to the wrong dataset when an explicit dataset or preferred provenance should have been used
- partial batch registration leaves commits and outer rollbacks to the caller; errors while flushing the caller's preexisting pending changes are not mislabeled as per-locator failures
- bulk creation and registration tests associate returned objects by hash or locator, while duplicate-binding tests verify first-locator selection independently of result order

## Open Future Work

The following are intentionally deferred:

- S3-backed dataset storage
- additional storage backends
- multiple storage bindings per dataset
- richer import/export options and user-facing portability controls
- UI surfacing of duplicate file content within datasets

## Final Direction

This redesign keeps audio semantics global and storage resolution dataset-scoped.
That makes the backend more internally consistent, improves portability, and opens the path to cloud-friendly storage without forcing that implementation into the current sprint.
