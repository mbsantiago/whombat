import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

from soundevent.io.aoef import AnnotationProjectObject
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api.annotation_project_sources import (
    RecordingSourceReport,
    pin_recording_sources,
)
from whombat.api.common import utils
from whombat.api.io.aoef.annotation_tasks import get_annotation_tasks
from whombat.api.io.aoef.clip_annotations import get_clip_annotations
from whombat.api.io.aoef.clips import get_clips
from whombat.api.io.aoef.common import parse_aoef_object
from whombat.api.io.aoef.features import get_feature_names
from whombat.api.io.aoef.recordings import (
    _normalize_path,
    resolve_recording_references,
)
from whombat.api.io.aoef.sound_event_annotations import (
    get_sound_event_annotations,
)
from whombat.api.io.aoef.sound_events import get_sound_events
from whombat.api.io.aoef.tags import import_tags
from whombat.api.io.aoef.users import import_users
from whombat.schemas.dataset_import import DatasetImportReport
from whombat.schemas.users import SimpleUser


@dataclass(frozen=True)
class AnnotationProjectImport:
    """Outcome of importing an annotation project.

    Attributes
    ----------
    project
        The imported or existing annotation project.
    sources
        Recording sources the import pinned or reused, by database IDs.
    omitted_recordings
        AOEF UUIDs of recordings left out because no dataset binding could
        supply them. Their clips, sound events, and tasks were not imported.
    """

    project: models.AnnotationProject
    sources: RecordingSourceReport
    omitted_recordings: list[UUID] = field(default_factory=list)


async def import_annotation_project(
    session: AsyncSession,
    src: Path | BinaryIO | str,
    *,
    imported_by: SimpleUser,
    dataset: schemas.Dataset | None = None,
    dataset_import: DatasetImportReport | None = None,
) -> AnnotationProjectImport:
    """Import an AOEF project for existing recordings.

    The project pins one dataset binding as the source of each recording its
    tasks use. A source the project already pins is kept. Otherwise the
    binding is in ``dataset`` when given, else the one whose locator matches
    the incoming recording path, else the lowest dataset ID. Recordings
    without a usable binding are omitted with their clips, sound events, and
    tasks, and the rest of the project is imported.

    Parameters
    ----------
    session : AsyncSession
        Caller-owned transaction.
    src : Path or BinaryIO or str
        AOEF annotation project document.
    imported_by : SimpleUser
        User importing the project.
    dataset : Dataset, optional
        Dataset that supplies the project recordings.
    dataset_import : DatasetImportReport, optional
        Previously verified source-to-current recording identities for legacy
        references without hashes. Supplies the dataset when omitted.

    Returns
    -------
    AnnotationProjectImport
        Imported project, its recording sources, and omitted recordings.

    Raises
    ------
    NotFoundError
        If every recording used by the project's tasks lacks a binding.
    DataIntegrityError
        If ``dataset`` conflicts with a source the project already pins.
    """
    obj = parse_aoef_object(src)

    if obj.data.collection_type != "annotation_project":
        raise exceptions.DataFormatError(
            message=(
                "Invalid Annotation Project file. "
                "The provided file is a valid AOEF object, but it is not an "
                "Annotation Project. Detected object type: "
                f"'{obj.data.collection_type}'. "
                "Please ensure you provided the correct file or convert it "
                "to an Annotation Project."
            ),
            format="aoef-annotation-project",
        )

    imported_data = obj.data
    recordings = await resolve_recording_references(
        session, imported_data, dataset=dataset, dataset_import=dataset_import
    )
    project = await get_or_create_annotation_project(session, imported_data)
    sources, omitted = await _pin_task_recordings(
        session,
        imported_data,
        project.id,
        recordings,
        dataset=dataset,
    )
    for uuid in omitted:
        del recordings[uuid]
    tags = await import_tags(session, imported_data.tags or [])
    users = await import_users(session, imported_data.users or [])
    feature_names = await get_feature_names(session, imported_data)
    clips = await get_clips(
        session,
        imported_data,
        recordings=recordings,
        feature_names=feature_names,
    )
    sound_events = await get_sound_events(
        session,
        imported_data,
        recordings=recordings,
        feature_names=feature_names,
    )
    clip_annotations = await get_clip_annotations(
        session,
        imported_data,
        clips=clips,
        users=users,
        tags=tags,
        user=imported_by,
    )
    await get_sound_event_annotations(
        session,
        imported_data,
        sound_events=sound_events,
        clip_annotations=clip_annotations,
        users=users,
        tags=tags,
        user=imported_by,
    )
    await get_annotation_tasks(
        session,
        imported_data,
        clips=clips,
        annotation_projects={project.uuid: project.id},
        users=users,
        clip_annotations=clip_annotations,
    )
    await add_annotation_tags(
        session,
        imported_data,
        project.id,
        tags,
    )
    session.expire(project, ["tags"])
    return AnnotationProjectImport(
        project=project, sources=sources, omitted_recordings=omitted
    )


