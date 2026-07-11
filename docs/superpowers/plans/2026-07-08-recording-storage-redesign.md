# Recording Storage Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace `Recording.path`-centric file resolution with dataset-scoped storage bindings, introduce first-class dataset storage, and reshape exports/imports toward recording-identity-based portability without losing existing path resolvability.

**Architecture:** Keep `Recording`, `Clip`, `SoundEvent`, and `Sequence` as global metadata objects. Move all concrete file resolution behind `DatasetRecording` plus a new dataset storage abstraction, with explicit dataset-scoped routes for deterministic access and deterministic fallback resolution for workflow imports and non-dataset views. Roll the migration out in phases so existing installations keep working while path ownership moves from `Recording` to dataset-scoped bindings.

**Tech Stack:** FastAPI, SQLAlchemy ORM, Alembic, Pydantic, pytest, soundevent AOEF import/export, local filesystem storage.

## Global Constraints

- Remove `Recording.path` from the long-term canonical data model.
- Keep `Recording` as the canonical global audio object.
- Public recording identity must remain stable and aligned with the installed `soundevent` UUID semantics.
- Keep core media/domain objects pure and storage-agnostic: `Recording`, `Clip`, `SoundEvent`, `Sequence`.
- Introduce a first-class dataset storage concept now, but only support local filesystem behavior in this phase.
- Each dataset has exactly one storage configuration in this phase.
- `DatasetRecording` is authoritative for file resolution in dataset context.
- Enforce exactly one `DatasetRecording` per `(dataset_id, recording_id)`.
- Dataset-scoped file-backed operations should use stable external UUIDs in the path.
- Explicit dataset context wins over fallback resolution.
- Fallback resolution order must be explicit, deterministic, reproducible, and testable.
- Annotation project, evaluation set, and model run exports should move toward lean recording-identity-based payloads by default.
- No path should be lost during migration.
- Migration must preserve resolvability for existing user installations.

---

## File Structure

### Models and migrations

- Modify: `back/src/whombat/models/recording.py`
  Remove long-term path ownership from `Recording`, preserve UUID behavior aligned with `soundevent`, and keep metadata relationships intact.
- Modify: `back/src/whombat/models/dataset.py`
  Introduce `DatasetStorage`, reshape `DatasetRecording` uniqueness and storage locator responsibility.
- Modify: `back/src/whombat/models/__init__.py`
  Export new storage model.
- Create: `back/src/whombat/migrations/versions/<revision>_add_dataset_storage_and_prepare_recording_identity.py`
  Add new tables/columns/constraints and backfill data safely.
- Create: `back/src/whombat/migrations/versions/<revision>_drop_recording_path_after_resolution_migration.py`
  Final cleanup migration once code no longer depends on `Recording.path`.

### Storage and resolution services

- Create: `back/src/whombat/core/storages/registry.py`
  Storage registry and factory for dataset storage implementations.
- Create: `back/src/whombat/core/storages/filesystem.py`
  Local filesystem storage config and concrete storage class.
- Create: `back/src/whombat/api/recording_resolution.py`
  Deterministic dataset binding resolution for explicit context, provenance, and fallback.
- Modify: `back/src/whombat/api/audio.py`
  Resolve audio bytes through dataset bindings instead of `Recording.path`.
- Modify: `back/src/whombat/api/spectrograms.py`
  Resolve spectrogram source through dataset bindings.
- Modify: `back/src/whombat/api/recordings.py`
  Stop constructing full paths from `Recording.path`; expose storage-agnostic recording data.

### Schemas and routes

- Modify: `back/src/whombat/schemas/recordings.py`
  Remove exposed `path`, clarify recording UUID identity.
- Modify: `back/src/whombat/schemas/datasets.py`
  Add dataset storage schemas, keep dataset-scoped locator on `DatasetRecording`.
- Modify: `back/src/whombat/schemas/annotation_tasks.py`
  Add optional provenance reference if needed by API contract.
- Modify: `back/src/whombat/schemas/evaluation_sets.py`
  Add optional provenance-bearing association schema if needed by API contract.
- Modify: `back/src/whombat/routes/audio.py`
  Add dataset-scoped endpoints.
- Modify: `back/src/whombat/routes/spectrograms.py`
  Add dataset-scoped endpoints.
- Modify: `back/src/whombat/routes/datasets.py`
  Create/update datasets with storage config instead of direct `audio_dir` ownership.
- Modify: `back/src/whombat/routes/annotation_projects.py`
  Update exports/imports and file-backed resolution entry points.
- Modify: `back/src/whombat/routes/evaluation_sets.py`
  Update exports/imports and file-backed resolution entry points.
- Modify: `back/src/whombat/routes/model_runs.py`
  Update exports/imports and file-backed resolution entry points.

### Import/export conversion code

- Modify: `back/src/whombat/api/annotation_projects.py`
  Reshape export/import to prefer recording identity and optional provenance.
- Modify: `back/src/whombat/api/evaluation_sets.py`
  Same as above for evaluation sets.
- Modify: `back/src/whombat/api/model_runs.py`
  Same as above for model runs.
- Modify: `back/src/whombat/api/evaluations.py`
  Ensure evaluation export/import follows the new recording resolution assumptions.
- Modify: `back/src/whombat/api/clips.py`
  Carry dataset context or provenance into soundevent conversions where bytes are needed.
- Modify: `back/src/whombat/api/sound_events.py`
  Same for recording conversion in soundevent exports.

### Filters and queries

- Modify: `back/src/whombat/filters/recordings.py`
- Modify: `back/src/whombat/filters/clips.py`
- Modify: `back/src/whombat/filters/annotation_tasks.py`
- Modify: `back/src/whombat/filters/tags.py`
- Modify: `back/src/whombat/filters/notes.py`
- Modify: `back/src/whombat/filters/recording_notes.py`
- Modify: `back/src/whombat/filters/recording_tags.py`
  Update query assumptions that reference `Recording.path` or old dataset joins.

