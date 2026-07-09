"""Test suite to check database integrity."""

import inspect
from pathlib import Path

import pytest
import sqlalchemy
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from whombat import models


def check_all_tables_exist(session: Session):
    """Check that all tables exist."""
    engine = session.get_bind()
    for _, cls in inspect.getmembers(models, inspect.isclass):
        if not issubclass(cls, models.Base) or cls is models.Base:
            continue

        assert sqlalchemy.inspect(engine).has_table(cls.__tablename__)


async def test_can_create_all_models(session: AsyncSession):
    """Test that all models can be created."""
    await session.run_sync(check_all_tables_exist)


async def test_dataset_recording_is_unique_per_dataset_and_recording(
    session: AsyncSession,
):
    dataset = models.Dataset(
        name="dataset-a", description="desc", audio_dir=Path("dataset-a")
    )
    recording = models.Recording(
        hash="sha256:recording-a",
        path=Path("recording-a.wav"),
        duration=1.0,
        samplerate=44100,
        channels=1,
    )

    session.add_all([dataset, recording])
    await session.flush()

    session.add_all(
        [
            models.DatasetStorage(
                dataset_id=dataset.id,
                storage_type="local",
                config={"base_path": "dataset-a"},
            ),
            models.DatasetRecording(
                dataset_id=dataset.id,
                recording_id=recording.id,
                path=Path("recording-a.wav"),
            ),
        ]
    )
    await session.commit()

    session.add(
        models.DatasetRecording(
            dataset_id=dataset.id,
            recording_id=recording.id,
            path=Path("duplicate.wav"),
        )
    )

    with pytest.raises(IntegrityError):
        await session.commit()
