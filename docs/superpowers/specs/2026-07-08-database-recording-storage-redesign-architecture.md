# Database Recording And Storage Redesign: Architecture And Python API

> Companion to [Database Recording And Storage Redesign](2026-07-08-database-recording-storage-redesign.md).
> This document is for specifying implementation architecture and the Python API shape.

## Purpose

This document is to help guide the refactor and creation of code for adopting the Storage concept in whombat.
It gives some more detail oriented rules and guides on how to actually implement it.
Pseudo code provided should be taken as a guide or ideal to fulfill, although it is not set in stone.
If during implementation more simple solutions are identified or friction is generated due to the spec, please reconvene with the dev team to resolve the issues.

## Architecture

### Components and responsibilities

The key new concept introduced in this feature is the Storage component.
Its main responsibility is to resolve information about locations of recording (which could be file paths, URLs, S3 identifiers, etc) to the files and file contents.
It abstracts the device that stores the actual file and thus helps support different storage mechanisms.
It holds information about which recordings are stored within, and help resolve the path to it.

## Requirements

- All code should be well typed and pass the type checker.
  Use type generics where appropriate.

## API

All core storage definitions should live in the `whombat.core.storages` module.
Submodules are to be used to separate responsibilities and keep module size relatively small (but don't split modules artificially).

### Storage Types

As mentioned in the other spec, storages can have different types to support different storage solutions.
However a single interface should be adhered to, which should be a Protocol (duck typing, not ABC inheritance).
Storage type should live in `whombat.core.storages.types` module.

Storages configurations, including for example the root directory of a folder in the local filesystem storage, are all bundled into a pydantic BaseModel for easier validation.
Possible storage configurations should have an explicit schema using pydantic models.
Ideally the configuration should be flat to avoid complex serialisation etc, but fields should be clear and if groups are needed prefixes should be used, but in rare cases lists/objects can be used as values for config if well justified.
Storage type and config should be stored in the database.

All configs should have at least two fields: 1.
schema_version, 2.
storage_type: str.
The storage type can be used as a descriminator field in storage factories or elsewhere.
All other configs are storage specific.

Storage types are to be registered in a registry.
The registry is to be used to retrieve all information about storages, i.e. which ones exist, what is the config schema of each.
Storage instantiation should be clearly defined via a clear contract using the info that the registry holds.
This means that adding and using a new storage type will not (and should not) require modifying any existing code.
This also allows in the future to create plugins that implement new storage types.
Storage registry and factory should live in `whombat.core.storages.registry`.

### Storage Core API

To build a storage

```python
# Import location
from whombat.core import build_storage

# Have a storage factory
storage = build_storage(storage_type, config)
```

Once a storage is instantiated.

```python
# Get some notion of state. For example for local storages it may check if the local folder is available (could have been moved/renamed or maybe it was an external drive and it's not mounted)
status = storage.check_status()

# boolean flags to check if it's all ok
status.is_healthy
status.is_error

# Optional error type with clear message
status.error
```

In order to manage the config we have a getter and setter, which should be validated wrt to the config schema.
Ideally configs should be flat just to make it easy.

```python
storage.config.get("<field>")

storage.config.set("<field>", value)

storage.config.dump()
```

Storages should also be able to list all recordings that it currently stores.
Items within a storage are identified by a "locator" string (need to think about the name of this concept.
It is similar to URI but it is not an URI because it is relative to the storage, not universal).
What that string is and how they are formatted can be different depending on the storage type.

```python
# location list should be a list of locator strings.
location_list = storage.list_recordings()
```

Sometimes it is helpful to identify if a single recording is within the storage

```python
storage.has_recording(locator_string)  # return a boolean
```

and the most important bit is being able to load the recordings.
Loading recordings should be providing an object that can be read as a normal file (or often can be a normal file).
Ideally the object can be passed into the `audio` functions (now currently in the `whombat.api.audio` module) to read either the whole file, the recording metadata or chunks of the audio as needed.
Whenever possible the storage should avoid loading the full recording into memory and support on demand loading.

```python
# Can get the full recording. The return type should be a BytesIO object that can be read by soundfile.
recording_file = storage.get_recording(locator_string)

# the recording file should follow the bytesio interface so that soundfile can easily read from it
# ideally without needing to load the full file
from soundfile import sf

full_wav_array = sf.read(recording_file)
chunk = sf.read(recording_file, start=15000, end=18000)
info = sf.info(recording_file)
```

Ideally this should work even with remote files stored in S3 buckets or as URLs hosted in remote servers.

It should be possible to add/upload a new recording into the storage.
For example in the local filesystem storage it could be just saving the content to the provided path, but in S3 storage it would mean uploading etc.

```python
# blob could be a BytesIO etc.
status = await storage.add_recording(blob, locator)
```

It is important to return information about the added file, including whether it was succesfully added or not and other verification relevant info.

### Dataset/Storage API

Storages are low-level components and do not need a direct python module in the `whombat.api` module.
Instead, the main way it can appear is via using new methods of the `whombat.api.datasets` module.
When a user creates a new dataset, they should provide the storage config

```python
dataset = await api.dataset.create(
    session, name="dataset name", storage=storage_config, description="lorem ipsum"
)
```

After creation the storage object itself can be retrieved

```python
# Get the storage object
storage = await api.dataset.get_storage(db, dataset)
```

Dataset storages cannot be modified after creation, but storage configuration can be changed if needed.
Storage info are stored in the database in a one-to-one relation as specified by the other spec document.
Whenever a dataset is deleted the corresponding storage info should also be deleted.

### Dataset Recording API

Once the storage and dataset is created, the recordings it contains should not be automatically added to the dataset.
Instead the user must specify what recordings to add manually.

```python
# One by one. Recording object should be returned, not dataset recording
recording = await api.dataset.add_recording(session, dataset, locator)

# In batch. List of recording objects
recordings = await api.dataset.add_recordings(session, dataset, locator_list)
```

It should be also possible to remove recordings in a similar fashion

```python
# one by one
await api.dataset.remove_recording(session, dataset, locator)

# in batch
await api.dataset.remove_recordings(session, dataset, locator_list)
```

Right now there is a distinction between adding a file and adding a recording because before you could first create a pure recording (which had path) but it no longer makes sense.
So we should only keep the `add_recording{s}` methods.

However it would be good if directly using the dataset API the user could `upload` a recording.

```python
await api.dataset.upload_recording(session, dataset, blob, locator=None)
```

Where the user may choose a locator string, or one is computed automatically (ideally from the hash of the recording).
Maybe `upload` recording is not the right name, and we should use `add` instead of `upload` and `register` instead of `add`.
`register` may be more appropriate because it somehow reflects the fact that the file is already there (in the storage).

### Recording API

Now, loading the actual file feels more intuitive if it's a Recording thing.
Something like

```python
# Recordings can be retrieved by database id
recording = await api.recordings.get(recording_id)

# or by hash
recording = await api.recordings.get_by_hash(recording_hash)

# but not by path/locator as path is not universally defined, nor locator is garanteed to be unique.
# however it should be possible to search by locator
recordings = await api.recordings.find(filters=LocatorFilter(eq="my-location"))
```

Now the creation of recordings should be quite simple, as it no longer has any path info and thus cannot read any info from the file, it should basically just be registering the recording metadata.
Any metadata reading from the file only happens in the dataset.add_recording from locator, as there it will load the needed media info from the file in the storage and then register the recording automatically.
Most often the user and web app will create recordings through a dataset and a locator, or by uploading a recording to a dataset.
But in some cases you may want to create a recording with just it's metadata, without having any dataset recording associated to it (such as when importing dataset\annotation project metadata, although this is of little use without access to the underlying file).

### Resolver API

Because a single recording may belong to multiple datasets, whenever the actual file underlying a recording is needed,
and the context does not clarify it (i.e. there is no explicit dataset under which the operations are happening), there
needs to be a way to select a single source for the recording file. This is the storage resolver.

This should be a function that takes in a set of storages and returns a single one.
This should live in `whombat.core.storages.resolver`.

```python
selected = resolve_recording_storage(recording, storage_list, config=None)
```

For now the config can be empty. Ideally we should prioritise local filesytem storage first whenever available to any other solution (especially if they are remote storages or wherever accessing them has a bigger latency).

Then we should have a private method/function in the `whombat.api.recordings` module that looks for available storages and then resolves it

```python
resolved_storage = api.recordings.resolve_storage(session, recording)
```

### Audio API

Currently the `whombat.api.audio` holds the functions that loads the audio content as numpy arrays.
However it mixes two responsibilities:

1. Locates the recording path (storage).
2. Uses soundfile to load the required info from the file.

I'd like to change this so that we have API-agnostic audio code living in `whombat.core.audio`. These functions should take in a BytesIO object (or whatever that a storage method `get_recording` returns) and uses `soundfile` to get the right info: mediainfo, whole recording, recording chunk. And then the `whombat.api.audio` should be API aware. So

```python
# Load whole recording as a numpy array for a recording in the specified dataset
wave = await api.audio.read_recording(session, recording, dataset=dataset)

# Same but without specifying the dataset. In this case the resolver should be used to 
# get one potential storage solution where to find the recording. Else it should
# clearly fail with a helpful message.
wave = await api.audio.read_recording(session, recording)

# Get clip (i.e. recording + start_time + end_time) as numpy array
wave = await api.audio.read_clip(session, clip)

# Get chunk
wave = await api.audio.read_chunk(session, recording, offset, num_bytes)
```

These functions should resolve the recording storage and locator, use the storage to get the recording file object and then use the `whombat.core.audio` functions to read the audio data.

While core audio should have similar functions but completely pure:

```python
from whombat.core import audio

# Information that can be used to fill in the metadata of the Recording object.
media_info = await audio.get_media_info(file_obj)

# Read full or bits of file
wave = await audio.read(file_obj, start_time=None, end_time=None, ...)

# Other things that makes sense to move from current api.audio module.
...
```

## Decisions to Specify

## Open Questions
