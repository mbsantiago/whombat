# Whombat Python API

The Python API is the supported way for Python programs to read and update Whombat data. It lets you work with datasets, recordings, and annotations while Whombat handles the database operations. This page lists the API objects and links to the methods for each kind of data.

The API groups methods by subject: [`api.datasets`][whombat.api.datasets.DatasetAPI] works with datasets, and [`api.recordings`][whombat.api.recordings.RecordingAPI] works with recording metadata. The loaders in [`api.audio`][whombat.api.audio] read files through the storage configured for a dataset.

## Reading Audio from a Dataset

When a workflow should use a particular dataset's copy of a recording, look up the dataset, find the recording by its locator, and pass the dataset to the audio loader. The example uses Whombat's configured database, and the UUID and locator must identify records that already exist there.

```python
from uuid import UUID

from whombat import api


async def main():
    async with api.create_session() as session:
        dataset = await api.datasets.get(
            session,
            UUID("01234567-89ab-cdef-0123-456789abcdef"),
        )
        recording = await api.datasets.get_recording(
            session,
            dataset,
            "deployment/audio/recording.wav",
        )
        samples, samplerate = await api.audio.load_recording(
            session,
            recording,
            dataset=dataset,
        )
        return samples, samplerate
```

!!! info "Async functions"

    Many Whombat API calls are asynchronous. You call them with `await` from inside an `async def` function, as in the example above. While an awaited call is waiting for a result, such as a database query, Python can run other tasks. To run `main()` from a standalone script, use `asyncio.run(main())`. In a notebook that supports top-level `await`, use `await main()`.

The API objects group common operations for each kind of data. For example, [`SoundEventAPI`][whombat.api.sound_events.SoundEventAPI] documents the methods available through `api.sound_events`.

::: whombat.api

::: whombat.api.audio

::: whombat.api.users.UserAPI
    options:
        inherited_members: true

::: whombat.api.tags.TagAPI
    options:
        inherited_members: true

::: whombat.api.features.FeatureNameAPI
    options:
        inherited_members: true

::: whombat.api.notes.NoteAPI
    options:
        inherited_members: true

::: whombat.api.recordings.RecordingAPI
    options:
        inherited_members: true

::: whombat.api.datasets.DatasetAPI
    options:
        inherited_members: true

::: whombat.api.sound_events.SoundEventAPI
    options:
        inherited_members: true

::: whombat.api.clips.ClipAPI
    options:
        inherited_members: true

::: whombat.api.sound_event_annotations.SoundEventAnnotationAPI
    options:
        inherited_members: true

::: whombat.api.clip_annotations.ClipAnnotationAPI
    options:
        inherited_members: true

::: whombat.api.annotation_tasks.AnnotationTaskAPI
    options:
        inherited_members: true

::: whombat.api.annotation_projects.AnnotationProjectAPI
    options:
        inherited_members: true

::: whombat.api.sound_event_predictions.SoundEventPredictionAPI
    options:
        inherited_members: true

::: whombat.api.clip_predictions.ClipPredictionAPI
    options:
        inherited_members: true

::: whombat.api.model_runs.ModelRunAPI
    options:
        inherited_members: true

::: whombat.api.user_runs.UserRunAPI
    options:
        inherited_members: true

::: whombat.api.sound_event_evaluations.SoundEventEvaluationAPI
    options:
        inherited_members: true

::: whombat.api.clip_evaluations.ClipEvaluationAPI
    options:
        inherited_members: true

::: whombat.api.evaluations.EvaluationAPI
    options:
        inherited_members: true

::: whombat.api.evaluation_sets.EvaluationSetAPI
    options:
        inherited_members: true
