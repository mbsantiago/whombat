"""API functions to interact with model runs."""

from typing import Sequence
from uuid import UUID

from soundevent import data
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api.clip_predictions import clip_predictions
from whombat.api.common import BaseAPI
from whombat.api.io.aoef.recordings import get_export_recording_paths
from whombat.core.db import exceptions as db_exceptions
from whombat.core.db.create import create_object
from whombat.filters.base import Filter
from whombat.filters.clip_predictions import ModelRunFilter


class ModelRunAPI(
    BaseAPI[
        UUID,
        models.ModelRun,
        schemas.ModelRun,
        schemas.ModelRunCreate,
        schemas.ModelRunUpdate,
    ]
):
    _model = models.ModelRun
    _schema = schemas.ModelRun

    async def create(
        self,
        session: AsyncSession,
        name: str,
        version: str,
        description: str | None = None,
        **kwargs,
    ) -> schemas.ModelRun:
        """Create a model run.

        Parameters
        ----------
        session
            SQLAlchemy AsyncSession.
        name
            The name of the model used to generate the predictions in this run.
        version
            The version of the model used to generate the predictions in this
            run.
        description
            A description of the model used to generate the predictions in this
            run.
        **kwargs
            Additional keyword arguments to use when creating the model run,
            (e.g. `uuid` or `created_on`.)

        Returns
        -------
        schemas.ModelRun
            Created model run.
        """
        return await self.create_from_data(
            session,
            schemas.ModelRunCreate(
                name=name,
                version=version,
                description=description,
            ),
            **kwargs,
        )

    async def get_clip_predictions(
        self,
        session: AsyncSession,
        obj: schemas.ModelRun,
        *,
        limit: int | None = 1000,
        offset: int = 0,
        filters: Sequence[Filter] | None = None,
        sort_by: str | None = None,
    ) -> tuple[Sequence[schemas.ClipPrediction], int]:
        return await clip_predictions.get_many(
            session,
            limit=limit,
            offset=offset,
            filters=[
                ModelRunFilter(eq=obj.uuid),
                *(filters or []),
            ],
            sort_by=sort_by,
        )

    async def add_clip_prediction(
        self,
        session: AsyncSession,
        obj: schemas.ModelRun,
        clip_prediction: schemas.ClipPrediction,
        raise_if_exists: bool = False,
    ) -> schemas.ModelRun:
        try:
            await create_object(
                session,
                models.ModelRunPrediction,
                model_run_id=obj.id,
                clip_prediction_id=clip_prediction.id,
            )
        except db_exceptions.DuplicateObjectError as err:
            if raise_if_exists:
                raise err
        return obj

    async def update_from_soundevent(
        self,
        session: AsyncSession,
        obj: schemas.ModelRun,
        data: data.ModelRun,
    ) -> schemas.ModelRun:
        for clip_prediction in data.clip_predictions:
            prediction = await clip_predictions.from_soundevent(
                session,
                clip_prediction,
            )
            obj = await self.add_clip_prediction(session, obj, prediction)
        return obj

    async def from_soundevent(
        self, session: AsyncSession, data: data.ModelRun
    ) -> schemas.ModelRun:
        try:
            model_run = await self.get(session, data.uuid)
        except exceptions.NotFoundError:
            model_run = await self.create(
                session,
                created_on=data.created_on,
                name=data.name or "",
                version=data.version or "",
                description=data.description,
                uuid=data.uuid,
            )
        return await self.update_from_soundevent(session, model_run, data)

    async def get_evaluation(
        self,
        session: AsyncSession,
        data: schemas.ModelRun,
        evaluation_set: schemas.EvaluationSet,
    ) -> schemas.Evaluation:
        stmt = (
            select(models.Evaluation)
            .join(
                models.ModelRunEvaluation,
                models.Evaluation.id
                == models.ModelRunEvaluation.evaluation_id,
            )
            .filter(
                models.ModelRunEvaluation.model_run_id == data.id,
                models.ModelRunEvaluation.evaluation_set_id
                == evaluation_set.id,
            )
        )
        result = await session.execute(stmt)
        obj = result.scalars().first()

        if obj is None:
            raise exceptions.NotFoundError(
                f"Model run {data.uuid} has no evaluation."
            )

        return schemas.Evaluation.model_validate(obj)

    async def to_soundevent(
        self,
        session: AsyncSession,
        obj: schemas.ModelRun,
        *,
        dataset: schemas.Dataset | None = None,
    ) -> data.ModelRun:
        """Convert a model run and its recording locators to soundevent.

        Parameters
        ----------
        session
            Database session.
        obj
            Model run to convert.
        dataset
            Dataset supplying the recording locators. Defaults to the local
            binding with the lowest dataset ID for each recording.

        Returns
        -------
        data.ModelRun
            The model run with portable recording paths.
        """
        predictions, _ = await self.get_clip_predictions(
            session, obj, limit=-1
        )
        paths = await get_export_recording_paths(
            session,
            {prediction.clip.recording.id for prediction in predictions},
            dataset,
        )

        return data.ModelRun(
            uuid=obj.uuid,
            created_on=obj.created_on,
            model=data.Model(
                info=data.ModelInfo(
                    name=obj.name,
                ),
                version=obj.version,
            ),
            name=obj.name,
            description=obj.description,
            clip_predictions=[
                await clip_predictions.to_soundevent(
                    session,
                    cp,
                    recording_path=paths[cp.clip.recording.id],
                )
                for cp in predictions
            ],
        )


model_runs = ModelRunAPI()
