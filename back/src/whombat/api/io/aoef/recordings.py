import logging
from pathlib import Path, PureWindowsPath
from re import fullmatch
from uuid import UUID

from soundevent.audio import compute_md5_checksum
from soundevent.io.aoef import (
    AnnotationSetObject,
    EvaluationObject,
    PredictionSetObject,
)
from soundevent.io.aoef.recording import RecordingObject
from sqlalchemy import or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api.common import create_objects_without_duplicates
from whombat.api.io.aoef.common import get_mapping
from whombat.api.io.aoef.notes import import_notes
from whombat.core.db import exceptions as db_exceptions
from whombat.core.metadata import verify_hash
from whombat.core.storages import StorageError, build_storage
from whombat.schemas.dataset_import import DatasetImportReport

logger = logging.getLogger(__name__)


async def get_export_recording_paths(
    session: AsyncSession,
    recording_ids: set[int],
    dataset: schemas.Dataset | None,
) -> dict[int, Path]:
    """Select portable AOEF paths from local bindings in dataset ID order."""
    if not recording_ids:
        return {}

    stmt = (
        select(
            models.DatasetRecording.recording_id, models.DatasetRecording.path
        )
        .join(
            models.DatasetStorage,
            models.DatasetStorage.dataset_id
            == models.DatasetRecording.dataset_id,
        )
        .where(
            models.DatasetRecording.recording_id.in_(recording_ids),
            models.DatasetStorage.storage_type == "local",
        )
        .order_by(
            models.DatasetRecording.dataset_id,
            models.DatasetRecording.recording_id,
        )
    )
    if dataset is not None:
        stmt = stmt.where(models.DatasetRecording.dataset_id == dataset.id)

    locators: dict[int, str] = {}
    for recording_id, locator in (await session.execute(stmt)).tuples():
        locators.setdefault(recording_id, locator)
    if missing := recording_ids - locators.keys():
        raise exceptions.NotFoundError(
            f"Recordings require local dataset bindings: {sorted(missing)}"
        )

    return _portable_export_paths(locators)


def _portable_export_paths(locators: dict[int, str]) -> dict[int, Path]:
    """Validate locators as portable AOEF paths that no two recordings share."""
    paths: dict[int, Path] = {}
    recording_by_path: dict[Path, int] = {}
    for recording_id, locator in locators.items():
        path = Path(locator)
        if (
            not path.parts
            or path.is_absolute()
            or ".." in path.parts
            or path.as_posix() != locator
            or "\\" in locator
            or PureWindowsPath(locator).drive
        ):
            raise exceptions.DataFormatError(
                "Recording locator is not a portable AOEF path", format="aoef"
            )
        if path in recording_by_path:
            raise db_exceptions.DataIntegrityError(
                f"Recordings {recording_by_path[path]} and "
                f"{recording_id} share export locator {locator!r}"
            )
        recording_by_path[path] = recording_id
        paths[recording_id] = path

    return paths


async def get_pinned_export_paths(
    session: AsyncSession,
    sources: dict[int, int],
    recording_ids: set[int],
) -> dict[int, Path]:
    """Select portable AOEF paths from pinned recording sources.

    Parameters
    ----------
    session
        Database session.
    sources
        Pinned dataset ID by recording ID.
    recording_ids
        Recordings to export.

    Raises
    ------
    NotFoundError
        If a recording has no source or its source is not a local binding.
    """
    if missing := recording_ids - sources.keys():
        raise exceptions.NotFoundError(
            f"Recordings have no pinned recording source: {sorted(missing)}"
        )
    if not recording_ids:
        return {}

    stmt = (
        select(
            models.DatasetRecording.dataset_id,
            models.DatasetRecording.recording_id,
            models.DatasetRecording.path,
        )
        .join(
            models.DatasetStorage,
            models.DatasetStorage.dataset_id
            == models.DatasetRecording.dataset_id,
        )
        .where(
            models.DatasetRecording.recording_id.in_(recording_ids),
            models.DatasetStorage.storage_type == "local",
        )
    )
    locators: dict[int, str] = {}
    for dataset_id, recording_id, locator in (
        await session.execute(stmt)
    ).tuples():
        if sources[recording_id] == dataset_id:
            locators[recording_id] = locator
    if missing := recording_ids - locators.keys():
        raise exceptions.NotFoundError(
            "Recording sources require local dataset bindings: "
            f"{sorted(missing)}"
        )
    return _portable_export_paths(locators)