### Tests

- Modify: `back/tests/test_api/test_audio.py`
- Modify: `back/tests/test_api/test_recordings.py`
- Modify: `back/tests/test_api/test_datasets.py`
- Modify: `back/tests/test_api/test_annotation_projects.py`
- Modify: `back/tests/test_api/test_io/test_datasets.py`
- Modify: `back/tests/test_api/test_io/test_annotation_projects.py`
- Modify: `back/tests/test_database/test_migrations.py`
- Modify: `back/tests/test_database/test_database.py`
- Create: `back/tests/test_api/test_spectrograms.py`
- Create: `back/tests/test_api/test_recording_resolution.py`
- Create: `back/tests/test_api/test_evaluation_sets.py`
- Create: `back/tests/test_api/test_model_runs.py`

### Documentation

- Modify: `back/docs/user_guide/guides/export.md`
- Modify: `back/docs/user_guide/guides/import.md`
- Modify: `back/docs/reference/models.md`
- Modify: `back/docs/reference/schemas.md`
  Update docs after behavior is implemented.

## Task 1: Audit Current Path Usage And Freeze The Target Interfaces

**Files:**
- Modify: `docs/superpowers/specs/2026-07-08-database-recording-storage-redesign.md`
- Create: `docs/superpowers/plans/notes/2026-07-08-recording-path-audit.md`

**Interfaces:**
- Consumes: Approved spec in `docs/superpowers/specs/2026-07-08-database-recording-storage-redesign.md`
- Produces:
  - Audit note listing each current `Recording.path` and `Dataset.audio_dir` usage site
  - Frozen service interfaces:
    - `resolve_dataset_recording(recording_uuid: UUID, dataset_uuid: UUID | None = None, preferred_dataset_uuid: UUID | None = None) -> models.DatasetRecording`
    - `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`

- [ ] **Step 1: Write the audit note skeleton**

```markdown
# Recording Path Audit

## Resolution Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |

## Export/Import Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |

## Query/Filter Call Sites

| File | Function or class | Current dependency | Target dependency |
| --- | --- | --- | --- |

## Frozen Interfaces

- `resolve_dataset_recording(recording_uuid: UUID, dataset_uuid: UUID | None = None, preferred_dataset_uuid: UUID | None = None) -> models.DatasetRecording`
- `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`
```

- [ ] **Step 2: Populate the audit by searching the repo**

Run: `rg -n "recording\.path|audio_dir|to_aeof|from_aeof|compute_spectrogram|download_recording_audio" back/src/whombat back/tests`
Expected: A list of concrete call sites to copy into the audit note.

- [ ] **Step 3: Save the populated audit note**

```markdown
# Recording Path Audit

## Resolution Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/api/audio.py` | `get_recording_audio` | `audio_dir / recording.path` | `open_dataset_recording(resolve_dataset_recording(...))` |
| `back/src/whombat/api/spectrograms.py` | `compute_spectrogram` | `audio_dir` plus recording path access | `open_dataset_recording(resolve_dataset_recording(...))` |
| `back/src/whombat/api/recordings.py` | recording serialization helpers | `audio_dir / recording.path` | dataset-scoped resolver or storage-agnostic serialization |

## Export/Import Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/routes/annotation_projects.py` | download/import routes | `settings.audio_dir` and AOEF full recording payloads | recording-identity-based export with optional provenance |
| `back/src/whombat/routes/evaluation_sets.py` | download/import routes | `settings.audio_dir` and AOEF full recording payloads | recording-identity-based export with optional provenance |
| `back/src/whombat/routes/model_runs.py` | import/export helpers | `settings.audio_dir` assumptions | recording-identity-based export with optional provenance |

## Query/Filter Call Sites

| File | Function or class | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/filters/recordings.py` | recording query filters | `Recording.path` selection | storage-agnostic recording fields only |
| `back/src/whombat/filters/annotation_tasks.py` | task filters | `Recording.path` selection | dataset provenance or resolver-independent fields |

## Frozen Interfaces

- `resolve_dataset_recording(recording_uuid: UUID, dataset_uuid: UUID | None = None, preferred_dataset_uuid: UUID | None = None) -> models.DatasetRecording`
- `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`
```

- [ ] **Step 4: Re-read the spec and confirm interface coverage**

Run: `rg -n "File Resolution Model|Migration Strategy|Testing Strategy" docs/superpowers/specs/2026-07-08-database-recording-storage-redesign.md`
Expected: The frozen interfaces cover explicit dataset context, preferred provenance, deterministic fallback, and migration-safe path resolution.

- [ ] **Step 5: Commit**

```bash
git add docs/superpowers/plans/notes/2026-07-08-recording-path-audit.md docs/superpowers/specs/2026-07-08-database-recording-storage-redesign.md
git commit -m "docs: audit recording path dependencies"
```

## Task 2: Introduce Dataset Storage Model And Storage Registry Foundations

**Files:**
- Modify: `back/src/whombat/models/dataset.py`
- Modify: `back/src/whombat/models/recording.py`
- Modify: `back/src/whombat/models/__init__.py`
- Modify: `back/src/whombat/schemas/datasets.py`
- Modify: `back/src/whombat/schemas/__init__.py`
- Create: `back/src/whombat/core/storages/registry.py`
- Create: `back/src/whombat/core/storages/filesystem.py`
- Modify: `back/src/whombat/api/datasets.py`
- Modify: `back/src/whombat/api/io/aoef/datasets.py`
- Test: `back/tests/test_database/test_database.py`
- Test: `back/tests/test_api/test_recordings.py`

