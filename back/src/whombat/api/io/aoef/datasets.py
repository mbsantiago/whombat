"""AOEF dataset interchange."""

import asyncio
from collections.abc import Iterable
from dataclasses import replace
from math import isclose, isfinite
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, BinaryIO
from uuid import UUID

from soundevent.io.aoef.dataset import DatasetObject
from soundevent.io.aoef.recording import RecordingObject
from sqlalchemy import or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api.io.aoef.common import parse_aoef_object
from whombat.api.io.aoef.features import get_feature_names
from whombat.api.io.aoef.recordings import (
    _create_recording_features,
    _create_recording_notes,
    _create_recording_tags,
)
from whombat.api.io.aoef.tags import import_tags
from whombat.api.io.aoef.users import import_users
from whombat.api.recordings import recordings
from whombat.core.audio import exceptions as audio_exceptions
from whombat.core.db import exceptions as db_exceptions
from whombat.core.db.create import create_objects_without_duplicates
from whombat.core.metadata import (
    RecordingMetadata,
    read_media_info,
    recording_uuid_from_hash,
    scan_recording_metadata,
    verify_hash,
)
from whombat.core.storages import (
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
    StorageConfigurationError,
    StorageError,
)
from whombat.schemas.dataset_import import (
    DatasetImportEntry,
    DatasetImportReport,
)

if TYPE_CHECKING:
    from whombat.api.datasets import DatasetAPI


async def import_dataset(
    api: "DatasetAPI",
    session: AsyncSession,
    src: Path | BinaryIO | str,
    storage_config: LocalDatasetStorageConfig,
) -> DatasetImportReport:
    """Import a new dataset and bind its verified recordings."""
    if not isinstance(storage_config, LocalDatasetStorageConfig):
        raise StorageConfigurationError("AOEF import requires local storage")
    document = _parse_dataset(src)
    await _require_new_dataset(session, document.uuid, document.name)
    backend = LocalFilesystemStorage(storage_config)
    verified = [
        _verify_entry(backend, source) for source in document.recordings or []
    ]
    async with session.begin_nested():
        entries = await _restore_recordings(session, document, verified)
        if entries and all(entry.recording is None for entry in entries):
            return DatasetImportReport(None, entries)
        dataset = await api.create(
            session,
            name=document.name,
            description=document.description,
            uuid=document.uuid,
            storage=schemas.DatasetStorageCreate(
                config={
                    "storage_type": "local",
                    "schema_version": 1,
                    "base_dir": storage_config.base_dir,
                },
            ),
        )
        entries = await _bind_import_entries(session, dataset, entries)
        await _save_recording_sources(
            session,
            dataset.id,
            (
                (entry.source_uuid, entry.binding.recording.id)
                for entry in entries
                if entry.binding is not None
            ),
        )
    return DatasetImportReport(dataset, entries)


def _parse_dataset(src: Path | BinaryIO | str) -> DatasetObject:
    document = parse_aoef_object(src).data
    if not isinstance(document, DatasetObject):
        raise exceptions.DataFormatError(
            f"Expected an AOEF dataset. Detected object type: '{document.collection_type}'",
            format="aoef-dataset",
        )
    return document


async def restore_recording_sources(
    api: "DatasetAPI",
    session: AsyncSession,
    src: Path | BinaryIO | str,
    dataset: schemas.Dataset | None = None,
) -> schemas.Dataset:
    """Restore recording identities from the original AOEF dataset export."""
    document = _parse_dataset(src)
    if dataset is None:
        dataset = await api.get(session, document.uuid)
    if dataset.uuid != document.uuid:
        raise exceptions.DataFormatError(
            "The original AOEF file must match the selected dataset.",
            format="aoef-dataset",
        )
    if (
        dataset.storage is None
        or dataset.storage.config.get("storage_type") != "local"
    ):
        raise exceptions.DataFormatError(
            "Recording IDs can only be restored for a local dataset.",
            format="aoef-dataset",
        )

    backend = LocalFilesystemStorage(
        LocalDatasetStorageConfig.model_validate(dataset.storage.config)
    )
    rows = await session.execute(
        select(models.Recording.hash, models.Recording.id)
        .join(
            models.DatasetRecording,
            models.DatasetRecording.recording_id == models.Recording.id,
        )
        .where(models.DatasetRecording.dataset_id == dataset.id)
    )
    by_hash = dict(rows.tuples().all())
    sources = document.recordings or []
    checked = await asyncio.to_thread(
        lambda: [
            _verify_entry(backend, source)
            for source in sources
            if source.hash is not None
        ]
    )
    matches = [
        (entry.source_uuid, by_hash[data.hash])
        for entry, data in checked
        if data is not None and data.hash in by_hash
    ]
    if not matches or len(matches) != len(sources):
        raise exceptions.DataFormatError(
            f"Verified {len(matches)} of {len(sources)} recordings against the "
            "existing dataset. Use its original dataset AOEF export and "
            "ensure the referenced audio files are available.",
            format="aoef-dataset",
        )
    await _save_recording_sources(session, dataset.id, matches)
    return dataset