def _is_md5_hash(value: str) -> bool:
    """Check if a string is a valid MD5 hash."""
    return bool(fullmatch(r"(?:md5:)?[0-9a-f]{32}", value))


def _is_sha256_hash(value: str) -> bool:
    """Check if a string is a valid SHA256 hash."""
    return bool(fullmatch(r"(?:sha256:)?[0-9a-f]{64}", value))


def _normalize_hash(value: str) -> str | None:
    """Normalize a hash string to the format 'sha256:<hash>'."""
    value = value.lower()

    if _is_sha256_hash(value):
        return f"sha256:{value.removeprefix('sha256:')}"

    return None


def _normalize_path(path: Path) -> str:
    str_path = path.as_posix()

    if not path.is_absolute() and "\\" in str_path:
        return PureWindowsPath(path).as_posix()

    return str_path


async def get_recordings(
    session: AsyncSession,
    obj: AnnotationSetObject | EvaluationObject | PredictionSetObject,
    tags: dict[int, int],
    users: dict[UUID, UUID],
    feature_names: dict[str, int],
    audio_dir: Path,
    base_audio_dir: Path,
    should_import: bool = True,
) -> dict[UUID, int]:
    if obj.recordings and should_import:
        return await import_recordings(
            session,
            obj.recordings,
            tags=tags,
            users=users,
            feature_names=feature_names,
            audio_dir=audio_dir,
            base_audio_dir=base_audio_dir,
        )

    recording_uuids: set[UUID] = set()

    for sound_event in obj.sound_events or []:
        recording_uuids.add(sound_event.recording)

    for clip in obj.clips or []:
        recording_uuids.add(clip.recording)

    if not recording_uuids:
        return {}

    return await get_mapping(session, recording_uuids, models.Recording)


def _get_imported_recording_uuids(
    dataset: schemas.Dataset | None,
    report: DatasetImportReport,
) -> tuple[schemas.Dataset, dict[UUID, UUID]]:
    if report.dataset is None or (
        dataset is not None and dataset.uuid != report.dataset.uuid
    ):
        raise db_exceptions.DataIntegrityError(
            "Dataset import report does not match the selected dataset"
        )
    return report.dataset, {
        entry.source_uuid: entry.recording.uuid
        for entry in report.entries
        if entry.recording is not None and entry.binding is not None
    }