**Interfaces:**
- Consumes:
  - `resolve_dataset_recording(...) -> models.DatasetRecording` from Task 1
- Produces:
  - `class DatasetStorage(Base)` with fields `dataset_id: int`, `storage_type: str`, `config: dict[str, Any]`
  - `class LocalDatasetStorageConfig(BaseModel)`
  - `class LocalFilesystemStorage(DatasetStorage)` with `resolve_path(self, locator: Path) -> Path`
  - `register_dataset_storage_type(storage_type: str, config_model: type[BaseModel], storage_model: type[DatasetStorage]) -> None`
  - `create_dataset_storage(storage_type: str, config: BaseModel) -> DatasetStorage`

- [x] **Step 1: Write a failing database test for dataset storage and dataset-recording uniqueness**

```python
import pytest

from whombat import models


def test_dataset_recording_is_unique_per_dataset_and_recording(session, dataset, recording):
    session.add(models.DatasetStorage(dataset_id=dataset.id, storage_type="local", config={"base_path": str(dataset.audio_dir)}))
    session.add(models.DatasetRecording(dataset_id=dataset.id, recording_id=recording.id, path=recording.path))
    session.commit()

    session.add(models.DatasetRecording(dataset_id=dataset.id, recording_id=recording.id, path="duplicate.wav"))

    with pytest.raises(Exception):
        session.commit()
```

- [x] **Step 2: Run the database test to verify it fails**

Run: `pytest back/tests/test_database/test_database.py -k dataset_recording_is_unique_per_dataset_and_recording -v`
Expected: FAIL because `DatasetStorage` does not exist and the uniqueness constraint still includes `path`.

- [x] **Step 3: Implement the minimal model, schema, and storage registry changes**

```python
# back/src/whombat/models/dataset.py
class DatasetStorage(Base):
    __tablename__ = "dataset_storage"

    dataset_id: orm.Mapped[int] = orm.mapped_column(ForeignKey("dataset.id"), primary_key=True)
    storage_type: orm.Mapped[str] = orm.mapped_column(nullable=False, default="local")
    config: orm.Mapped[dict[str, Any]] = orm.mapped_column(JSON, default_factory=dict)

    dataset: orm.Mapped[Dataset] = orm.relationship(back_populates="storage", init=False, repr=False)


class Dataset(Base):
    storage: orm.Mapped[DatasetStorage | None] = orm.relationship(
        "DatasetStorage",
        back_populates="dataset",
        uselist=False,
        cascade="all, delete-orphan",
        init=False,
        repr=False,
    )


class DatasetRecording(Base):
    __table_args__ = (UniqueConstraint("dataset_id", "recording_id"),)
```

```python
# back/src/whombat/core/storages/filesystem.py
class LocalDatasetStorageConfig(BaseModel):
    base_path: Path


class LocalFilesystemStorage(DatasetStorage):
    def resolve_path(self, locator: Path) -> Path:
        return self.config.base_path / locator


# back/src/whombat/core/storages/registry.py
def register_dataset_storage_type(storage_type, config_model, storage_model):
    ...


def create_dataset_storage(storage_type, config):
    ...
```

- [x] **Step 4: Store validated config payloads instead of reconstructing local config ad hoc**

Notes:
- Dataset creation now accepts `storage: DatasetStorageCreate` and persists `storage.config.model_dump(...)`.
- AOEF dataset import now uses `LocalDatasetStorageConfig(...).model_dump(...)` when creating local storage rows.
- `Recording.uuid` remains aligned with the installed `soundevent` behavior, which currently defaults to `uuid4` rather than deriving UUID from hash.

- [x] **Step 5: Run the focused tests to verify they pass**

Run: `uv run python -m pytest tests/test_database/test_database.py tests/test_api/test_recordings.py -q`
Expected: PASS.

Notes deferred to later stages:
- `DatasetAPI.create()` and `DatasetAPI.from_soundevent()` now persist validated storage config and use storage objects for local filesystem listing, but recording registration still routes through transitional `RecordingAPI.create_many(..., audio_dir=...)` behavior.
- `Dataset.audio_dir` remains as transitional internal state and is not yet removed from the data model.
- Full dataset-scoped byte resolution, removal of ambient `audio_dir` threading, and removal of public/internal `Recording.path` dependency remain scheduled for later tasks.

- [x] **Step 6: Commit**

```bash
git add back/src/whombat/models/recording.py back/src/whombat/models/dataset.py back/src/whombat/models/__init__.py back/src/whombat/schemas/datasets.py back/src/whombat/schemas/__init__.py back/src/whombat/core/storages back/src/whombat/api/datasets.py back/src/whombat/api/io/aoef/datasets.py back/tests/test_api/test_recordings.py back/tests/test_database/test_database.py
git commit -m "feat: add dataset storage model"
```

## Task 3: Add Migration With Backfill And Orphan Audit Guard

**Files:**
- Create: `back/src/whombat/migrations/versions/<revision>_add_dataset_storage_and_backfill_local_configs.py`
- Modify: `back/tests/test_database/test_migrations.py`

**Interfaces:**
- Consumes:
  - `DatasetStorage`
- Produces:
  - Alembic upgrade that creates `dataset_storage`
  - Backfill that copies `dataset.audio_dir` into `dataset_storage.config` as local filesystem config
  - Audit query that detects `recording` rows without `dataset_recording`
  - Warning log and cleanup of orphan recordings during upgrade

- [x] **Step 1: Write a failing migration test for storage backfill**

```python
def test_upgrade_backfills_dataset_storage(alembic_runner, migrated_dataset_row):
    alembic_runner.migrate_up_one()

    storage_rows = alembic_runner.select_all("SELECT dataset_id, storage_type, config FROM dataset_storage")

    assert storage_rows == [
        (migrated_dataset_row.id, "local", '{"base_path": "' + str(migrated_dataset_row.audio_dir) + '"}')
    ]
```

