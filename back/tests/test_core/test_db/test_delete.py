"""Tests for caller-owned database deletion."""

import pytest
from sqlalchemy import text, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import models, schemas
from whombat.core.db import exceptions as db_exceptions
from whombat.core.db.delete import delete_object


class TestDeleteObject:
    async def test_delete_can_be_rolled_back(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        key = (dataset.id, dataset_recording.id)
        condition = (
            tuple_(
                models.DatasetRecording.dataset_id,
                models.DatasetRecording.recording_id,
            )
            == key
        )

        assert await delete_object(session, models.DatasetRecording, condition)
        assert not await delete_object(
            session, models.DatasetRecording, condition
        )
        assert await session.get(models.DatasetRecording, key) is None

        await session.rollback()
        assert await session.get(models.DatasetRecording, key) is not None

    async def test_delete_failure_keeps_caller_transaction(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        key = (dataset.id, dataset_recording.id)
        await session.execute(
            text(
                "CREATE TRIGGER reject_binding_delete BEFORE DELETE ON dataset_recording "
                "BEGIN SELECT RAISE(ABORT, 'injected delete failure'); END"
            )
        )

        with pytest.raises(db_exceptions.DataIntegrityError):
            await delete_object(
                session,
                models.DatasetRecording,
                tuple_(
                    models.DatasetRecording.dataset_id,
                    models.DatasetRecording.recording_id,
                )
                == key,
            )

        assert await session.get(models.DatasetRecording, key) is not None