async def _save_recording_sources(
    session: AsyncSession,
    dataset_id: int,
    sources: Iterable[tuple[UUID, int]],
) -> None:
    by_uuid: dict[UUID, int] = {}
    source_model = models.DatasetRecordingSource
    for source_uuid, recording_id in sources:
        if by_uuid.setdefault(source_uuid, recording_id) != recording_id:
            raise db_exceptions.DataIntegrityError(
                f"AOEF recording {source_uuid} identifies multiple recordings"
            )
    async with session.begin_nested():
        results = await create_objects_without_duplicates(
            session,
            source_model,
            [
                {
                    "dataset_id": dataset_id,
                    "source_uuid": uuid,
                    "recording_id": id_,
                }
                for uuid, id_ in by_uuid.items()
            ],
            key=lambda value: (value["dataset_id"], value["source_uuid"]),
            key_column=tuple_(
                source_model.dataset_id, source_model.source_uuid
            ),
        )
        for result in results:
            if (
                result.obj is None
                or result.obj.recording_id != by_uuid[result.key[1]]
            ):
                raise db_exceptions.DataIntegrityError(
                    f"Conflicting AOEF recording identity {result.key[1]}"
                ) from result.error


async def _require_new_dataset(
    session: AsyncSession, dataset_uuid: UUID, name: str
) -> None:
    exists = await session.scalar(
        select(models.Dataset.id)
        .where(
            or_(
                models.Dataset.uuid == dataset_uuid,
                models.Dataset.name == name,
            )
        )
        .limit(1)
    )
    if exists is not None:
        raise db_exceptions.DuplicateObjectError(
            "A dataset with the imported UUID or name already exists"
        )


def _verify_recording(
    storage: LocalFilesystemStorage, locator: str, source: RecordingObject
) -> schemas.RecordingCreate:
    with storage.open_recording(locator) as reader:
        if source.hash is None:
            metadata = scan_recording_metadata(reader)
        else:
            media_info = read_media_info(reader)
            canonical = verify_hash(reader, source.hash)
            metadata = RecordingMetadata(
                canonical, recording_uuid_from_hash(canonical), media_info
            )
    expansion = 1.0 if source.time_expansion is None else source.time_expansion
    if not isfinite(expansion) or expansion <= 0:
        raise ValueError("Time expansion must be positive and finite")
    data = schemas.RecordingCreate.from_metadata(
        metadata,
        time_expansion=expansion,
        date=source.date,
        time=source.time,
        latitude=source.latitude,
        longitude=source.longitude,
        rights=source.rights,
    )
    if not _compatible_audio(source, data):
        raise ValueError("AOEF audio metadata does not match the file")
    return data


def _compatible_audio(
    source: RecordingObject | schemas.Recording, data: schemas.RecordingCreate
) -> bool:
    return (
        source.channels == data.channels
        and source.samplerate == data.samplerate
        and isclose(
            source.duration,
            data.duration,
            rel_tol=1e-9,
            abs_tol=1 / data.samplerate,
        )
        and isclose(
            1.0 if source.time_expansion is None else source.time_expansion,
            data.time_expansion,
        )
    )


def _verify_entry(
    backend: LocalFilesystemStorage, source: RecordingObject
) -> tuple[DatasetImportEntry, schemas.RecordingCreate | None]:
    locator = source.path.as_posix()
    entry = DatasetImportEntry(source.uuid, source.hash, locator)
    try:
        if not source.path.is_absolute() and (
            "\\" in locator or PureWindowsPath(locator).drive
        ):
            windows_path = PureWindowsPath(locator)
            if windows_path.anchor:
                raise ValueError(
                    "Absolute Windows path is outside the selected storage root"
                )
            locator = windows_path.as_posix()
        locator = backend.normalize_locator(locator)
        data = _verify_recording(backend, locator, source)
    except (
        ValueError,
        StorageError,
        OSError,
        audio_exceptions.InvalidAudioFileError,
    ) as error:
        return replace(entry, locator=locator, error=error), None
    return replace(entry, locator=locator), data