- [x] **Step 2: Write a failing migration test for orphan recording audit**

```python
import pytest


def test_upgrade_deletes_orphan_recordings_and_logs_warning(alembic_runner, orphan_recording_row, alembic_engine, caplog):
    with caplog.at_level("WARNING"):
        alembic_runner.migrate_up_one()

    assert "Deleting orphan recording" in caplog.text
```

- [x] **Step 3: Run the migration tests to verify they fail**

Run: `pytest back/tests/test_database/test_migrations.py -k "dataset_storage or orphan_recording" -v`
Expected: FAIL because the migration does not exist.

- [ ] **Step 4: Implement the migration with safe backfills**

```python
def upgrade() -> None:
    op.create_table(
        "dataset_storage",
        sa.Column("dataset_id", sa.Integer(), sa.ForeignKey("dataset.id"), primary_key=True),
        sa.Column("storage_type", sa.String(), nullable=False, server_default="local"),
        sa.Column("config", sa.JSON(), nullable=False),
    )

    op.execute(
        """
        INSERT INTO dataset_storage (dataset_id, storage_type, config)
        SELECT id, 'local', json_object('base_path', audio_dir) FROM dataset
        """
    )

    bind = op.get_bind()
    orphan_rows = bind.execute(sa.text(
        "SELECT r.id, r.uuid, r.hash, r.path FROM recording r LEFT JOIN dataset_recording dr ON dr.recording_id = r.id WHERE dr.recording_id IS NULL"
    )).fetchall()

    if orphan_rows:
        logger.warning("Deleting %s orphan recording rows during dataset storage backfill migration.", len(orphan_rows))
        for orphan_id, orphan_uuid, orphan_hash, orphan_path in orphan_rows:
            logger.warning(
                "Deleting orphan recording during dataset storage backfill migration: id=%s uuid=%s hash=%s path=%s",
                orphan_id,
                orphan_uuid,
                orphan_hash,
                orphan_path,
            )
        bind.execute(sa.text("DELETE FROM recording WHERE id IN (SELECT r.id FROM recording AS r LEFT JOIN dataset_recording AS dr ON dr.recording_id = r.id WHERE dr.recording_id IS NULL)"))
```

- [x] **Step 5: Run the migration tests to verify they pass**

Run: `pytest back/tests/test_database/test_migrations.py -k "dataset_storage or orphan_recording" -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/migrations/versions back/tests/test_database/test_migrations.py
git commit -m "feat: backfill dataset storage migration"
```

## Task 4: Implement Deterministic Dataset Recording Resolution Service

**Files:**
- Create: `back/src/whombat/api/recording_resolution.py`
- Create: `back/tests/test_api/test_recording_resolution.py`

**Interfaces:**
- Consumes:
  - `resolve_path(self, locator: Path) -> Path` on `LocalFilesystemStorage`
- Produces:
  - `resolve_dataset_recording(recording_uuid: UUID, dataset_uuid: UUID | None = None, preferred_dataset_uuid: UUID | None = None, session: Session) -> models.DatasetRecording`
  - `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`
  - `AmbiguousDatasetRecordingError`

- [ ] **Step 1: Write a failing explicit-dataset resolution test**

```python
def test_resolve_dataset_recording_prefers_explicit_dataset(session, recording, dataset_a, dataset_b):
    resolved = resolve_dataset_recording(
        recording_uuid=recording.uuid,
        dataset_uuid=dataset_b.uuid,
        preferred_dataset_uuid=dataset_a.uuid,
        session=session,
    )

    assert resolved.dataset_id == dataset_b.id
```

- [ ] **Step 2: Write a failing fallback-resolution test**

```python
def test_resolve_dataset_recording_uses_preferred_dataset_then_deterministic_fallback(session, recording):
    resolved = resolve_dataset_recording(
        recording_uuid=recording.uuid,
        preferred_dataset_uuid=None,
        dataset_uuid=None,
        session=session,
    )

    assert resolved.recording_id == recording.id
```

- [ ] **Step 3: Write a failing ambiguity test**

```python
import pytest


def test_resolve_dataset_recording_raises_on_unbreakable_ambiguity(session, recording):
    with pytest.raises(AmbiguousDatasetRecordingError):
        resolve_dataset_recording(recording_uuid=recording.uuid, session=session)
```

- [ ] **Step 4: Run the resolution tests to verify they fail**

Run: `pytest back/tests/test_api/test_recording_resolution.py -v`
Expected: FAIL because the module and functions do not exist.

- [ ] **Step 5: Implement the resolution service**

```python
class AmbiguousDatasetRecordingError(RuntimeError):
    pass


def resolve_dataset_recording(recording_uuid, dataset_uuid=None, preferred_dataset_uuid=None, session=None):
    stmt = select(models.DatasetRecording).join(models.Recording).join(models.Dataset)
    stmt = stmt.where(models.Recording.uuid == recording_uuid)

    if dataset_uuid is not None:
        result = session.scalar(stmt.where(models.Dataset.uuid == dataset_uuid))
        if result is None:
            raise LookupError("Dataset-scoped recording binding not found")
        return result

    candidates = list(session.scalars(stmt))
    if preferred_dataset_uuid is not None:
        for candidate in candidates:
            if candidate.dataset.uuid == preferred_dataset_uuid:
                return candidate

    if len(candidates) == 1:
        return candidates[0]

    candidates = sorted(candidates, key=lambda candidate: str(candidate.dataset.uuid))
    if not candidates:
        raise LookupError("No dataset recording binding found")

    if len({candidate.dataset.uuid for candidate in candidates}) != len(candidates):
        raise AmbiguousDatasetRecordingError("Could not deterministically resolve dataset binding")

    return candidates[0]
```

