"""Tests for duplicate-aware database creation."""

from collections import Counter
from hashlib import sha256
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import event, select, tuple_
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
            "failed": 2,
        }
        failures = [item for item in outcomes if item.status == "failed"]
        assert {item.key for item in failures} == {conflict["hash"]}
        assert failures[0].error is not None
        assert failures[1].error is failures[0].error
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

    async def test_bulk_insert_uses_batched_statements(
        self, session: AsyncSession
    ) -> None:
        inserts = 0

        def count_inserts(
            _conn, _cursor, statement, _parameters, _context, _many
        ):
            nonlocal inserts
            if statement.startswith("INSERT INTO recording"):
                inserts += 1

        engine = session.get_bind()
        event.listen(engine, "before_cursor_execute", count_inserts)
        try:
            outcomes = await create_recordings(
                session,
                [recording_values(str(index)) for index in range(1005)],
            )
        finally:
            event.remove(engine, "before_cursor_execute", count_inserts)

        assert len(outcomes) == 1005
        assert all(item.status == "created" for item in outcomes)
        assert inserts == 2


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