async def resolve_recording_references(
    session: AsyncSession,
    obj: AnnotationSetObject | EvaluationObject | PredictionSetObject,
    *,
    dataset: schemas.Dataset | None = None,
    dataset_import: DatasetImportReport | None = None,
) -> dict[UUID, int]:
    """Resolve AOEF references to existing recording identities."""
    imported_uuids: dict[UUID, UUID] = {}
    if dataset_import is not None:
        dataset, imported_uuids = _get_imported_recording_uuids(
            dataset, dataset_import
        )

    uuids = {clip.recording for clip in obj.clips or []}
    uuids.update(event.recording for event in obj.sound_events or [])
    if not uuids:
        return {}

    # Normalize content hashes supplied for referenced recordings.
    source_by_uuid = {
        source.uuid: source
        for source in obj.recordings or []
        if source.uuid in uuids
    }
    canonical = {
        key: normalized
        for key, source in source_by_uuid.items()
        if source.hash is not None
        and (normalized := _normalize_hash(source.hash)) is not None
    }

    # Fetch existing identities in one query
    stmt = select(
        models.Recording.uuid, models.Recording.id, models.Recording.hash
    ).where(
        or_(
            models.Recording.uuid.in_(uuids | set(imported_uuids.values())),
            models.Recording.hash.in_(set(canonical.values())),
        )
    )
    if dataset is not None:
        stmt = stmt.join(
            models.DatasetRecording,
            models.DatasetRecording.recording_id == models.Recording.id,
        ).where(models.DatasetRecording.dataset_id == dataset.id)

    rows = (await session.execute(stmt)).tuples().all()
    by_uuid = {uuid: id_ for uuid, id_, _ in rows}
    by_hash = {hash_: id_ for _, id_, hash_ in rows}

    # Prefer canonical hashes, then known UUIDs. Legacy references can use a
    # verified import mapping or a file whose MD5 and canonical hash both
    # match.
    resolved = {}
    for key in sorted(uuids):
        source = source_by_uuid.get(key)
        if key in canonical:
            resolved_id = by_hash.get(canonical[key])
        elif key in by_uuid:
            resolved_id = by_uuid[key]
        elif (source is None or source.hash is None) and key in imported_uuids:
            resolved_id = by_uuid.get(imported_uuids[key])
        else:
            resolved_id = (
                await _resolve_legacy_reference(session, source, dataset)
                if source is not None
                else None
            )

        if resolved_id is not None:
            resolved[key] = resolved_id
            continue

        raise exceptions.NotFoundError(
            f"Could not resolve AOEF recording {key}"
        )

    return resolved


async def _resolve_legacy_reference(
    session: AsyncSession,
    source: RecordingObject,
    dataset: schemas.Dataset | None,
) -> int | None:
    if source.hash is None or not _is_md5_hash(source.hash.lower()):
        return None

    stmt = (
        select(
            models.DatasetRecording.recording_id,
            models.DatasetRecording.path,
            models.Recording.hash,
            models.DatasetStorage.config,
        )
        .join(
            models.Recording,
            models.Recording.id == models.DatasetRecording.recording_id,
        )
        .join(
            models.DatasetStorage,
            models.DatasetStorage.dataset_id
            == models.DatasetRecording.dataset_id,
        )
        .where(models.DatasetStorage.storage_type == "local")
    )

    if dataset is not None:
        stmt = stmt.where(models.DatasetRecording.dataset_id == dataset.id)

    path = _normalize_path(source.path)
    if not Path(path).is_absolute():
        stmt = stmt.where(models.DatasetRecording.path == path)

    candidates = await session.execute(stmt)
    matches = set()

    for id_, locator, hash_, config in candidates.tuples():
        try:
            storage = build_storage(config)

            if storage.normalize_locator(path) != locator:
                continue

            with storage.open_recording(locator) as reader:
                if verify_hash(reader, source.hash) == hash_:
                    matches.add(id_)

        except (StorageError, ValueError, OSError):
            continue

    if len(matches) > 1:
        raise db_exceptions.DataIntegrityError(
            f"Ambiguous AOEF recording {source.uuid}"
        )

    return next(iter(matches), None)