```python
def open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path:
    storage = dataset_recording.dataset.storage
    if storage is None:
        raise LookupError("Dataset storage is not configured")

    parsed_config = storage.parsed_config
    storage_impl = create_dataset_storage(storage.storage_type, parsed_config)
    return storage_impl.resolve_path(dataset_recording.path)
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `pytest back/tests/test_api/test_recording_resolution.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add back/src/whombat/api/recording_resolution.py back/tests/test_api/test_recording_resolution.py
git commit -m "feat: add dataset recording resolver"
```

## Task 5: Migrate Audio And Spectrogram APIs To Dataset-Scoped Resolution

**Files:**
- Modify: `back/src/whombat/api/audio.py`
- Modify: `back/src/whombat/api/spectrograms.py`
- Modify: `back/src/whombat/routes/audio.py`
- Modify: `back/src/whombat/routes/spectrograms.py`
- Create: `back/tests/test_api/test_spectrograms.py`
- Modify: `back/tests/test_api/test_audio.py`

**Interfaces:**
- Consumes:
  - `resolve_dataset_recording(...) -> models.DatasetRecording`
  - `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`
- Produces:
  - dataset-scoped audio route `GET /datasets/{dataset_uuid}/recordings/{recording_uuid}/audio`
  - dataset-scoped spectrogram route `GET /datasets/{dataset_uuid}/recordings/{recording_uuid}/spectrogram`

- [ ] **Step 1: Write a failing audio API test for dataset-scoped routes**

```python
def test_dataset_scoped_audio_route_reads_from_dataset_binding(client, dataset, recording):
    response = client.get(f"/audio/datasets/{dataset.uuid}/recordings/{recording.uuid}/download/")

    assert response.status_code == 200
```

- [ ] **Step 2: Write a failing spectrogram API test for dataset-scoped routes**

```python
def test_dataset_scoped_spectrogram_route_reads_from_dataset_binding(client, dataset, recording):
    response = client.get(f"/spectrograms/datasets/{dataset.uuid}/recordings/{recording.uuid}/")

    assert response.status_code == 200
```

- [ ] **Step 3: Run the focused API tests to verify they fail**

Run: `pytest back/tests/test_api/test_audio.py -k dataset_scoped -v && pytest back/tests/test_api/test_spectrograms.py -k dataset_scoped -v`
Expected: FAIL with 404 or route-not-found.

- [ ] **Step 4: Implement dataset-scoped route handlers and resolver-backed API functions**

```python
# back/src/whombat/api/audio.py
def get_recording_audio(recording_uuid: UUID, dataset_uuid: UUID, session: Session, audio_dir: Path | None = None):
    dataset_recording = resolve_dataset_recording(
        recording_uuid=recording_uuid,
        dataset_uuid=dataset_uuid,
        session=session,
    )
    path = open_dataset_recording(dataset_recording)
    return audio.from_file(path=path)
```

```python
# back/src/whombat/routes/audio.py
@audio_router.get("/datasets/{dataset_uuid}/recordings/{recording_uuid}/download/")
async def download_dataset_recording_audio(dataset_uuid: UUID, recording_uuid: UUID, session: Session = Depends(...)):
    data = api.get_recording_audio(recording_uuid=recording_uuid, dataset_uuid=dataset_uuid, session=session)
    return StreamingResponse(data)
```

- [ ] **Step 5: Run the focused API tests to verify they pass**

Run: `pytest back/tests/test_api/test_audio.py -k dataset_scoped -v && pytest back/tests/test_api/test_spectrograms.py -k dataset_scoped -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/api/audio.py back/src/whombat/api/spectrograms.py back/src/whombat/routes/audio.py back/src/whombat/routes/spectrograms.py back/tests/test_api/test_audio.py back/tests/test_api/test_spectrograms.py
git commit -m "feat: use dataset-scoped audio resolution"
```

## Task 6: Add Dataset Storage To Dataset Create/Update/Scan Flows

**Files:**
- Modify: `back/src/whombat/schemas/datasets.py`
- Modify: `back/src/whombat/routes/datasets.py`
- Modify: `back/src/whombat/api/recordings.py`
- Modify: `back/tests/test_api/test_datasets.py`
- Modify: `back/tests/test_api/test_io/test_datasets.py`

**Interfaces:**
- Consumes:
  - `DatasetStorage`
- Produces:
  - dataset create/update payloads that include storage config
  - dataset scan flow that creates or reuses recordings by hash and creates unique dataset bindings

- [ ] **Step 1: Write a failing dataset create test for storage config**

```python
def test_create_dataset_persists_local_storage_config(client, tmp_path):
    response = client.post(
        "/datasets/",
        json={
            "name": "test-dataset",
            "description": "desc",
            "storage": {"storage_type": "local", "config": {"base_path": str(tmp_path)}},
        },
    )

    assert response.status_code == 201
    assert response.json()["storage"]["storage_type"] == "local"
```

- [ ] **Step 2: Write a failing dataset scan test for duplicate content inside a dataset**

```python
def test_scan_dataset_keeps_one_binding_and_logs_duplicate_content(client, dataset_with_duplicate_files, caplog):
    response = client.post(f"/datasets/{dataset_with_duplicate_files.uuid}/scan/")

    assert response.status_code == 200
    assert "duplicate" in caplog.text.lower()
```

- [ ] **Step 3: Run the focused dataset tests to verify they fail**

Run: `pytest back/tests/test_api/test_datasets.py -k "storage_config or duplicate_content" -v`
Expected: FAIL due to schema mismatch and missing duplicate handling.

- [ ] **Step 4: Implement the minimal schema and route changes**

```python
class DatasetStorageCreate(BaseModel):
    storage_type: Literal["local"]


