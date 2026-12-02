# Dataset Storages

The recording is the main input to audio analysis and annotation. Whombat needs to find each audio file to read its metadata, draw spectrograms, and calculate acoustic measurements. Because recordings can live in different places, Whombat separates information about a recording from the location of each stored copy.

## Storage and datasets

A storage describes how Whombat reaches audio files. Each storage has a type that determines how files are located and opened. The local filesystem type reads from a folder on the computer running Whombat. Other storage types can connect to cloud services or data platforms.

A [`Dataset`][whombat.models.Dataset] groups recordings that belong together, such as recordings from one deployment or survey. Each dataset has its own storage settings, so different datasets can use different storage types or locations.

## Recordings and locations

A [`Recording`][whombat.models.Recording] stores facts about the audio, such as its content hash, duration, and sample rate. It identifies the audio itself, not a particular file path. If the same audio is copied into several datasets, those copies share one `Recording` record.

A [`DatasetRecording`][whombat.models.DatasetRecording] connects a recording to a dataset and stores the locator for that copy. A locator is a string such as `deployment/audio/recording.wav`; the storage type interprets it within that dataset. The dataset's [`DatasetStorage`][whombat.models.DatasetStorage] settings tell Whombat how to reach the file identified by the locator.

## How Whombat reads audio

When Whombat reads a recording for a particular dataset, it uses that dataset's storage settings and the locator in its `DatasetRecording` binding. Whombat calls the backend's [`open_recording`][whombat.core.storages.types.DatasetStorage.open_recording] method to read the file, then decodes the audio into samples for analysis or playback.

Sometimes a workflow has a `Recording` but no specific dataset to use. In that case, Whombat looks for a dataset binding whose storage can access the file and reads from that storage. Passing a dataset to the audio API selects that dataset's copy explicitly.

Here is an example using the Python API. Open a database session with [`api.create_session`][whombat.api.create_session], then use [`api.datasets.get`][whombat.api.datasets.DatasetAPI.get] to find the dataset and [`api.datasets.get_recording`][whombat.api.datasets.DatasetAPI.get_recording] to find the recording by its locator. Replace the example UUID and locator with values from your dataset:

```python
from uuid import UUID

from whombat import api


async def read_recording():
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

[`api.audio.load_recording`][whombat.api.audio.load_recording] returns the decoded samples and their sample rate. [`api.audio.load_dataset_recording`][whombat.api.audio.load_dataset_recording] reads a locator directly, which is useful when audio is being inspected before it has a `Recording` record.

For details on adding a storage type, see [Implementing a Storage Type](../guides/storage-type.md).
