"""REST API routes for annotation tasks."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from soundevent.data import AnnotationState
from sqlalchemy import select

from whombat import api, schemas
from whombat.filters.annotation_tasks import AnnotationTaskFilter
from whombat.filters.clips import UUIDFilter as ClipUUIDFilter
from whombat.models import AnnotationTask, Clip, Dataset, DatasetRecording
from whombat.routes.dependencies import Session, get_current_user_dependency
from whombat.routes.dependencies.settings import WhombatSettings
from whombat.routes.types import Limit, Offset

__all__ = [
    "get_annotation_tasks_router",
]


class TaskClipAnnotation(schemas.ClipAnnotation):
    """Clip annotation with a locator for the task header."""

    recording_path: str | None = None


def get_annotation_tasks_router(settings: WhombatSettings) -> APIRouter:
    """Get the API router for annotation tasks."""
    active_user = get_current_user_dependency(settings)

    annotation_tasks_router = APIRouter()

    @annotation_tasks_router.post(
        "/",
        response_model=list[schemas.AnnotationTask],
    )
    async def create_tasks(
        session: Session,
        annotation_project_uuid: UUID,
        clip_uuids: list[UUID],
    ):
        """Create multiple annotation tasks."""
        annotation_project = await api.annotation_projects.get(
            session,
            annotation_project_uuid,
        )
        clips, _ = await api.clips.get_many(
            session,
            limit=-1,
            filters=[
                ClipUUIDFilter(
                    isin=clip_uuids,
                ),
            ],
        )
        # Create empty clip annotations
        clip_annotations = await api.clip_annotations.create_many(
            session,
            data=[dict(clip_id=clip.id) for clip in clips],
        )
        tasks = await api.annotation_tasks.create_many_without_duplicates(
            session,
            data=[
                dict(
                    annotation_project_id=annotation_project.id,
                    clip_annotation_id=clip_annotation.id,
                    clip_id=clip_annotation.clip.id,
                )
                for clip_annotation in clip_annotations
            ],
            return_all=True,
        )
        await session.commit()
        return tasks

    @annotation_tasks_router.get(
        "/",
        response_model=schemas.Page[schemas.AnnotationTask],
    )
    async def get_tasks(
        session: Session,
        filter: Annotated[AnnotationTaskFilter, Depends(AnnotationTaskFilter)],  # type: ignore
        limit: Limit = 10,
        offset: Offset = 0,
        sort_by: str = "-created_on",
        seed: int = 0,
    ):
        """Get a page of annotation tasks.

        `sort_by` is a task column such as `created_on`, or one of
        `completed_on`, `recording_date` or `random`. A leading `-` sorts in
        descending order. The `random` order is repeatable for a given
        `seed`.
        """
        tasks, total = await api.annotation_tasks.get_many(
            session,
            limit=limit,
            offset=offset,
            filters=[filter],
            sort_by=sort_by,
            seed=seed,
        )
        if tasks:
            rows = await session.execute(
                select(AnnotationTask.uuid, Dataset.name)
                .join(Clip, AnnotationTask.clip_id == Clip.id)
                .join(
                    DatasetRecording,
                    DatasetRecording.recording_id == Clip.recording_id,
                )
                .join(Dataset, Dataset.id == DatasetRecording.dataset_id)
                .where(AnnotationTask.uuid.in_([task.uuid for task in tasks]))
                .order_by(Dataset.id)
            )
            dataset_names = {}
            for task_uuid, dataset_name in rows:
                dataset_names.setdefault(task_uuid, dataset_name)
            for task in tasks:
                task.dataset_name = dataset_names.get(task.uuid)
        return schemas.Page(
            items=tasks,
            total=total,
            limit=limit,
            offset=offset,
        )

    @annotation_tasks_router.delete(
        "/detail/",
        response_model=schemas.AnnotationTask,
    )
    async def delete_task(
        session: Session,
        annotation_task_uuid: UUID,
    ):
        """Remove a clip from an annotation project."""
        annotation_task = await api.annotation_tasks.get(
            session,
            annotation_task_uuid,
        )
        annotation_task = await api.annotation_tasks.delete(
            session,
            annotation_task,
        )
        await session.commit()
        return annotation_task

    @annotation_tasks_router.get(
        "/detail/",
        response_model=schemas.AnnotationTask,
    )
    async def get_task(
        session: Session,
        annotation_task_uuid: UUID,
        annotation_project_uuid: UUID | None = None,
    ):
        """Get an annotation task.

        When `annotation_project_uuid` is given, the task must belong to that
        project, otherwise the response is 404.
        """
        if annotation_project_uuid is None:
            return await api.annotation_tasks.get(
                session, annotation_task_uuid
            )
        annotation_project = await api.annotation_projects.get(
            session, annotation_project_uuid
        )
        return await api.annotation_projects.get_task(
            session, annotation_project, annotation_task_uuid
        )

    @annotation_tasks_router.get(
        "/detail/clip_annotation/",
        response_model=TaskClipAnnotation,
    )
    async def get_task_annotations(
        session: Session,
        annotation_task_uuid: UUID,
    ) -> TaskClipAnnotation:
        """Get a task's clip annotation and recording locator."""
        annotation_task = await api.annotation_tasks.get(
            session,
            annotation_task_uuid,
        )

        annotation = await api.annotation_tasks.get_clip_annotation(
            session, annotation_task
        )
        recording_id = annotation.clip.recording.id
        locators = await api.datasets.get_recording_locators(
            session, [recording_id]
        )
        return TaskClipAnnotation.model_validate(
            {
                **vars(annotation),
                "recording_path": locators.get(recording_id),
            }
        )

    @annotation_tasks_router.post(
        "/detail/badges/",
        response_model=schemas.AnnotationTask,
    )
    async def add_annotation_status_badge(
        session: Session,
        annotation_task_uuid: UUID,
        state: AnnotationState,
        user: Annotated[schemas.SimpleUser, Depends(active_user)],
    ):
        """Add a badge to an annotation task."""
        annotation_task = await api.annotation_tasks.get(
            session,
            annotation_task_uuid,
        )
        updated = await api.annotation_tasks.add_status_badge(
            session,
            annotation_task,
            state,
            user,
        )
        await session.commit()
        return updated

    @annotation_tasks_router.delete(
        "/detail/badges/",
        response_model=schemas.AnnotationTask,
    )
    async def remove_annotation_status_badge(
        session: Session,
        annotation_task_uuid: UUID,
        state: AnnotationState,
    ):
        """Remove a badge from an annotation task."""
        annotation_task = await api.annotation_tasks.get(
            session,
            annotation_task_uuid,
        )
        updated = await api.annotation_tasks.remove_status_badge(
            session,
            annotation_task,
            state,
        )
        await session.commit()
        return updated

    return annotation_tasks_router