async def _pin_task_recordings(
    session: AsyncSession,
    obj: AnnotationProjectObject,
    project_id: int,
    recordings: dict[UUID, int],
    *,
    dataset: schemas.Dataset | None,
) -> tuple[RecordingSourceReport, list[UUID]]:
    """Pin sources for recordings used by tasks and list unusable ones."""
    clip_recordings = {clip.uuid: clip.recording for clip in obj.clips or []}
    used = {
        recordings[clip_recordings[task.clip]]: clip_recordings[task.clip]
        for task in obj.tasks or []
        if clip_recordings.get(task.clip) in recordings
    }
    if not used:
        return RecordingSourceReport(), []

    paths = {source.uuid: source.path for source in obj.recordings or []}
    preferred = await _match_incoming_locators(
        session,
        {rid: paths[uuid] for rid, uuid in used.items() if uuid in paths},
    )
    report = await pin_recording_sources(
        session,
        project_id,
        set(used),
        dataset_id=dataset.id if dataset is not None else None,
        preferred=preferred,
    )
    if report.missing and not report.sources:
        raise exceptions.NotFoundError(
            "None of the recordings used by the project has a dataset "
            "binding to use as its source"
        )
    omitted = sorted(
        uuid for uuid, rid in recordings.items() if rid in report.missing
    )
    return report, omitted


async def _match_incoming_locators(
    session: AsyncSession,
    paths: dict[int, Path],
) -> dict[int, int]:
    """Find the lowest dataset whose binding has the incoming locator."""
    if not paths:
        return {}

    stmt = (
        select(
            models.DatasetRecording.recording_id,
            models.DatasetRecording.dataset_id,
            models.DatasetRecording.path,
        )
        .where(models.DatasetRecording.recording_id.in_(paths))
        .order_by(models.DatasetRecording.dataset_id)
    )
    matches: dict[int, int] = {}
    for recording_id, dataset_id, locator in (
        await session.execute(stmt)
    ).tuples():
        if locator == _normalize_path(paths[recording_id]):
            matches.setdefault(recording_id, dataset_id)
    return matches


async def get_or_create_annotation_project(
    session: AsyncSession,
    obj: AnnotationProjectObject,
) -> models.AnnotationProject:
    stmt = select(models.AnnotationProject).where(
        models.AnnotationProject.uuid == obj.uuid
    )
    result = await session.execute(stmt)
    row = result.unique().one_or_none()
    if row is not None:
        return row[0]

    db_obj = models.AnnotationProject(
        uuid=obj.uuid,
        name=obj.name or "",
        description=obj.description or "",
        annotation_instructions=obj.instructions,
        created_on=obj.created_on or datetime.datetime.now(),
    )
    session.add(db_obj)
    await session.flush()
    return db_obj


async def add_annotation_tags(
    session: AsyncSession,
    project: AnnotationProjectObject,
    project_id: int,
    tags: dict[int, int],
) -> list[models.AnnotationProjectTag]:
    """Add annotation tags to a project."""
    proj_tags = project.project_tags or []
    if not proj_tags:
        return []

    values = [
        {
            "annotation_project_id": project_id,
            "tag_id": tags[tag],
            "created_on": datetime.datetime.now(),
        }
        for tag in proj_tags
        if tag in tags
    ]

    if not values:
        return []

    return await utils.create_objects_without_duplicates(
        session,
        models.AnnotationProjectTag,
        values,
        key=lambda x: (x["annotation_project_id"], x["tag_id"]),
        key_column=(
            tuple_(
                models.AnnotationProjectTag.annotation_project_id,
                models.AnnotationProjectTag.tag_id,
            )
        ),
    )
