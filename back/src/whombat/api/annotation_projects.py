"""Python API for annotation projects."""

from typing import Sequence
from uuid import UUID

from soundevent import data
from sqlalchemy import and_, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api import annotation_project_sources as recording_sources
from whombat.api import common
from whombat.api.annotation_tasks import annotation_tasks
from whombat.api.clip_annotations import clip_annotations
from whombat.api.common import BaseAPI
from whombat.api.datasets import datasets
from whombat.api.io.aoef.recordings import get_pinned_export_paths
from whombat.api.tags import tags
from whombat.core.db import exceptions as db_exceptions
from whombat.filters.annotation_tasks import (
    AnnotationProjectFilter as AnnotationTaskAnnotationProjectFilter,
)
from whombat.filters.base import Filter
from whombat.filters.clip_annotations import AnnotationProjectFilter

__all__ = [
    "AnnotationProjectAPI",
    "annotation_projects",
]


class AnnotationProjectAPI(
    BaseAPI[
        UUID,
        models.AnnotationProject,
        schemas.AnnotationProject,
        schemas.AnnotationProjectCreate,
        schemas.AnnotationProjectUpdate,
    ]
):
    _model = models.AnnotationProject
    _schema = schemas.AnnotationProject

    async def create(
        self,
        session: AsyncSession,
        name: str,
        description: str,
        annotation_instructions: str | None = None,
        **kwargs,
    ) -> schemas.AnnotationProject:
        """Create an annotation project.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        name
            Name of the annotation project.
        description
            Description of the annotation project.
        annotation_instructions
            Intructions for annotators on how to successfully annotate
            an annotation task. This is important for ensuring that
            annotations are consistent across annotators, and provides
            a unambiguous definition of what a completed annotation
            task should look like.
        **kwargs
            Additional keyword arguments to pass to the creation.

        Returns
        -------
        schemas.AnnotationProject
            Created annotation project.
        """
        return await self.create_from_data(
            session,
            schemas.AnnotationProjectCreate(
                name=name,
                description=description,
                annotation_instructions=annotation_instructions,
            ),
            **kwargs,
        )

    async def add_tag(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
        tag: schemas.Tag,
    ) -> schemas.AnnotationProject:
        """Add a tag to an annotation project.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project to add the tag to.
        tag
            Tag to add.

        Returns
        -------
        schemas.AnnotationProject
            Annotation project with the tag added.
        """
        for t in obj.tags:
            if t.id == tag.id:
                raise db_exceptions.DuplicateObjectError(
                    f"Tag {tag.id} already exists in annotation "
                    f"project {obj.id}"
                )

        await common.create_object(
            session,
            models.AnnotationProjectTag,
            annotation_project_id=obj.id,
            tag_id=tag.id,
        )

        obj = obj.model_copy(
            update=dict(
                tags=[*obj.tags, tag],
            )
        )
        self._update_cache(obj)
        return obj

    async def remove_tag(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
        tag: schemas.Tag,
    ) -> schemas.AnnotationProject:
        """Remove a tag from an annotation project.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project to remove the tag from.
        tag
            Tag to remove.

        Returns
        -------
        schemas.AnnotationProject
            Annotation project with the tag removed.
        """
        for t in obj.tags:
            if t.id == tag.id:
                break
        else:
            raise exceptions.NotFoundError(
                f"Tag {tag.id} does not exist in annotation project {obj.id}"
            )

        await common.delete_object(
            session,
            models.AnnotationProjectTag,
            and_(
                models.AnnotationProjectTag.annotation_project_id == obj.id,
                models.AnnotationProjectTag.tag_id == tag.id,
            ),
        )

        obj = obj.model_copy(
            update=dict(
                tags=[t for t in obj.tags if t.id != tag.id],
            )
        )
        self._update_cache(obj)
        return obj

    async def add_task(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
        clip: schemas.Clip,
        *,
        dataset: schemas.Dataset | None = None,
    ) -> schemas.AnnotationTask:
        """Add a clip to a project as a task.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project to add the task to.
        clip
            Clip to annotate.
        dataset
            Dataset to pin as the recording source when the project has none
            for the clip's recording. By default, the lowest dataset ID that
            binds the recording.

        Returns
        -------
        schemas.AnnotationTask
            Created task.
        """
        clip_annotation = await clip_annotations.create(session, clip)
        return await annotation_tasks.create(
            session,
            obj,
            clip,
            dataset=dataset,
            clip_annotation_id=clip_annotation.id,
        )

    async def get_recording_sources(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
    ) -> list[schemas.RecordingSource]:
        """List the dataset bindings pinned for the project's recordings.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project.

        Returns
        -------
        list[schemas.RecordingSource]
            One entry per pinned recording, ordered by recording UUID.
            Recordings that the project uses without a source are absent.
        """
        source = models.AnnotationProjectRecordingSource
        stmt = (
            select(
                models.Recording.uuid,
                models.Dataset.uuid,
                models.DatasetRecording.path,
            )
            .select_from(source)
            .join(models.Recording, models.Recording.id == source.recording_id)
            .join(models.Dataset, models.Dataset.id == source.dataset_id)
            .join(
                models.DatasetRecording,
                (models.DatasetRecording.dataset_id == source.dataset_id)
                & (
                    models.DatasetRecording.recording_id == source.recording_id
                ),
            )
            .where(source.annotation_project_id == obj.id)
            .order_by(models.Recording.uuid)
        )
        return [
            schemas.RecordingSource(
                recording_uuid=recording_uuid,
                dataset_uuid=dataset_uuid,
                path=path,
            )
            for recording_uuid, dataset_uuid, path in (
                await session.execute(stmt)
            ).tuples()
        ]

    async def get_missing_recording_sources(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
    ) -> list[UUID]:
        """List recordings the project uses without a pinned source.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project.

        Returns
        -------
        list[UUID]
            UUIDs of recordings used by tasks that have no source, ordered
            by UUID.
        """
        source = models.AnnotationProjectRecordingSource
        stmt = (
            select(models.Recording.uuid)
            .join(models.Clip, models.Clip.recording_id == models.Recording.id)
            .join(
                models.AnnotationTask,
                models.AnnotationTask.clip_id == models.Clip.id,
            )
            .where(
                models.AnnotationTask.annotation_project_id == obj.id,
                ~exists().where(
                    source.annotation_project_id == obj.id,
                    source.recording_id == models.Recording.id,
                ),
            )
            .distinct()
            .order_by(models.Recording.uuid)
        )
        return list((await session.execute(stmt)).scalars().all())

    async def assign_recording_source(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
        recording: schemas.Recording,
        dataset: schemas.Dataset,
    ) -> schemas.RecordingSource:
        """Pin a dataset binding as the source of a recording in a project.

        Fills a missing source for existing work. The project keeps an
        existing source for as long as it uses the recording.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project.
        recording
            Recording the project uses.
        dataset
            Dataset that binds the recording.

        Returns
        -------
        schemas.RecordingSource
            The pinned source.

        Raises
        ------
        NotFoundError
            If the project does not use the recording, or the dataset does
            not bind it.
        DataIntegrityError
            If the project already pins a different source.
        """
        missing = await self.get_missing_recording_sources(session, obj)
        sources = await recording_sources.get_recording_sources(
            session, obj.id, {recording.id}
        )
        if recording.uuid not in missing and recording.id not in sources:
            raise exceptions.NotFoundError(
                f"Annotation project {obj.id} does not use recording "
                f"{recording.uuid}"
            )
        await recording_sources.capture_recording_sources(
            session, obj.id, {recording.id}, dataset_id=dataset.id
        )
        path = await datasets.get_recording_locator(
            session, dataset, recording
        )
        return schemas.RecordingSource(
            recording_uuid=recording.uuid,
            dataset_uuid=dataset.uuid,
            path=path,
        )

    async def get_annotations(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
        *,
        limit: int = 1000,
        offset: int = 0,
        filters: Sequence[Filter] | None = None,
        sort_by: str | None = "-created_on",
    ) -> tuple[Sequence[schemas.ClipAnnotation], int]:
        """Get a list of annotations for an annotation project.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Annotation project to get annotations for.
        limit
            Maximum number of annotations to return. By default 1000.
        offset
            Offset of the first annotation to return. By default 0.
        filters
            Filters to apply. Only annotations matching all filters will
            be returned. By default None.
        sort_by
            Field to sort by.

        Returns
        -------
        annotations : list[schemas.ClipAnnotation]
            List of clip annotations.
        count : int
            Total number of annotations matching the given criteria.
            This number may be larger than the number of annotations
            returned if limit is smaller than the total number of annotations
            matching the given criteria.
        """
        return await clip_annotations.get_many(
            session,
            limit=limit,
            offset=offset,
            filters=[
                AnnotationProjectFilter(eq=obj.uuid),
                *(filters or []),
            ],
            sort_by=sort_by,
        )

    async def from_soundevent(
        self,
        session: AsyncSession,
        data: data.AnnotationProject,
    ) -> schemas.AnnotationProject:
        """Convert a soundevent Annotation Project to a Whombat annotation project.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        data
            soundevent annotation project.

        Returns
        -------
        schemas.AnnotationProject
            Whombat annotation project.
        """
        try:
            annotation_project = await self.get(session, data.uuid)
        except exceptions.NotFoundError:
            annotation_project = await self.create(
                session,
                name=data.name or "",
                description=data.description or "",
                annotation_instructions=data.instructions or "",
                uuid=data.uuid,
                created_on=data.created_on,
            )

        for clip_annotation in data.clip_annotations:
            await clip_annotations.from_soundevent(session, clip_annotation)

        return annotation_project

    async def to_soundevent(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationProject,
    ) -> data.AnnotationProject:
        """Convert a Whombat annotation project to a soundevent annotation project.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Whombat annotation project.

        Returns
        -------
        data.AnnotationProject
            soundevent annotation project. Recording paths come from the
            bindings pinned as the project's recording sources.

        Raises
        ------
        NotFoundError
            If a recording has no pinned source, or its source is not a
            local binding with a portable locator.
        """
        tasks, _ = await annotation_tasks.get_many(
            session,
            limit=-1,
            filters=[AnnotationTaskAnnotationProjectFilter(eq=obj.uuid)],
        )

        stmt = (
            select(models.Clip, models.AnnotationTask.id)
            .join(
                models.AnnotationTask,
                models.Clip.id == models.AnnotationTask.clip_id,
            )
            .where(
                models.AnnotationTask.id.in_({t.id for t in tasks}),
            )
        )
        results = await session.execute(stmt)
        mapping = {r[1]: r[0] for r in results.unique().all()}

        annotations, _ = await self.get_annotations(session, obj, limit=-1)
        recording_ids = {clip.recording_id for clip in mapping.values()} | {
            item.clip.recording.id for item in annotations
        }
        paths = await get_pinned_export_paths(
            session,
            await recording_sources.get_recording_sources(
                session, obj.id, recording_ids
            ),
            recording_ids,
        )
        se_tasks = [
            await annotation_tasks.to_soundevent(
                session,
                task,
                clip=schemas.Clip.model_validate(mapping[task.id]),
                recording_path=paths[mapping[task.id].recording_id],
            )
            for task in tasks
            if task.id in mapping
        ]

        se_clip_annotations = [
            await clip_annotations.to_soundevent(
                session, ca, recording_path=paths[ca.clip.recording.id]
            )
            for ca in annotations
        ]

        return data.AnnotationProject(
            uuid=obj.uuid,
            name=obj.name,
            description=obj.description,
            instructions=obj.annotation_instructions,
            created_on=obj.created_on,
            clip_annotations=se_clip_annotations,
            annotation_tags=[tags.to_soundevent(tag) for tag in obj.tags],
            tasks=se_tasks,
        )


annotation_projects = AnnotationProjectAPI()
