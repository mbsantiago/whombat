"""Python API for interacting with Tasks."""

import random
from pathlib import Path
from typing import Sequence
from uuid import UUID

from soundevent import data
from sqlalchemy import BigInteger, and_, cast, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlalchemy.sql import ColumnExpressionArgument
from sqlalchemy.sql.expression import ColumnElement

from whombat import exceptions, models, schemas
from whombat.api.clip_annotations import clip_annotations
from whombat.api.clips import clips
from whombat.api.common import BaseAPI
from whombat.api.users import users
from whombat.core.db import exceptions as db_exceptions
from whombat.core.db.create import create_object
from whombat.core.db.delete import delete_existing_object
from whombat.core.db.getters import get_objects
from whombat.filters.base import Filter

__all__ = [
    "AnnotationTaskAPI",
    "annotation_tasks",
]


class AnnotationTaskFilter(Filter):
    eq: int

    def filter(self, query):
        return query.join(
            models.AnnotationTask,
            models.Clip.id == models.AnnotationTask.clip_id,
        ).filter(models.AnnotationTask.annotation_project_id == self.eq)


RANDOM_PRIME = 2_147_483_647
"""Prime modulus of the hash that orders tasks randomly."""


def get_task_sort_expressions(
    sort_by: str,
    seed: int = 0,
) -> list[ColumnExpressionArgument]:
    """Build the sort expressions for a task sort key.

    Parameters
    ----------
    sort_by
        One of `created_on`, `completed_on`, `recording_date` or `random`. A
        leading "-" sorts in descending order, except for `random`.
    seed
        Seed of the `random` order. The same seed always orders the same
        tasks the same way.

    Returns
    -------
    list[ColumnExpressionArgument]
        Expressions to sort by in turn. The task id is always last, so the
        order is stable between requests.
    """
    descending = sort_by.startswith("-")
    key = sort_by.removeprefix("-")

    def direct(expression: ColumnElement) -> ColumnElement:
        # Tasks without a value always go last, whatever the direction.
        if descending:
            return expression.desc().nulls_last()
        return expression.asc().nulls_last()

    if key == "random":
        generator = random.Random(seed)
        multiplier = generator.randrange(1, RANDOM_PRIME)
        offset = generator.randrange(RANDOM_PRIME)
        # Squaring breaks the straight-line pattern of a plain linear hash.
        # The arithmetic needs 64 bits: with 32-bit integers, as in PostgreSQL,
        # the products overflow.
        task_id = cast(models.AnnotationTask.id, BigInteger)
        linear = (task_id * multiplier + offset) % RANDOM_PRIME
        return [
            (linear * linear) % RANDOM_PRIME,
            models.AnnotationTask.id,
        ]

    # The subqueries below correlate only to the task. Otherwise a filter that
    # already joins the same tables in the outer query makes SQLAlchemy drop
    # them from the subquery, which then has nothing to select from.
    if key == "completed_on":
        completed_on = (
            select(func.max(models.AnnotationStatusBadge.created_on))
            .where(
                models.AnnotationStatusBadge.annotation_task_id
                == models.AnnotationTask.id,
                models.AnnotationStatusBadge.state
                == data.AnnotationState.completed,
            )
            .correlate(models.AnnotationTask)
            .scalar_subquery()
        )
        return [direct(completed_on), models.AnnotationTask.id]

    if key == "recording_date":
        recording_date = (
            select(models.Recording.date)
            .where(
                models.Recording.id == models.Clip.recording_id,
                models.Clip.id == models.AnnotationTask.clip_id,
            )
            .correlate(models.AnnotationTask)
            .scalar_subquery()
        )
        recording_time = (
            select(models.Recording.time)
            .where(
                models.Recording.id == models.Clip.recording_id,
                models.Clip.id == models.AnnotationTask.clip_id,
            )
            .correlate(models.AnnotationTask)
            .scalar_subquery()
        )
        return [
            direct(recording_date),
            direct(recording_time),
            models.AnnotationTask.id,
        ]

    return [
        direct(getattr(models.AnnotationTask, key)),
        models.AnnotationTask.id,
    ]


