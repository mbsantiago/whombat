"""REST API routes for model runs."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, UploadFile

from whombat import api, schemas
from whombat.api.io import aoef
from whombat.filters.model_runs import ModelRunFilter
from whombat.routes.dependencies import Session, WhombatSettings
from whombat.routes.dependencies.auth import get_current_user_dependency
from whombat.routes.types import Limit, Offset

__all__ = [
    "get_model_runs_router",
]


def get_model_runs_router(settings: WhombatSettings) -> APIRouter:
    active_user = get_current_user_dependency(settings)

    model_runs_router = APIRouter()

    @model_runs_router.get("/", response_model=schemas.Page[schemas.ModelRun])
    async def get_model_runs(
        session: Session,
        filter: Annotated[
            ModelRunFilter,  # type: ignore
            Depends(ModelRunFilter),
        ],
        limit: Limit = 100,
        offset: Offset = 0,
    ) -> schemas.Page[schemas.ModelRun]:
        """Get list of model runs."""
        model_runs, total = await api.model_runs.get_many(
            session,
            limit=limit,
            offset=offset,
            filters=[filter],
        )
        return schemas.Page(
            items=model_runs,
            total=total,
            offset=offset,
            limit=limit,
        )

    @model_runs_router.get("/detail/", response_model=schemas.ModelRun)
    async def get_model_run(
        session: Session,
        model_run_uuid: UUID,
    ) -> schemas.ModelRun:
        """Get model run."""
        return await api.model_runs.get(session, model_run_uuid)

    @model_runs_router.get(
        "/detail/evaluation/", response_model=schemas.Evaluation
    )
    async def get_model_run_evaluation(
        session: Session,
        model_run_uuid: UUID,
        evaluation_set_uuid: UUID,
    ) -> schemas.Evaluation:
        """Get the evaluation of the model run in the evaluation set."""
        model_run = await api.model_runs.get(session, model_run_uuid)
        evaluation_set = await api.evaluation_sets.get(
            session,
            evaluation_set_uuid,
        )
        return await api.model_runs.get_evaluation(
            session,
            model_run,
            evaluation_set,
        )

    @model_runs_router.patch("/detail/", response_model=schemas.ModelRun)
    async def update_model_run(
        session: Session,
        model_run_uuid: UUID,
        data: schemas.ModelRunUpdate,
    ) -> schemas.ModelRun:
        """Update model run."""
        model_run = await api.model_runs.get(session, model_run_uuid)
        model_run = await api.model_runs.update(
            session,
            model_run,
            data,
        )
        await session.commit()
        return model_run

    @model_runs_router.post(
        "/detail/evaluate/", response_model=schemas.Evaluation
    )
    async def evaluate_model_run(
        session: Session,
        model_run_uuid: UUID,
        evaluation_set_uuid: UUID,
        user: Annotated[schemas.SimpleUser, Depends(active_user)],
    ) -> schemas.Evaluation:
        model_run = await api.model_runs.get(session, model_run_uuid)
        evaluation_set = await api.evaluation_sets.get(
            session, evaluation_set_uuid
        )
        evaluation = await api.evaluations.evaluate_model_run(
            session,
            model_run,
            evaluation_set,
            user=user,
        )
        await session.commit()
        return evaluation

    @model_runs_router.delete("/detail/", response_model=schemas.ModelRun)
    async def delete_model_run(
        session: Session,
        model_run_uuid: UUID,
    ) -> schemas.ModelRun:
        """Delete model run."""
        model_run = await api.model_runs.get(session, model_run_uuid)
        await api.model_runs.delete(session, model_run)
        await session.commit()
        return model_run

    @model_runs_router.post("/import/", response_model=schemas.ModelRun)
    async def import_model_run(
        session: Session,
        model_run: UploadFile,
        evaluation_set_uuid: Annotated[UUID, Body()],
        dataset_uuid: UUID | None = None,
    ) -> schemas.ModelRun:
        """Import model run."""
        evaluation_set = await api.evaluation_sets.get(
            session,
            evaluation_set_uuid,
        )

        dataset = (
            await api.datasets.get(session, dataset_uuid)
            if dataset_uuid is not None
            else None
        )
        db_model_run = await aoef.import_model_run(
            session, model_run.file, dataset=dataset
        )
        data = schemas.ModelRun.model_validate(db_model_run)

        await api.evaluation_sets.add_model_run(
            session,
            evaluation_set,
            data,
        )
        await session.commit()
        return data

    return model_runs_router