class LocalDatasetStorageConfigCreate(BaseModel):
    base_path: DirectoryPath


class DatasetCreate(BaseModel):
    name: str
    description: str | None = None
    storage: DatasetStorageCreate
```

```python
def scan_dataset(dataset: models.Dataset, session: Session):
    storage = create_dataset_storage(
        dataset.storage.storage_type,
        dataset.storage.parsed_config,
    )
    seen_hashes: set[str] = set()
    for path in get_audio_files_in_folder(storage.config.base_path):
        info = get_file_info(storage.resolve_path(path))
        if info.hash in seen_hashes:
            logger.warning("Duplicate audio content in dataset %s: %s", dataset.uuid, path)
            continue
        seen_hashes.add(info.hash)
        ...
```

- [ ] **Step 5: Run the focused dataset tests to verify they pass**

Run: `pytest back/tests/test_api/test_datasets.py -k "storage_config or duplicate_content" -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/schemas/datasets.py back/src/whombat/routes/datasets.py back/src/whombat/api/recordings.py back/tests/test_api/test_datasets.py back/tests/test_api/test_io/test_datasets.py
git commit -m "feat: add dataset storage to dataset flows"
```

## Task 7: Add Advisory Provenance To Workflow Membership Records

**Files:**
- Modify: `back/src/whombat/models/annotation_task.py`
- Modify: `back/src/whombat/models/evaluation_set.py`
- Modify: `back/src/whombat/models/model_run.py`
- Modify: `back/src/whombat/schemas/annotation_tasks.py`
- Modify: `back/src/whombat/schemas/evaluation_sets.py`
- Modify: `back/src/whombat/schemas/model_runs.py`
- Create: `back/src/whombat/migrations/versions/<revision>_add_optional_dataset_provenance_to_workflow_membership.py`
- Modify: `back/tests/test_database/test_database.py`

**Interfaces:**
- Consumes:
  - `DatasetRecording`
- Produces:
  - optional `preferred_dataset_id: int | None` or equivalent provenance reference on workflow membership records

- [ ] **Step 1: Write a failing model test for optional provenance on annotation tasks**

```python
def test_annotation_task_can_store_preferred_dataset(session, annotation_task, dataset):
    annotation_task.preferred_dataset_id = dataset.id
    session.commit()

    assert annotation_task.preferred_dataset_id == dataset.id
```

- [ ] **Step 2: Write a failing model test for evaluation-set membership provenance**

```python
def test_evaluation_set_annotation_can_store_preferred_dataset(session, evaluation_set_annotation, dataset):
    evaluation_set_annotation.preferred_dataset_id = dataset.id
    session.commit()

    assert evaluation_set_annotation.preferred_dataset_id == dataset.id
```

- [ ] **Step 3: Run the focused model tests to verify they fail**

Run: `pytest back/tests/test_database/test_database.py -k "preferred_dataset" -v`
Expected: FAIL because the columns do not exist.

- [ ] **Step 4: Implement the minimal provenance fields and migration**

```python
class AnnotationTask(Base):
    preferred_dataset_id: orm.Mapped[int | None] = orm.mapped_column(ForeignKey("dataset.id"), default=None)
```

```python
class EvaluationSetAnnotation(Base):
    preferred_dataset_id: orm.Mapped[int | None] = orm.mapped_column(ForeignKey("dataset.id"), default=None)
```

- [ ] **Step 5: Run the focused model tests to verify they pass**

Run: `pytest back/tests/test_database/test_database.py -k "preferred_dataset" -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/models/annotation_task.py back/src/whombat/models/evaluation_set.py back/src/whombat/models/model_run.py back/src/whombat/schemas/annotation_tasks.py back/src/whombat/schemas/evaluation_sets.py back/src/whombat/schemas/model_runs.py back/src/whombat/migrations/versions back/tests/test_database/test_database.py
git commit -m "feat: add advisory dataset provenance"
```

## Task 8: Update Workflow Resolution To Use Explicit Dataset, Provenance, Then Fallback

**Files:**
- Modify: `back/src/whombat/api/clips.py`
- Modify: `back/src/whombat/api/clip_annotations.py`
- Modify: `back/src/whombat/api/sound_event_annotations.py`
- Modify: `back/src/whombat/api/evaluation_sets.py`
- Modify: `back/src/whombat/api/model_runs.py`
- Modify: `back/tests/test_api/test_annotation_projects.py`
- Create: `back/tests/test_api/test_evaluation_sets.py`
- Create: `back/tests/test_api/test_model_runs.py`

**Interfaces:**
- Consumes:
  - `resolve_dataset_recording(...) -> models.DatasetRecording`
  - optional `preferred_dataset_id` on workflow membership
- Produces:
  - workflow views that can resolve bytes through explicit dataset, stored provenance, or deterministic fallback

- [ ] **Step 1: Write a failing annotation workflow test for provenance-based resolution**

```python
def test_annotation_project_audio_resolution_uses_preferred_dataset(client, annotation_task, dataset):
    response = client.get(f"/annotation-projects/{annotation_task.annotation_project.uuid}/tasks/{annotation_task.uuid}/audio/")

    assert response.status_code == 200
```

- [ ] **Step 2: Write a failing evaluation-set workflow test for fallback resolution**

```python
def test_evaluation_set_audio_resolution_falls_back_to_available_dataset(client, evaluation_set):
    response = client.get(f"/evaluation-sets/{evaluation_set.uuid}/clips/")

    assert response.status_code == 200
