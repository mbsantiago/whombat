"""REST API routes for annotation projects."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import Response
from soundevent.io.aoef import to_aeof

from whombat import api, schemas
from whombat.api.io import aoef
from whombat.api.io.aoef.annotation_projects import AnnotationProjectImport
from whombat.filters.annotation_projects import AnnotationProjectFilter
from whombat.routes.dependencies import Session, WhombatSettings
from whombat.routes.dependencies.auth import get_current_user_dependency
from whombat.routes.types import Limit, Offset

__all__ = [
    "get_annotation_projects_router",
]

logger = logging.getLogger(__name__)


def _log_import(result: AnnotationProjectImport) -> None:
    """Report pinned sources and omitted recordings of an import."""
    sources = result.sources
    logger.info(
        "Annotation project %s import pinned %d recording sources and "
        "reused %d",
        result.project.uuid,
        len(sources.pinned),
        len(sources.reused),
    )
    if not result.omitted_recordings:
        return

    logger.warning(
        "Annotation project %s import omitted %d recordings without a "
        "dataset binding",
        result.project.uuid,
        len(result.omitted_recordings),
    )
    for uuid in result.omitted_recordings:
        logger.info("Omitted recording %s from the import", uuid)


def get_annotation_projects_router(settings: WhombatSettings) -> APIRouter:
    """Get the API router for annotation projects."""
    active_user = get_current_user_dependency(settings)

    annotation_projects_router = APIRouter()

    @annotation_projects_router.get(
        "/",
        response_model=schemas.Page[schemas.AnnotationProject],
    )
    async def get_annotation_projects(
        session: Session,
        filter: Annotated[
            AnnotationProjectFilter, Depends(AnnotationProjectFilter)  # type: ignore
        ],
        limit: Limit = 10,
        offset: Offset = 0,
    ):
        """Get a page of annotation projects."""
        projects, total = await api.annotation_projects.get_many(
            session,
            limit=limit,
            offset=offset,
            filters=[filter],
        )
        return schemas.Page(
            items=projects,
            total=total,
            limit=limit,
            offset=offset,
        )

    @annotation_projects_router.post(
        "/",
        response_model=schemas.AnnotationProject,
    )
    async def create_annotation_project(
        session: Session,
        data: schemas.AnnotationProjectCreate,
    ):
        """Create an annotation project."""
        annotation_project = await api.annotation_projects.create(
            session,
            name=data.name,
            description=data.description,
            annotation_instructions=data.annotation_instructions,
        )
        await session.commit()
        return annotation_project

    @annotation_projects_router.get(
        "/detail/",
        response_model=schemas.AnnotationProject,
    )
    async def get_annotation_project(
        session: Session,
        annotation_project_uuid: UUID,
    ):
        """Get an annotation project."""
        return await api.annotation_projects.get(
            session, annotation_project_uuid
        )

    @annotation_projects_router.patch(
        "/detail/",
        response_model=schemas.AnnotationProject,
    )
    async def update_annotation_project(
        session: Session,
        annotation_project_uuid: UUID,
        data: schemas.AnnotationProjectUpdate,
    ):
        """Update an annotation project."""
        annotation_project = await api.annotation_projects.get(
            session,
            annotation_project_uuid,
        )
        annotation_project = await api.annotation_projects.update(
            session,
            annotation_project,
            data,
        )
        await session.commit()
        return annotation_project

    @annotation_projects_router.delete(
        "/detail/",
        response_model=schemas.AnnotationProject,
    )
    async def delete_annotation_project(
        session: Session,
        annotation_project_uuid: UUID,
    ):
        """Delete an annotation project."""
        annotation_project = await api.annotation_projects.get(
            session,
            annotation_project_uuid,
        )
        project = await api.annotation_projects.delete(
            session, annotation_project
        )
        await session.commit()
        return project

    @annotation_projects_router.post(
        "/detail/tags/",
        response_model=schemas.AnnotationProject,
    )
    async def add_tag_to_annotation_project(
        session: Session,
        annotation_project_uuid: UUID,
        key: str,
        value: str,
    ):
        """Add a tag to an annotation project."""
        annotation_project = await api.annotation_projects.get(
            session,
            annotation_project_uuid,
        )
        tag = await api.tags.get(session, (key, value))
        project = await api.annotation_projects.add_tag(
            session,
            annotation_project,
            tag,
        )
        await session.commit()
        return project

    @annotation_projects_router.delete(
        "/detail/tags/",
        response_model=schemas.AnnotationProject,
    )
    async def remove_tag_from_annotation_project(
        session: Session,
        annotation_project_uuid: UUID,
        key: str,
        value: str,
    ):
        """Remove a tag from an annotation project."""
        annotation_project = await api.annotation_projects.get(
            session,
            annotation_project_uuid,
        )
        tag = await api.tags.get(session, (key, value))
        project = await api.annotation_projects.remove_tag(
            session,
            annotation_project,
            tag,
        )
        await session.commit()
        return project

    @annotation_projects_router.get(
        "/detail/download/",
        response_model=schemas.Page[schemas.Recording],
    )
    async def download_annotation_project(
        session: Session,
        annotation_project_uuid: UUID,
    ):
        """Export an annotation project using its pinned recording sources."""
        whombat_project = await api.annotation_projects.get(
            session,
            annotation_project_uuid,
        )

        project = await api.annotation_projects.to_soundevent(
            session, whombat_project
        )
        obj = to_aeof(project)
        filename = f"{project.name}_{obj.created_on.isoformat()}.json"
        return Response(
            obj.model_dump_json(),
            media_type="application/json",
            status_code=200,
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            },
        )

    @annotation_projects_router.post(
        "/import/",
        response_model=schemas.AnnotationProject,
    )
    async def import_annotation_project(
        session: Session,
        annotation_project: UploadFile,
        user: Annotated[schemas.SimpleUser, Depends(active_user)],
        dataset_uuid: UUID | None = None,
    ):
        """Import an annotation project."""
        dataset = (
            await api.datasets.get(session, dataset_uuid)
            if dataset_uuid is not None
            else None
        )
        result = await aoef.import_annotation_project(
            session,
            annotation_project.file,
            imported_by=user,
            dataset=dataset,
        )
        await session.commit()
        _log_import(result)
        db_project = result.project
        await session.refresh(db_project)
        return schemas.AnnotationProject.model_validate(db_project)

    return annotation_projects_router
