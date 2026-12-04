"""Tests for duplicate-aware database creation."""

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import models, schemas
from whombat.core.db.create import (
    create_objects_without_duplicates,
    get_or_create_object,
    get_or_create_objects,
)
from whombat.core.metadata import recording_uuid_from_hash


def recording_values(name: str) -> dict:
    recording_hash = f"sha256:{sha256(name.encode()).hexdigest()}"
    return {
        "hash": recording_hash,
        "uuid": recording_uuid_from_hash(recording_hash),
        "duration": 1.0,
        "samplerate": 8000,
        "channels": 1,
    }


async def create_recordings(session: AsyncSession, values: list[dict]):
    return await create_objects_without_duplicates(
        session,
        models.Recording,
        values,
        key=lambda value: value["hash"],
        key_column=models.Recording.hash,
    )


class TestCreateObjectsWithoutDuplicates:
    async def test_existing_row_and_repeat_are_reported(
        self, session: AsyncSession
    ) -> None:
        values = recording_values("existing")
        existing = models.Recording(**values)
        session.add(existing)
        await session.flush()

        outcomes = await create_recordings(session, [values, values])

        assert Counter(item.status for item in outcomes) == {
            "existing": 1,
            "duplicate": 1,
        }
        assert all(item.obj is existing for item in outcomes)

    async def test_outcomes_match_input_keys(
        self, session: AsyncSession
    ) -> None:
        old = recording_values("old")
        session.add(models.Recording(**old))
        await session.flush()
        new = recording_values("new")

        outcomes = await create_recordings(session, [old, new, old, new])

        assert Counter(item.status for item in outcomes) == {
            "existing": 1,
            "created": 1,
            "duplicate": 2,
        }
        assert all(item.values["hash"] == item.key for item in outcomes)
        assert all(
            item.obj is not None and item.obj.hash == item.key
            for item in outcomes
        )

    async def test_other_unique_constraint_fails_one_row(
        self, session: AsyncSession
    ) -> None:
        first = recording_values("first")
        conflict = {**recording_values("conflict"), "uuid": first["uuid"]}
        last = recording_values("last")

        outcomes = await create_recordings(
            session, [first, conflict, last, conflict]
        )

        assert Counter(item.status for item in outcomes) == {
            "created": 2,
            "failed": 1,
            "duplicate": 1,
        }
        failure = next(item for item in outcomes if item.status == "failed")
        duplicate = next(
            item for item in outcomes if item.status == "duplicate"
        )
        assert failure.key == duplicate.key == conflict["hash"]
        assert failure.error is not None
        assert duplicate.error is failure.error
        assert duplicate.obj is None
        last_id = await session.scalar(
            select(models.Recording.id).where(
                models.Recording.hash == last["hash"]
            )
        )
        assert last_id is not None

    async def test_composite_key_creation_and_lookup(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        recording = models.Recording(**recording_values("composite"))
        session.add(recording)
        await session.flush()
        value = {
            "dataset_id": dataset.id,
            "recording_id": recording.id,
            "path": "audio.wav",
        }
        key_column = tuple_(
            models.DatasetRecording.dataset_id,
            models.DatasetRecording.recording_id,
        )

        first = await create_objects_without_duplicates(
            session,
            models.DatasetRecording,
            [value],
            key=lambda item: (item["dataset_id"], item["recording_id"]),
            key_column=key_column,
        )
        repeated = await create_objects_without_duplicates(
            session,
            models.DatasetRecording,
            [value, value],
            key=lambda item: (item["dataset_id"], item["recording_id"]),
            key_column=key_column,
        )

        assert len(first) == 1 and first[0].status == "created"
        assert Counter(item.status for item in repeated) == {
            "existing": 1,
            "duplicate": 1,
        }
        existing = next(item for item in repeated if item.status == "existing")
        duplicate = next(
            item for item in repeated if item.status == "duplicate"
        )
        assert existing.obj is not None
        assert existing.obj.path == "audio.wav"
        assert duplicate.obj is existing.obj

        conflict = await get_or_create_object(
            session,
            models.DatasetRecording,
            {**value, "path": "other.wav"},
            (dataset.id, recording.id),
            key_column,
        )
        assert conflict.status == "existing", conflict.error
        assert conflict.obj is existing.obj

    async def test_large_batch_retains_successes_after_one_failure(
        self, session: AsyncSession
    ) -> None:
        values = [recording_values(str(index)) for index in range(1005)]
        conflict = {**values[500], "uuid": values[0]["uuid"]}
        values[500] = conflict

        outcomes = await create_recordings(session, values)

        assert len(outcomes) == len(values)
        assert Counter(item.status for item in outcomes) == {
            "created": 1004,
            "failed": 1,
        }
        failure = next(item for item in outcomes if item.status == "failed")
        assert failure.key == conflict["hash"]
        assert failure.error is not None
        last_id = await session.scalar(
            select(models.Recording.id).where(
                models.Recording.hash == values[-1]["hash"]
            )
        )
        assert last_id is not None


def insert_values(name: str) -> dict:
    return {
        **recording_values(name),
        "created_on": datetime.now(timezone.utc),
        "time_expansion": 1.0,
    }


class TestGetOrCreateObjects:
    async def test_matches_returned_objects_by_key(
        self, session: AsyncSession
    ) -> None:
        first = recording_values("first")
        second = recording_values("second")
        returned = Mock()
        returned.unique.return_value.all.return_value = [
            models.Recording(**second),
            models.Recording(**first),
        ]

        with patch.object(
            session, "scalars", new=AsyncMock(return_value=returned)
        ):
            outcomes = await get_or_create_objects(
                session,
                models.Recording,
                [first, second],
                key=lambda value: value["hash"],
                key_column=models.Recording.hash,
            )

        assert {item.key for item in outcomes} == {
            first["hash"],
            second["hash"],
        }
        assert all(
            item.obj is not None
            and item.key == item.obj.hash == item.values["hash"]
            for item in outcomes
        )

    async def test_reuses_existing_and_repeated_keys_in_one_batch(
        self, session: AsyncSession
    ) -> None:
        existing = recording_values("existing")
        session.add(models.Recording(**existing))
        await session.flush()
        created = insert_values("new")
        values = [created, insert_values("existing"), created]

        outcomes = await get_or_create_objects(
            session,
            models.Recording,
            values,
            key=lambda value: value["hash"],
            key_column=models.Recording.hash,
        )

        assert Counter(item.status for item in outcomes) == {
            "created": 1,
            "existing": 2,
        }
        assert len(outcomes) == len(values)
        assert all(
            item.obj is not None
            and item.key == item.obj.hash == item.values["hash"]
            for item in outcomes
        )

    async def test_handles_composite_key_conflicts_in_one_batch(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        first = models.Recording(**recording_values("first"))
        second = models.Recording(**recording_values("second"))
        session.add_all([first, second])
        await session.flush()
        session.add(
            models.DatasetRecording(
                dataset_id=dataset.id,
                recording_id=first.id,
                path="existing.wav",
            )
        )
        await session.flush()
        values = [
            {
                "dataset_id": dataset.id,
                "recording_id": first.id,
                "path": "other.wav",
                "created_on": datetime.now(timezone.utc),
            },
            {
                "dataset_id": dataset.id,
                "recording_id": second.id,
                "path": "new.wav",
                "created_on": datetime.now(timezone.utc),
            },
        ]

        outcomes = await get_or_create_objects(
            session,
            models.DatasetRecording,
            values,
            key=lambda value: (value["dataset_id"], value["recording_id"]),
            key_column=tuple_(
                models.DatasetRecording.dataset_id,
                models.DatasetRecording.recording_id,
            ),
        )

        assert {item.key: item.status for item in outcomes} == {
            (dataset.id, first.id): "existing",
            (dataset.id, second.id): "created",
        }
        assert {item.key: item.obj.path for item in outcomes if item.obj} == {
            (dataset.id, first.id): "existing.wav",
            (dataset.id, second.id): "new.wav",
        }