async def _restore_recordings(
    session: AsyncSession,
    document: DatasetObject,
    verified: list[tuple[DatasetImportEntry, schemas.RecordingCreate | None]],
) -> list[DatasetImportEntry]:
    candidates = {}
    for _, data in verified:
        if data is not None:
            candidates.setdefault(data.hash, data)
    report = await recordings.create_many(
        session,
        [data.model_dump(mode="python") for data in candidates.values()],
    )
    by_hash = {item.key: item for item in report.outcomes}
    entries = []
    new_sources = []
    mapping = {}
    for source, (entry, data) in zip(
        document.recordings or [], verified, strict=True
    ):
        if data is None:
            entries.append(entry)
            continue
        result = by_hash[data.hash]
        recording = result.obj
        if recording is None:
            entry = replace(
                entry,
                error=result.error
                or db_exceptions.DataIntegrityError(
                    "Could not create recording metadata"
                ),
            )
        elif not _compatible_audio(recording, data):
            entry = replace(
                entry, error=ValueError("Incompatible existing audio metadata")
            )
        else:
            entry = replace(entry, recording=recording)
            if result.status == "created" and data.hash in candidates:
                candidates.pop(data.hash)
                new_sources.append(
                    source.model_copy(update={"uuid": recording.uuid})
                )
                mapping[recording.uuid] = recording.id
        entries.append(entry)
    if not new_sources:
        return entries
    restored = await _import_recording_details(
        session, document, new_sources, mapping
    )
    return [
        replace(
            entry, recording=restored.get(entry.recording.id, entry.recording)
        )
        if entry.recording is not None
        else entry
        for entry in entries
    ]


async def _import_recording_details(
    session: AsyncSession,
    document: DatasetObject,
    sources: list[RecordingObject],
    mapping: dict[UUID, int],
) -> dict[int, schemas.Recording]:
    tag_ids = {tag for source in sources for tag in source.tags or []}
    user_ids = {owner for source in sources for owner in source.owners or []}
    user_ids.update(
        note.created_by
        for source in sources
        for note in source.notes or []
        if note.created_by is not None
    )
    tags = await import_tags(
        session, [tag for tag in document.tags or [] if tag.id in tag_ids]
    )
    users = await import_users(
        session,
        [user for user in document.users or [] if user.uuid in user_ids],
    )
    feature_names = await get_feature_names(
        session, document.model_copy(update={"recordings": sources})
    )
    await _create_recording_tags(session, sources, mapping, tags)
    await _create_recording_notes(session, sources, mapping, users)
    await _create_recording_features(session, sources, mapping, feature_names)
    session.add_all(
        [
            models.RecordingOwner(
                recording_id=mapping[source.uuid], user_id=users[owner]
            )
            for source in sources
            for owner in dict.fromkeys(source.owners or [])
            if owner in users
        ]
    )
    await session.flush()
    result = await session.scalars(
        select(models.Recording)
        .where(models.Recording.id.in_(mapping.values()))
        .execution_options(populate_existing=True)
    )
    return {
        row.id: schemas.Recording.model_validate(row)
        for row in result.unique()
    }


async def _bind_import_entries(
    session: AsyncSession,
    dataset: schemas.Dataset,
    entries: list[DatasetImportEntry],
) -> list[DatasetImportEntry]:
    first = {}
    for entry in entries:
        if entry.recording is not None:
            first.setdefault(entry.recording.id, entry.locator)
    results = await create_objects_without_duplicates(
        session,
        models.DatasetRecording,
        [
            {"dataset_id": dataset.id, "recording_id": id_, "path": locator}
            for id_, locator in first.items()
        ],
        key=lambda value: (value["dataset_id"], value["recording_id"]),
        key_column=tuple_(
            models.DatasetRecording.dataset_id,
            models.DatasetRecording.recording_id,
        ),
    )
    by_key = {result.key: result for result in results}
    seen = set()
    bound = []
    for entry in entries:
        recording = entry.recording
        if recording is None:
            bound.append(entry)
            continue
        result = by_key[dataset.id, recording.id]
        if result.obj is None:
            raise db_exceptions.DataIntegrityError(
                "Could not create imported dataset binding"
            ) from result.error
        retained = result.obj.path
        if retained != entry.locator:
            outcome = "duplicate"
        elif recording.id in seen:
            outcome = "already_bound"
        else:
            outcome = "bound"
        seen.add(recording.id)
        bound.append(
            replace(
                entry,
                binding=schemas.DatasetRecording(
                    recording=recording, path=retained
                ),
                outcome=outcome,
            )
        )
    return bound
