# Recording Path Audit

## Resolution Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/api/audio.py` | `get_recording_audio` | `audio_dir / recording.path` | `open_dataset_recording(resolve_dataset_recording(...))` |
| `back/src/whombat/routes/audio.py` | `download_recording_audio` | `settings.audio_dir` plus `recording.path` | dataset-scoped route plus resolver-backed API call |
| `back/src/whombat/api/spectrograms.py` | `compute_spectrogram` | `audio_dir` plus recording path access through audio helpers | `open_dataset_recording(resolve_dataset_recording(...))` |
| `back/src/whombat/routes/spectrograms.py` | route handler | `settings.audio_dir` passed into spectrogram compute | dataset-scoped route plus resolver-backed API call |
| `back/src/whombat/api/recordings.py` | `_assemble_recording_data` and related helpers | `audio_dir / recording.path` for metadata loading and serialization | storage-agnostic recording serialization or resolver-backed path access |

## Dataset Import And Registration Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/api/datasets.py` | dataset import/register helpers around lines 270, 279, 312, 324 | `recording.path.is_relative_to(obj.audio_dir)` and `recording.path.relative_to(obj.audio_dir)` | dataset storage base path plus unique `DatasetRecording` locator |
| `back/src/whombat/routes/datasets.py` | dataset routes around lines 83, 157, 198-208 | `dataset.audio_dir`, request `audio_dir`, and `settings.audio_dir` | first-class dataset storage config and dataset storage base path |

## Export And Import Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/api/io/aoef/recordings.py` | recording AOEF conversion around lines 390 and 427 | `recording.path` | recording identity fields plus optional dataset locator only in dataset export context |
| `back/src/whombat/api/io/aoef/datasets.py` | dataset AOEF conversion around line 85 | `normalize_path(recording.path, dataset_dir)` | normalize dataset-recording locator relative to dataset storage base path |
| `back/src/whombat/routes/annotation_projects.py` | export/import routes around lines 184, 199, 202, 227-228 | `settings.audio_dir`, `base_dir`, full AOEF payload assumptions | recording-identity-based workflow export and resolver-aware import |
| `back/src/whombat/routes/evaluation_sets.py` | export/import routes around lines 260, 291-292 | `settings.audio_dir`, full AOEF payload assumptions | recording-identity-based workflow export and resolver-aware import |
| `back/src/whombat/routes/model_runs.py` | import/export routes around lines 111, 144-145 | `settings.audio_dir`, `base_audio_dir` | recording-identity-based workflow export and resolver-aware import |
| `back/src/whombat/api/datasets.py` | dataset AOEF export around line 767 | `to_aeof(soundevent_dataset, audio_dir=dataset_audio_dir)` | dataset export that uses dataset storage base path and dataset-recording locators |
| `back/src/whombat/api/evaluations.py` | evaluation export around line 327 | AOEF conversion with ambient recording assumptions | recording-identity-based export or explicit resolver-backed dataset context |

## Soundevent Conversion Call Sites

| File | Function | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/api/annotation_projects.py` | soundevent conversion helpers around lines 316, 355, 365 | `audio_dir` threaded through recording and clip conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/annotation_tasks.py` | task conversion around lines 317, 335 | `audio_dir` passed to `clips.to_soundevent` | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/clips.py` | `to_soundevent` around lines 380, 398 | `audio_dir` passed into recording conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/clip_annotations.py` | conversion around lines 390, 409 | `audio_dir` threaded into soundevent conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/clip_predictions.py` | conversion around lines 197, 222 | `audio_dir` threaded into soundevent conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/evaluation_sets.py` | conversion around lines 364, 379 | `audio_dir` threaded into clip annotation conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/evaluations.py` | conversion around lines 279, 299, 310, 331-332 | `audio_dir` and `base_audio_dir` | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/model_runs.py` | conversion around lines 174, 194 | `audio_dir` threaded into prediction conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/sound_events.py` | conversion around lines 431, 451 | `audio_dir` passed to `recordings.to_soundevent` | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/sound_event_annotations.py` | conversion around lines 337, 363 | `audio_dir` threaded into soundevent conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/sound_event_predictions.py` | conversion around lines 226, 244 | `audio_dir` threaded into soundevent conversion | explicit dataset context or provenance-aware resolver input |
| `back/src/whombat/api/user_runs.py` | conversion around lines 131, 143 | `audio_dir` threaded into prediction conversion | explicit dataset context or provenance-aware resolver input |

## Query And Filter Call Sites

| File | Function or class | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/filters/annotation_tasks.py` | query fields around line 251 | `Recording.path` selection | storage-agnostic recording fields plus optional provenance fields |
| `back/src/whombat/filters/recordings.py` | recording filter select fields around line 58 | `Recording.path` selection | storage-agnostic recording fields only |

## Settings And Schema Call Sites

| File | Function or class | Current dependency | Target dependency |
| --- | --- | --- | --- |
| `back/src/whombat/schemas/datasets.py` | dataset create/update/output schemas | `audio_dir` as dataset storage definition | explicit dataset storage object |
| `back/src/whombat/schemas/recordings.py` | recording output and update schemas | public `path` field and path updates | storage-agnostic recording schema |
| `back/src/whombat/system/settings.py` | `audio_dir` application setting | global default filesystem root | transitional default only, no longer the authoritative recording locator |

## Frozen Interfaces

- `resolve_dataset_recording(recording_uuid: UUID, dataset_uuid: UUID | None = None, preferred_dataset_uuid: UUID | None = None, session: Session | None = None) -> models.DatasetRecording`
- `open_dataset_recording(dataset_recording: models.DatasetRecording) -> Path`

## Notes

- The highest-risk direct path dependencies are in `api/audio.py`, `routes/audio.py`, `api/spectrograms.py`, and `api/recordings.py` because they are byte-producing or metadata-producing paths that currently reconstruct filesystem paths directly from `Recording.path`.
- The broadest migration surface is the soundevent conversion layer because many export and workflow APIs currently thread `audio_dir` through several conversion helpers.
- Dataset import and export code must be updated before `Recording.path` can be removed, because it currently computes dataset-relative paths from the recording path instead of treating `DatasetRecording` as authoritative.
