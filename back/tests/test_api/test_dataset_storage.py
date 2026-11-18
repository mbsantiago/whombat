"""Dataset storage configuration through the Python API."""

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, models, schemas
from whombat.core.storages import (
    LocalDatasetStorageConfig,
    LocalFilesystemStorage,
)
from whombat.core.storages.exceptions import StorageConfigurationError


async def test_get_storage_loads_persisted_config(
    session: AsyncSession, dataset: schemas.Dataset, dataset_dir: Path
) -> None:
    storage = await api.datasets.get_storage(session, dataset)

    assert isinstance(storage, LocalFilesystemStorage)
    assert storage.config.base_dir == dataset_dir


async def test_update_storage_config_can_be_rolled_back(
    session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
) -> None:
    root = tmp_path / "replacement"
    root.mkdir()

    storage = await api.datasets.update_storage_config(
        session, dataset, LocalDatasetStorageConfig(base_dir=root)
    )

    assert isinstance(storage, LocalFilesystemStorage)
    assert storage.config.base_dir == root
    assert session.in_transaction()
    persisted = await api.datasets.get_storage(session, dataset)
    assert isinstance(persisted, LocalFilesystemStorage)
    assert persisted.config.base_dir == root

    await session.rollback()

    restored = await api.datasets.get_storage(session, dataset)
    assert isinstance(restored, LocalFilesystemStorage)
    assert dataset.storage is not None
    assert restored.config == dataset.storage.config


async def test_update_storage_config_accepts_versioned_mapping(
    session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
) -> None:
    root = tmp_path / "mapping-root"
    storage = await api.datasets.update_storage_config(
        session,
        dataset,
        {
            "storage_type": "local",
            "schema_version": 1,
            "base_dir": str(root),
        },
    )

    assert isinstance(storage, LocalFilesystemStorage)
    assert storage.config.base_dir == root
    assert (await api.datasets.get_storage(session, dataset)).config == (
        storage.config
    )


async def test_update_storage_config_preserves_recording_locator(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_recording: schemas.Recording,
    tmp_path: Path,
) -> None:
    query = select(models.DatasetRecording).where(
        models.DatasetRecording.dataset_id == dataset.id,
        models.DatasetRecording.recording_id == dataset_recording.id,
    )
    original = (await session.execute(query)).unique().scalar_one()
    locator = original.path

    await api.datasets.update_storage_config(
        session, dataset, LocalDatasetStorageConfig(base_dir=tmp_path)
    )

    binding = (await session.execute(query)).unique().scalar_one()
    assert binding.path == locator
    assert binding.recording_id == dataset_recording.id
    recordings, total = await api.datasets.get_recordings(session, dataset)
    assert total == 1
    assert len(recordings) == 1


@pytest.mark.parametrize(
    "invalid_config",
    [
        {"storage_type": "local", "schema_version": 2, "base_dir": "/tmp"},
        {
            "storage_type": "non-existing",
            "schema_version": 1,
            "base_dir": "/tmp",
        },
        {"storage_type": "local", "schema_version": 1, "base_dir": "relative"},
    ],
)
async def test_update_storage_config_rejects_invalid_replacement(
    session: AsyncSession,
    dataset: schemas.Dataset,
    invalid_config: dict[str, object],
) -> None:
    row = await session.get(models.DatasetStorage, dataset.id)
    assert row is not None
    original_type, original_config = row.storage_type, row.config.copy()

    with pytest.raises(StorageConfigurationError):
        await api.datasets.update_storage_config(
            session, dataset, invalid_config
        )

    await session.refresh(row)
    assert row.storage_type == original_type
    assert row.config == original_config


async def test_update_storage_config_revalidates_model_input(
    session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
) -> None:
    unchecked = LocalDatasetStorageConfig.model_construct(
        base_dir=tmp_path, schema_version=2
    )
    row = await session.get(models.DatasetStorage, dataset.id)
    assert row is not None
    original = row.config.copy()

    with pytest.raises(StorageConfigurationError):
        await api.datasets.update_storage_config(session, dataset, unchecked)

    assert row.config == original


async def test_update_storage_config_accepts_temporarily_unavailable_root(
    session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
) -> None:
    root = tmp_path / "unavailable"

    storage = await api.datasets.update_storage_config(
        session, dataset, LocalDatasetStorageConfig(base_dir=root)
    )

    assert isinstance(storage, LocalFilesystemStorage)
    assert storage.config.base_dir == root
    assert not storage.check_status().healthy
    persisted = await api.datasets.get_storage(session, dataset)
    assert isinstance(persisted, LocalFilesystemStorage)
    assert persisted.config.base_dir == root


async def test_mismatched_storage_type_can_be_repaired(
    session: AsyncSession, dataset: schemas.Dataset, tmp_path: Path
) -> None:
    row = await session.get(models.DatasetStorage, dataset.id)
    assert row is not None
    row.storage_type = "non-existing"
    await session.flush()

    with pytest.raises(StorageConfigurationError):
        await api.datasets.get_storage(session, dataset)

    replacement = LocalDatasetStorageConfig(base_dir=tmp_path)
    repaired = await api.datasets.update_storage_config(
        session, dataset, replacement
    )
    assert isinstance(repaired, LocalFilesystemStorage)
    assert row.storage_type == "local"
    assert row.config == replacement.model_dump(mode="json")
    assert (await api.datasets.get_storage(session, dataset)).config == (
        replacement
    )


async def test_deleting_dataset_removes_storage(
    session: AsyncSession, dataset: schemas.Dataset
) -> None:
    await api.datasets.delete(session, dataset)

    with pytest.raises(exceptions.NotFoundError):
        await api.datasets.get_storage(session, dataset)


async def test_get_storage_reports_missing_config(
    session: AsyncSession, dataset: schemas.Dataset
) -> None:
    row = await session.get(models.DatasetStorage, dataset.id)
    assert row is not None
    await session.delete(row)
    await session.flush()

    with pytest.raises(exceptions.NotFoundError):
        await api.datasets.get_storage(session, dataset)