async def import_recordings(
    session: AsyncSession,
    recordings: list[RecordingObject],
    tags: dict[int, int],
    users: dict[UUID, UUID],
    feature_names: dict[str, int],
    audio_dir: Path | None = None,
    base_audio_dir: Path | None = None,
) -> dict[UUID, int]:
    """Import a set of recordings in AOEF format into the database.

    Notes
    -----
    This function trusts the caller to have checked the validity of the
    recording data. It will check if the recording file exists, but it will
    not check if it is a valid audio file nor reread its metadata.
    """
    if not recordings:
        return {}

    if base_audio_dir is None:
        base_audio_dir = Path.home()

    if not audio_dir:
        # If no audio directory is given, assume that the paths are relative
        # to the base audio directory
        audio_dir = base_audio_dir

    if not audio_dir.is_absolute():
        # If the audio directory is not absolute, assume that it is relative
        # to the base audio directory
        audio_dir = base_audio_dir / audio_dir

    if not audio_dir.is_relative_to(base_audio_dir):
        raise ValueError(
            f"Audio directory {audio_dir} is not in the base audio directory"
        )

    # Filter out invalid recordings
    recordings = [
        rec
        for rec in recordings
        if check_recording(
            rec,
            audio_dir=audio_dir,
            base_audio_dir=base_audio_dir,
        )
    ]

    mapping: dict[UUID, int] = {}

    # Get existing recordings by UUID
    recs_by_uuid = await _get_existing_recordings_by_uuid(session, recordings)
    mapping.update(recs_by_uuid)

    # Get existing recordings by hash
    recs_by_hash = await _get_existing_recordings_by_hash(
        session, [rec for rec in recordings if rec.uuid not in mapping]
    )
    mapping.update(recs_by_hash)

    # Create all missing recordings
    missing_recordings = [
        rec
        for rec in recordings
        if rec.uuid not in mapping and rec.hash not in mapping
    ]
    new_recordings = await _create_recordings(
        session,
        missing_recordings,
        audio_dir,
        base_audio_dir,
    )
    mapping.update(new_recordings)

    # Create recording tags
    await _create_recording_tags(session, recordings, mapping, tags)

    # Create recording notes
    await _create_recording_notes(session, recordings, mapping, users)

    # Create recording features
    await _create_recording_features(
        session,
        recordings,
        mapping,
        feature_names,
    )

    return mapping


async def _get_existing_recordings_by_uuid(
    session: AsyncSession,
    recordings: list[RecordingObject],
) -> dict[UUID, int]:
    uuids = {rec.uuid for rec in recordings}
    if not uuids:
        return {}
    existing_recordings = await session.execute(
        select(models.Recording).filter(models.Recording.uuid.in_(uuids))
    )
    return {
        rec.uuid: rec.id
        for rec in existing_recordings.unique().scalars().all()
    }


async def _get_existing_recordings_by_hash(
    session: AsyncSession,
    recordings: list[RecordingObject],
) -> dict[UUID, int]:
    hashes = {rec.hash for rec in recordings}
    if not hashes:
        return {}
    existing_recordings = await session.execute(
        select(models.Recording).filter(models.Recording.hash.in_(hashes))
    )
    return {
        rec.uuid: rec.id
        for rec in existing_recordings.unique().scalars().all()
    }


def _get_recording_hash(
    rec: RecordingObject,
    audio_dir: Path,
    base_audio_dir: Path,
) -> str:
    if rec.hash:
        return rec.hash

    path = base_audio_dir / audio_dir / rec.path
    return compute_md5_checksum(path)


async def _create_recordings(
    session: AsyncSession,
    recordings: list[RecordingObject],
    audio_dir: Path,
    base_audio_dir: Path,
) -> dict[UUID, int]:
    values = [
        {
            "uuid": rec.uuid,
            "hash": _get_recording_hash(rec, audio_dir, base_audio_dir),
            "time_expansion": rec.time_expansion or 1,
            "duration": rec.duration,
            "samplerate": rec.samplerate,
            "channels": rec.channels,
            "latitude": rec.latitude,
            "longitude": rec.longitude,
            "date": rec.date,
            "time": rec.time,
            "rights": rec.rights,
        }
        for rec in recordings
    ]
    recs = await create_objects_without_duplicates(
        session,
        models.Recording,
        values,
        key=lambda x: x["uuid"],
        key_column=models.Recording.uuid,
    )
    return {rec.uuid: rec.id for rec in recs}