```

- [ ] **Step 3: Run the focused workflow tests to verify they fail**

Run: `pytest back/tests/test_api/test_annotation_projects.py -k preferred_dataset -v && pytest back/tests/test_api/test_evaluation_sets.py -k falls_back -v`
Expected: FAIL because workflow resolution does not use provenance or fallback.

- [ ] **Step 4: Implement minimal workflow resolver integration**

```python
dataset_recording = resolve_dataset_recording(
    recording_uuid=clip.recording.uuid,
    dataset_uuid=explicit_dataset_uuid,
    preferred_dataset_uuid=(preferred_dataset.uuid if preferred_dataset else None),
    session=session,
)
```

- [ ] **Step 5: Run the focused workflow tests to verify they pass**

Run: `pytest back/tests/test_api/test_annotation_projects.py -k preferred_dataset -v && pytest back/tests/test_api/test_evaluation_sets.py -k falls_back -v && pytest back/tests/test_api/test_model_runs.py -k falls_back -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/api/clips.py back/src/whombat/api/clip_annotations.py back/src/whombat/api/sound_event_annotations.py back/src/whombat/api/evaluation_sets.py back/src/whombat/api/model_runs.py back/tests/test_api/test_annotation_projects.py back/tests/test_api/test_evaluation_sets.py back/tests/test_api/test_model_runs.py
git commit -m "feat: resolve workflow audio through dataset bindings"
```

## Task 9: Make Non-Dataset Exports Lean And Recording-Identity-Based

**Files:**
- Modify: `back/src/whombat/api/annotation_projects.py`
- Modify: `back/src/whombat/api/evaluation_sets.py`
- Modify: `back/src/whombat/api/model_runs.py`
- Modify: `back/src/whombat/routes/annotation_projects.py`
- Modify: `back/src/whombat/routes/evaluation_sets.py`
- Modify: `back/src/whombat/routes/model_runs.py`
- Modify: `back/tests/test_api/test_io/test_annotation_projects.py`
- Modify: `back/tests/test_api/test_io/test_datasets.py`

**Interfaces:**
- Consumes:
  - recording UUID identity
  - workflow provenance fields from Task 7
- Produces:
  - lean annotation/evaluation/model-run exports that reference recordings by identity
  - imports that do not fabricate dataset provenance

- [ ] **Step 1: Write a failing export test for lean annotation project payloads**

```python
def test_annotation_project_export_omits_recording_path_payload(client, annotation_project):
    response = client.get(f"/annotation-projects/{annotation_project.uuid}/detail/download/")
    payload = response.json()

    recording = payload["data"]["recordings"][0]
    assert "path" not in recording
```

- [ ] **Step 2: Write a failing import test for identity-only annotation project imports**

```python
def test_annotation_project_import_succeeds_with_identity_only_recordings(client, annotation_project_payload):
    response = client.post("/annotation-projects/import/", files={"file": annotation_project_payload})

    assert response.status_code == 201
```

- [ ] **Step 3: Run the focused IO tests to verify they fail**

Run: `pytest back/tests/test_api/test_io/test_annotation_projects.py -k "identity_only or omits_recording_path" -v`
Expected: FAIL because the export still embeds full recording payloads.

- [ ] **Step 4: Implement the minimal export/import reshaping**

```python
def serialize_recording_reference(recording: schemas.Recording) -> dict[str, str]:
    return {
        "uuid": str(recording.uuid),
        "hash": recording.hash,
    }
```

```python
def resolve_import_recording(ref: dict[str, str], session: Session) -> models.Recording:
    recording = session.scalar(select(models.Recording).where(models.Recording.uuid == UUID(ref["uuid"])))
    if recording is None:
        raise DataFormatError("Referenced recording is not available locally")
    return recording
```

- [ ] **Step 5: Run the focused IO tests to verify they pass**

Run: `pytest back/tests/test_api/test_io/test_annotation_projects.py -k "identity_only or omits_recording_path" -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/api/annotation_projects.py back/src/whombat/api/evaluation_sets.py back/src/whombat/api/model_runs.py back/src/whombat/routes/annotation_projects.py back/src/whombat/routes/evaluation_sets.py back/src/whombat/routes/model_runs.py back/tests/test_api/test_io/test_annotation_projects.py back/tests/test_api/test_io/test_datasets.py
git commit -m "feat: make workflow exports recording-identity based"
```

## Task 10: Remove Public Recording Path Exposure And Finalize Query Updates

**Files:**
- Modify: `back/src/whombat/schemas/recordings.py`
- Modify: `back/src/whombat/filters/recordings.py`
- Modify: `back/src/whombat/filters/clips.py`
- Modify: `back/src/whombat/filters/annotation_tasks.py`
- Modify: `back/src/whombat/filters/tags.py`
- Modify: `back/src/whombat/filters/notes.py`
- Modify: `back/src/whombat/filters/recording_notes.py`
- Modify: `back/src/whombat/filters/recording_tags.py`
- Modify: `back/tests/test_filters/test_recording_filters.py`
- Modify: `back/tests/test_api/test_recordings.py`

**Interfaces:**
- Consumes:
  - storage-agnostic `Recording` schema
- Produces:
  - no user-facing `Recording.path` field
  - filters and queries that no longer depend on `Recording.path`

- [ ] **Step 1: Write a failing schema test that path is not exposed on recordings**

```python
def test_recording_schema_does_not_expose_path(client, recording):
    response = client.get(f"/recordings/{recording.uuid}/")

    assert response.status_code == 200
    assert "path" not in response.json()
```

- [ ] **Step 2: Write a failing filter test that recordings can still be filtered without path selection**

```python
def test_recording_filter_returns_results_without_selecting_path(session, recording):
    results = RecordingFilter(uuid=recording.uuid).filter(select(models.Recording), session).all()

    assert results
```

- [ ] **Step 3: Run the focused tests to verify they fail**

Run: `pytest back/tests/test_api/test_recordings.py -k does_not_expose_path -v && pytest back/tests/test_filters/test_recording_filters.py -k without_selecting_path -v`
Expected: FAIL because the schema and queries still expose path.

- [ ] **Step 4: Implement the minimal schema and filter cleanup**

```python
class Recording(BaseSchema):
    uuid: UUID
    hash: str
    duration: float
    channels: int
    samplerate: int
