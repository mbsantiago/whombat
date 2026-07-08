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
- deterministic public UUID derived from that hash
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

In this phase, only a local filesystem storage variant is implemented.
The schema and service boundary should still be designed so future backends like S3 can be added without reworking the higher-level API.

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

The public recording identifier should be a deterministic UUID derived from the canonical recording hash.

Reasons:

- stable across machines and re-imports
- consistent with the rest of the system using UUIDs
- safer and cleaner in URLs than raw hash strings
- avoids exposing the raw hash representation everywhere

### Recording hash

The canonical hash string remains the true integrity and deduplication key.
It may include algorithm prefixes such as `sha256:`.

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
- replace random public identity with deterministic UUID from hash
- remove `path`

### Dataset

Long-term target:

- keep dataset as the logical collection
- remove the idea that `audio_dir` alone is the defining storage model
- attach exactly one `DatasetStorage`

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

This replaces the current effective many-path behavior inside a single dataset.

### Workflow provenance storage

Where durable provenance is needed for collection objects, store it on membership or workflow records rather than on core media objects.

That provenance is advisory for later resolution and should not redefine semantic identity.

## File Resolution Model

### Explicit dataset context is authoritative

If a file-backed operation is invoked from a dataset-scoped view or route, the specified dataset is the source of truth for resolution.

### Provenance is preferred, not mandatory

Collection and workflow objects may remember which dataset context was used when they were created or assembled.
When explicit dataset context is missing, this provenance should be preferred.

### Deterministic fallback is allowed

If neither explicit dataset context nor valid provenance is available, the system may resolve bytes through any available `DatasetRecording` for the target `Recording`, using a deterministic preference order.

Preferred order:

1. explicit dataset context
2. stored provenance dataset
3. any available local dataset binding chosen by deterministic rule

### Why fallback is allowed

This improves portability of annotation project, evaluation set, and model run imports.
Those artifacts should not require the exact original dataset structure in order to remain usable.

### Ambiguity rule

If multiple candidate bindings exist and the deterministic rule cannot produce a clear winner, the system should surface an ambiguity error rather than silently choosing a random source.

The implementation plan should make the tie-break rule explicit so resolution behavior is reproducible and testable.

## Main Workflows

### Dataset registration and scanning

When a dataset is registered:

1. a dataset is created with one storage configuration
2. the storage is scanned for audio files
3. each file is hashed using the canonical algorithm
4. the recording UUID is derived from that canonical hash
5. the global `Recording` is created or reused
6. the dataset-scoped `DatasetRecording` binding is created

### Duplicate content inside one dataset

If multiple files inside the same dataset resolve to the same recording hash:

- import should not fail
- only one `DatasetRecording` binding should be kept
- duplicates should be reported through logging in this phase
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

### Annotation project, evaluation set, and model run exports

These exports should become leaner by default.
They should primarily transport recording identity and workflow data rather than embedding full recording/location payloads.

This reduces redundancy and makes the formats more composable.

### Optional rich export later

Future work can add a selectable richer or self-contained export mode for cases where standalone portability is more important than compactness.

### Lean import behavior

Lean imports should:

- resolve recordings by deterministic recording UUID or canonical hash identity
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

1. introduce `DatasetStorage` and deterministic recording UUID behavior
2. add or migrate all file-resolution flows to use dataset bindings and resolution services
3. redesign exports and imports to use lean recording-identity-based non-dataset artifacts
4. remove remaining dependency on `Recording.path`

### Migration safety requirement

No path should be lost during migration.
Removal of `Recording.path` is only safe after every currently resolvable recording has been transferred or recoverably mapped into dataset-scoped storage bindings.

The migration must preserve resolvability for existing user installations.

### Orphan audit requirement

Even though orphan recordings are not expected, the migration should not blindly assume they do not exist.
The migration plan should include an audit step that verifies whether any `Recording` rows lack `DatasetRecording` bindings and defines a repair or fail-safe path if that assumption is violated.

### Legacy compatibility window

During the transition period, old call sites may still exist.
The implementation plan should include a repo-wide audit of every path that reads `Recording.path` or directly assumes `Dataset.audio_dir` semantics.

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
- deterministic recording UUIDs are stable
- `DatasetRecording` uniqueness is enforced
- fallback resolution is deterministic
- the system does not silently resolve to the wrong dataset when an explicit dataset or preferred provenance should have been used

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