async def _create_recording_tags(
    session: AsyncSession,
    recordings: list[RecordingObject],
    mapping: dict[UUID, int],
    tags: dict[int, int],
) -> None:
    values = []
    for recording in recordings:
        if not recording.tags:
            # If recording has no tags, skip it
            continue

        rec_db_id = mapping.get(recording.uuid)

        if rec_db_id is None:
            # If recording could not be created, skip it
            continue

        for tag_id in recording.tags:
            tag_db_id = tags.get(tag_id)

            if tag_db_id is None:
                # If tag could not be found, skip it
                continue

            values.append({"recording_id": rec_db_id, "tag_id": tag_db_id})

    await create_objects_without_duplicates(
        session,
        models.RecordingTag,
        values,
        key=lambda x: (x["recording_id"], x["tag_id"]),
        key_column=tuple_(
            models.RecordingTag.recording_id, models.RecordingTag.tag_id
        ),
    )


async def _create_recording_notes(
    session: AsyncSession,
    recordings: list[RecordingObject],
    mapping: dict[UUID, int],
    users: dict[UUID, UUID],
) -> None:
    notes = [
        note for recording in recordings for note in recording.notes or []
    ]

    note_mapping = await import_notes(session, notes, users)

    values = []
    for recording in recordings:
        if not recording.notes:
            # If recording has no notes, skip it
            continue

        rec_db_id = mapping.get(recording.uuid)

        if rec_db_id is None:
            # If recording could not be created, skip it
            continue

        for note in recording.notes:
            note_db_id = note_mapping.get(note.uuid)

            if note_db_id is None:
                # If note could not be found, skip it
                continue

            values.append({"recording_id": rec_db_id, "note_id": note_db_id})

    await create_objects_without_duplicates(
        session,
        models.RecordingNote,
        values,
        key=lambda x: (x["recording_id"], x["note_id"]),
        key_column=tuple_(
            models.RecordingNote.recording_id,
            models.RecordingNote.note_id,
        ),
    )


async def _create_recording_features(
    session: AsyncSession,
    recordings: list[RecordingObject],
    mapping: dict[UUID, int],
    feature_names: dict[str, int],
) -> None:
    values = []
    for recording in recordings:
        if not recording.features:
            # If recording has no features, skip it
            continue

        rec_db_id = mapping.get(recording.uuid)

        if rec_db_id is None:
            # If recording could not be created, skip it
            continue

        for name, value in recording.features.items():
            feature_name_db_id = feature_names.get(name)
            if feature_name_db_id is None:
                # If feature name could not be found, skip it
                continue

            values.append(
                {
                    "recording_id": rec_db_id,
                    "feature_name_id": feature_name_db_id,
                    "value": value,
                }
            )

    await create_objects_without_duplicates(
        session,
        models.RecordingFeature,
        values,
        key=lambda x: (x["recording_id"], x["feature_name_id"]),
        key_column=tuple_(
            models.RecordingFeature.recording_id,
            models.RecordingFeature.feature_name_id,
        ),
    )


def check_recording(
    recording: RecordingObject,
    audio_dir: Path,
    base_audio_dir: Path,
) -> bool:
    """Check if a recording is valid."""
    path = recording.path

    if path.is_absolute() and not path.exists():
        logger.warning(f"Recording file {path} not found")
        return False

    path = check_multi_platform_path(path, audio_dir)

    if not path:
        logger.warning(f"Recording file {path} not found")
        return False

    if not path.is_relative_to(base_audio_dir):
        logger.warning(
            f"Recording file {path} is not in the base audio directory"
        )
        return False

    return True


def check_multi_platform_path(path: Path, audio_dir: Path) -> Path | None:
    if (audio_dir / path).exists():
        return (audio_dir / path).resolve()

    windows_path = PureWindowsPath(str(path))
    converted = audio_dir.joinpath(*windows_path.parts)
    if converted.exists():
        return converted.resolve()


def normalize_audio_path(
    recording: RecordingObject,
    audio_dir: Path,
    base_audio_dir: Path,
) -> Path:
    """Normalize the audio path of a recording."""
    path = recording.path

    if not path.is_absolute():
        # If the path is not absolute, assume that it is relative to the audio
        # directory
        path = audio_dir / path

    # Return the path relative to the base audio directory
    return path.relative_to(base_audio_dir)