```

```python
fields = [
    models.Recording.uuid,
    models.Recording.hash,
    models.Recording.duration,
    models.Recording.channels,
    models.Recording.samplerate,
]
```

- [ ] **Step 5: Run the focused tests to verify they pass**

Run: `pytest back/tests/test_api/test_recordings.py -k does_not_expose_path -v && pytest back/tests/test_filters/test_recording_filters.py -k without_selecting_path -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add back/src/whombat/schemas/recordings.py back/src/whombat/filters/recordings.py back/src/whombat/filters/clips.py back/src/whombat/filters/annotation_tasks.py back/src/whombat/filters/tags.py back/src/whombat/filters/notes.py back/src/whombat/filters/recording_notes.py back/src/whombat/filters/recording_tags.py back/tests/test_filters/test_recording_filters.py back/tests/test_api/test_recordings.py
git commit -m "refactor: remove recording path from public queries"
```

## Task 11: Drop `Recording.path` After End-To-End Verification

**Files:**
- Create: `back/src/whombat/migrations/versions/<revision>_drop_recording_path_after_resolution_migration.py`
- Modify: `back/src/whombat/models/recording.py`
- Modify: `back/tests/test_database/test_migrations.py`
- Modify: `back/tests/test_database/test_database.py`

**Interfaces:**
- Consumes:
  - successful task coverage through Task 10
- Produces:
  - final schema removal of `recording.path`

- [ ] **Step 1: Write a failing migration test that `recording.path` is dropped only after backfill**

```python
def test_final_migration_drops_recording_path_column(alembic_runner):
    alembic_runner.migrate_up_to("drop_recording_path_after_resolution_migration")

    columns = alembic_runner.get_columns("recording")
    assert "path" not in columns
```

- [ ] **Step 2: Run the migration test to verify it fails**

Run: `pytest back/tests/test_database/test_migrations.py -k drops_recording_path_column -v`
Expected: FAIL because the final migration does not exist.

- [ ] **Step 3: Implement the final cleanup migration and model removal**

```python
def upgrade() -> None:
    op.drop_index(op.f("ix_recording_path"), table_name="recording")
    op.drop_column("recording", "path")
```

- [ ] **Step 4: Run the migration test to verify it passes**

Run: `pytest back/tests/test_database/test_migrations.py -k drops_recording_path_column -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add back/src/whombat/migrations/versions back/src/whombat/models/recording.py back/tests/test_database/test_migrations.py back/tests/test_database/test_database.py
git commit -m "refactor: drop recording path column"
```

## Task 12: Update Documentation And Run Full Regression Suite

**Files:**
- Modify: `back/docs/user_guide/guides/export.md`
- Modify: `back/docs/user_guide/guides/import.md`
- Modify: `back/docs/reference/models.md`
- Modify: `back/docs/reference/schemas.md`

**Interfaces:**
- Consumes:
  - implemented behavior from Tasks 2 through 11
- Produces:
  - updated docs that match the new dataset storage and export model

- [ ] **Step 1: Update export guide examples to describe lean workflow exports**

```markdown
Annotation project, evaluation set, and model run exports now use recording identity references by default.
To re-open them with audio access, the referenced recordings must be available locally through at least one imported dataset.
```

- [ ] **Step 2: Update import guide examples to describe dataset storage config**

```markdown
Datasets now carry a storage configuration.
In this release, the supported storage type is `local`, which points to the base folder used to resolve dataset recording locators.
```

- [ ] **Step 3: Run the targeted docs and regression suites**

Run: `pytest back/tests/test_api back/tests/test_database back/tests/test_filters -v`
Expected: PASS.

- [ ] **Step 4: Run the backend test suite once more from the backend directory**

Run: `pytest tests -v`
Expected: PASS from `back/`.

- [ ] **Step 5: Commit**

```bash
git add back/docs/user_guide/guides/export.md back/docs/user_guide/guides/import.md back/docs/reference/models.md back/docs/reference/schemas.md
git commit -m "docs: describe dataset storage redesign"
```

## Self-Review

### Spec coverage

- Recording identity and UUID behavior alignment: covered by Tasks 2 and 3.
- Dataset storage abstraction with one storage config per dataset: covered by Tasks 2, 3, and 6.
- `DatasetRecording` as authoritative binding with uniqueness on `(dataset_id, recording_id)`: covered by Tasks 2, 3, and 6.
- Dataset-scoped explicit byte resolution: covered by Tasks 4 and 5.
- Provenance-preferred, deterministic fallback workflow resolution: covered by Tasks 7 and 8.
- Lean annotation/evaluation/model-run export/import model: covered by Task 9.
- Removal of public and internal `Recording.path` dependency: covered by Tasks 10 and 11.
- Migration safety and orphan audit: covered by Task 3 and Task 11.
- Test coverage for duplicate content, portability, and migration integrity: covered by Tasks 3 through 12.

### Placeholder scan

- Revision filenames in Alembic remain intentionally symbolic in this plan because Alembic revision IDs are generated at implementation time, but the purpose of each file is explicit.
- All code-changing steps include concrete code snippets.
- All test steps include concrete commands and expected outcomes.

### Type consistency

- Resolver interface is consistent across tasks: `resolve_dataset_recording(recording_uuid, dataset_uuid=None, preferred_dataset_uuid=None, session=None) -> models.DatasetRecording`.
- Storage open interface is consistent across tasks: `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`.
- Provenance field naming is consistent as `preferred_dataset_id` at the DB level and `preferred_dataset_uuid` when passed into resolution logic.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-08-recording-storage-redesign.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
