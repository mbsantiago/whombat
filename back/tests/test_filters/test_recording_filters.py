"""Test suite for recording filters."""

import datetime
import random
from hashlib import sha256

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.core.metadata import recording_uuid_from_hash
from whombat.filters import recordings as recording_filters


@pytest.fixture
async def create_test_recording(session: AsyncSession):
    """Create a recording for testing."""

    async def factory(
        duration: float = 0.1,
        samplerate: int = 8_000,
        channels: int = 1,
        hash: str | None = None,
        **kwargs,
    ) -> schemas.Recording:
        if hash is None:
            hash = "sha256:" + sha256(random.randbytes(16)).hexdigest()

        return await api.recordings.create(
            session,
            data=schemas.RecordingCreate(
                hash=hash,
                uuid=recording_uuid_from_hash(hash),
                duration=duration,
                samplerate=samplerate,
                channels=channels,
                **kwargs,
            ),
        )

    return factory


async def test_duration_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the duration filter."""
    # Arrange
    recording_list = [
        await create_test_recording(duration=0.1),
        await create_test_recording(duration=0.2),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.DurationFilter(ge=0.15)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.DurationFilter(le=0.15)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[0].hash


async def test_samplerate_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the samplerate filter."""
    # Arrange
    recording_list = [
        await create_test_recording(samplerate=8_000),
        await create_test_recording(samplerate=12_000),
        await create_test_recording(samplerate=16_000),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.SamplerateFilter(ge=12_000)],
    )

    # Assert
    assert len(results) == 2
    assert results[0].hash == recording_list[2].hash
    assert results[1].hash == recording_list[1].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.SamplerateFilter(le=12_000)],
    )

    # Assert
    assert len(results) == 2
    assert results[0].hash == recording_list[1].hash
    assert results[1].hash == recording_list[0].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.SamplerateFilter(eq=12_000)],
    )
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash


async def test_channels_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the channels filter."""
    # Arrange
    recording_list = [
        await create_test_recording(channels=1),
        await create_test_recording(channels=2),
        await create_test_recording(channels=3),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.ChannelsFilter(ge=2)],
    )

    # Assert
    assert len(results) == 2
    assert results[0].hash == recording_list[2].hash
    assert results[1].hash == recording_list[1].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.ChannelsFilter(le=2)],
    )

    # Assert
    assert len(results) == 2
    assert results[0].hash == recording_list[1].hash
    assert results[1].hash == recording_list[0].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.ChannelsFilter(eq=2)],
    )
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash


async def test_latitude_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the latitude filter."""
    # Arrange
    recording_list = [
        await create_test_recording(latitude=0.0),
        await create_test_recording(latitude=1.0),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.LatitudeFilter(gt=0.5)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.LatitudeFilter(lt=0.5)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[0].hash


async def test_longitude_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the longitude filter."""
    # Arrange
    recording_list = [
        await create_test_recording(longitude=0.0),
        await create_test_recording(longitude=1.0),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.LongitudeFilter(gt=0.5)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.LongitudeFilter(lt=0.5)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[0].hash


async def test_date_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the date filter."""
    # Arrange
    recording_list = [
        await create_test_recording(date=datetime.date(2020, 1, 1)),
        await create_test_recording(date=datetime.date(2020, 1, 2)),
        await create_test_recording(date=datetime.date(2020, 1, 3)),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[
            recording_filters.DateFilter(before=datetime.date(2020, 1, 2))
        ],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[0].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[
            recording_filters.DateFilter(after=datetime.date(2020, 1, 2))
        ],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[2].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.DateFilter(on=datetime.date(2020, 1, 2))],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash


async def test_time_filter(
    session: AsyncSession,
    create_test_recording,
):
    """Test the time filter."""
    # Arrange
    recording_list = [
        await create_test_recording(time=datetime.time(0, 0, 0)),
        await create_test_recording(time=datetime.time(0, 0, 2)),
    ]

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.TimeFilter(before=datetime.time(0, 0, 1))],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[0].hash

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.TimeFilter(after=datetime.time(0, 0, 1))],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash


async def test_tag_filter(
    session: AsyncSession,
    create_test_recording,
    tag: schemas.Tag,
):
    """Test the tag filter."""
    # Arrange
    recording_list = [
        await create_test_recording(),
        await create_test_recording(),
    ]
    await api.recordings.add_tag(session, recording_list[0], tag)

    # Act
    results, _ = await api.recordings.get_many(
        session,
        filters=[recording_filters.TagFilter(key=tag.key, value=tag.value)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[0].hash


async def test_issues_filter(
    session: AsyncSession,
    create_test_recording,
    user: schemas.SimpleUser,
):
    """Test the issues filter."""
    # Arrange
    recording_list = [
        await create_test_recording(),
        await create_test_recording(),
    ]

    note = await api.notes.create(
        session=session,
        message="Test",
        created_by=user,
        is_issue=True,
    )

    await api.recordings.add_note(
        session,
        recording_list[1],
        note,
    )

    # Act
    results, _ = await api.recordings.get_many(
        session=session,
        filters=[recording_filters.IssuesFilter(eq=True)],
    )

    # Assert
    assert len(results) == 1
    assert results[0].hash == recording_list[1].hash