class AnnotationTaskAPI(
    BaseAPI[
        UUID,
        models.AnnotationTask,
        schemas.AnnotationTask,
        schemas.AnnotationTaskCreate,
        schemas.AnnotationTaskUpdate,
    ]
):
    """API for tasks."""

    _model = models.AnnotationTask
    _schema = schemas.AnnotationTask

    async def get_many(
        self,
        session: AsyncSession,
        *,
        limit: int | None = 1000,
        offset: int | None = 0,
        filters: Sequence[Filter | ColumnExpressionArgument] | None = None,
        sort_by: ColumnExpressionArgument | str | None = "-created_on",
        seed: int = 0,
    ) -> tuple[Sequence[schemas.AnnotationTask], int]:
        """Get many tasks.

        Parameters
        ----------
        session : AsyncSession
            The database session.
        limit : int, optional
            The maximum number of tasks to return, by default 1000.
        offset : int, optional
            The offset to use, by default 0.
        filters : Sequence[Filter | ColumnExpressionArgument], optional
            Filters to apply.
        sort_by : str, optional
            The key to sort by, by default "-created_on". Besides the columns
            of a task it can be `completed_on`, `recording_date` (then time)
            or `random`. A leading "-" sorts in descending order. Tasks
            without a completion or recording date always go last.
        seed : int, optional
            Seed of the `random` order, so that the same seed always gives
            the same order.

        Returns
        -------
        tasks : Sequence[schemas.AnnotationTask]
            The tasks.
        count : int
            The number of tasks that match the filters, ignoring the limit
            and offset.
        """
        sort: (
            ColumnExpressionArgument
            | Sequence[ColumnExpressionArgument]
            | None
        )
        if isinstance(sort_by, str):
            sort = get_task_sort_expressions(sort_by, seed)
        else:
            sort = sort_by
        objs, count = await get_objects(
            session,
            self._model,
            limit=limit,
            offset=offset,
            filters=filters,
            sort_by=sort,
        )
        return [self._schema.model_validate(obj) for obj in objs], count

    async def get_clip_annotation(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationTask,
    ) -> schemas.ClipAnnotation:
        """Get clip annotations for a task.

        If the task does not have a clip annotation, one will be created.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Task for which to get the annotations.

        Returns
        -------
        list[schemas.Annotation]
            Annotations for the task.
        """
        stmt = (
            select(models.ClipAnnotation.uuid)
            .select_from(models.ClipAnnotation)
            .join(
                models.AnnotationTask,
                models.ClipAnnotation.id
                == models.AnnotationTask.clip_annotation_id,
            )
            .filter(models.AnnotationTask.id == obj.id)
        )
        results = await session.execute(stmt)
        uuid = results.scalars().first()

        if not uuid:
            return await self.create_clip_annotation(session, obj)

        return await clip_annotations.get(session, uuid)

    async def create(
        self,
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        clip: schemas.Clip,
        **kwargs,
    ) -> schemas.AnnotationTask:
        """Create a task.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        annotation_project
            Annotation project to which the task belongs.
        clip
            Clip to annotate.
        **kwargs
            Additional keyword arguments to pass to the creation
            (e.g. `uuid`).

        Returns
        -------
        schemas.AnnotationTask
            Created task.
        """
        return await self.create_from_data(
            session,
            annotation_project_id=annotation_project.id,
            clip_id=clip.id,
            **kwargs,
        )

    async def create_clip_annotation(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationTask,
    ) -> schemas.ClipAnnotation:
        """Create a clip annotation for a task."""
        stmt = (
            select(models.AnnotationTask)
            .where(models.AnnotationTask.id == obj.id)
            .options(
                joinedload(models.AnnotationTask.clip),
                joinedload(models.AnnotationTask.clip_annotation),
            )
        )
        result = await session.execute(stmt)
        task = result.scalars().first()

        if task is None:
            raise exceptions.NotFoundError(f"Task with ID {obj.id} not found")

        if task.clip_annotation:
            return await clip_annotations.get(
                session, task.clip_annotation.uuid
            )

        clip = await clips.get(session, task.clip.uuid)

        clip_annotation = await clip_annotations.create(
            session,
            clip=clip,
        )

        task.clip_annotation_id = clip_annotation.id
        await session.commit()
        return clip_annotation

    async def add_status_badge(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationTask,
        state: data.AnnotationState,
        user: schemas.SimpleUser | None = None,
    ) -> schemas.AnnotationTask:
        """Add a status badge to a task.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Task to add the status badge to.
        state
            State of the status badge.
        user
            User that owns the status badge.

        Returns
        -------
        schemas.AnnotationTask
            Task with the new status badge.
        """
        for b in obj.status_badges:
            if b.user == user and b.state == state:
                raise db_exceptions.DuplicateObjectError(
                    f"Status badge {b} already exists in task {obj.id}"
                )

        badge = await create_object(
            session,
            models.AnnotationStatusBadge,
            state=state,
            annotation_task_id=obj.id,
            user_id=user.id if user else None,
        )

        obj = obj.model_copy(
            update=dict(
                status_badges=[
                    *obj.status_badges,
                    schemas.AnnotationStatusBadge.model_validate(badge),
                ],
            )
        )
        self._update_cache(obj)
        return obj

    async def remove_status_badge(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationTask,
        state: data.AnnotationState,
    ) -> schemas.AnnotationTask:
        """Remove a status badge from a task.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        obj
            Task to remove the status badge from.
        state
            The state of the status badge to remove.

        Returns
        -------
        schemas.AnnotationTask
            Task with the status badge removed.
        """
        for b in obj.status_badges:
            if b.state == state:
                break
        else:
            raise exceptions.NotFoundError(
                f"Status badge with state {state} not found in task {obj.id}"
            )

        await delete_existing_object(
            session,
            models.AnnotationStatusBadge,
            and_(
                models.AnnotationStatusBadge.annotation_task_id == obj.id,
                models.AnnotationStatusBadge.state == b.state,
            ),
        )

        obj = obj.model_copy(
            update=dict(
                status_badges=[
                    b for b in obj.status_badges if (b.state != state)
                ],
            ),
            deep=True,
        )
        self._update_cache(obj)
        return obj

    async def from_soundevent(
        self,
        session: AsyncSession,
        data: data.AnnotationTask,
        annotation_project: schemas.AnnotationProject,
    ) -> schemas.AnnotationTask:
        """Get or create a task from a `soundevent` task.

        Parameters
        ----------
        session
            An async database session.
        data
            The `soundevent` task.
        annotation_project
            The annotation project to which the task belongs.

        Returns
        -------
        schemas.AnnotationTask
            The created task.
        """
        try:
            obj = await self.get(session, data.uuid)
        except exceptions.NotFoundError:
            obj = await self._create_from_soundevent(
                session,
                data,
                annotation_project,
            )

        return await self._update_from_soundevent(session, obj, data)

    async def get_clip(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationTask,
    ) -> schemas.Clip:
        """Get the clip of a task.

        Parameters
        ----------
        obj
            The task.

        Returns
        -------
        schemas.Clip
            The clip of the task.
        """
        return await clips.find(
            session,
            filters=[AnnotationTaskFilter(eq=obj.id)],
        )

    async def to_soundevent(
        self,
        session: AsyncSession,
        task: schemas.AnnotationTask,
        clip: schemas.Clip | None = None,
        *,
        recording_path: Path | None = None,
    ) -> data.AnnotationTask:
        """Convert a task to a `soundevent` task.

        Parameters
        ----------
        task
            The task to convert.

        Returns
        -------
        data.AnnotationTask
            The converted task.
        """
        if clip is None:
            clip = await self.get_clip(session, task)
        return data.AnnotationTask(
            uuid=task.uuid,
            clip=clips.to_soundevent(clip, recording_path=recording_path),
            status_badges=[
                data.StatusBadge(
                    owner=users.to_soundevent(sb.user) if sb.user else None,
                    state=sb.state,
                    created_on=sb.created_on,
                )
                for sb in task.status_badges
            ],
            created_on=task.created_on,
        )

    async def _update_from_soundevent(
        self,
        session: AsyncSession,
        obj: schemas.AnnotationTask,
        data: data.AnnotationTask,
    ) -> schemas.AnnotationTask:
        """Update a task from a `soundevent` task.

        Parameters
        ----------
        session
            An async database session.
        obj
            The task to update.
        data
            The `soundevent` task.

        Returns
        -------
        schemas.AnnotationTask
            The updated task.
        """
        current_status_badges = {
            (b.user.id if b.user else None, b.state) for b in obj.status_badges
        }
        for status_badge in data.status_badges:
            if (
                status_badge.owner.uuid if status_badge.owner else None,
                status_badge.state,
            ) in current_status_badges:
                continue

            user = None
            if status_badge.owner:
                user = await users.from_soundevent(session, status_badge.owner)

            obj = await self.add_status_badge(
                session,
                obj,
                state=status_badge.state,
                user=user,
            )

        return obj

    async def _create_from_soundevent(
        self,
        session: AsyncSession,
        data: data.AnnotationTask,
        annotation_project: schemas.AnnotationProject,
        clip: schemas.Clip | None = None,
    ) -> schemas.AnnotationTask:
        """Create a task from a `soundevent` task.

        Parameters
        ----------
        session
            An async database session.
        data
            The `soundevent` task.
        annotation_project_id
            The ID of the annotation project to which the task belongs.

        Returns
        -------
        schemas.AnnotationTask
            The created task.
        """
        if clip is None:
            clip = await clips.from_soundevent(session, data.clip)
        return await self.create(
            session,
            clip=clip,
            annotation_project=annotation_project,
            uuid=data.uuid,
            created_on=data.created_on,
        )

    def _key_fn(self, obj: dict):
        return (obj.get("annotation_project_id"), obj.get("clip_id"))

    def _get_key_column(self):
        return tuple_(
            models.AnnotationTask.annotation_project_id,
            models.AnnotationTask.clip_id,
        )


annotation_tasks = AnnotationTaskAPI()
