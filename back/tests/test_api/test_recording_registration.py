"""Dataset-scoped locator registration and audio readback."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, exceptions, models, schemas
from whombat.core.metadata import hash_stream
from whombat.core.storages.exceptions import (
    InvalidLocatorError,
    RecordingNotFoundError,
)


async def test_register_and_read_recording_from_dataset_storage(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    file = random_wav_factory(path=dataset_dir / "sample.wav")

    recording = await api.datasets.register_recording(
        session, dataset, str(file)
    )

    assert recording.path is None
    persisted, storage = await api.recordings.resolve_recording_storage(
        session, recording.uuid, dataset.uuid
    )
    assert persisted.path == Path("sample.wav")
    with storage.open_recording(persisted.path.as_posix()) as reader:
        assert hash_stream(reader) == recording.hash


async def test_recording_api_can_create_from_dataset_locator(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    random_wav_factory(path=dataset_dir / "recording.wav")

    recording = await api.recordings.create_from_locator(
        session, dataset, "recording.wav"
    )

    assert recording.path is None
    binding, _ = await api.recordings.resolve_recording_storage(
        session, recording.uuid, dataset.uuid
    )
    assert binding.path == Path("recording.wav")


async def test_same_audio_in_two_datasets_shares_global_recording(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    tmp_path: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    first = random_wav_factory(path=dataset_dir / "first.wav")
    second_root = tmp_path / "second-dataset"
    second_root.mkdir()
    shutil.copy(first, second_root / "second.wav")
    other = await api.datasets.create(
        session,
        name="second",
        description="second",
        storage=schemas.DatasetStorageCreate(
            storage_type="local",
            config=schemas.LocalDatasetStorageConfigCreate(
                base_dir=second_root
            ),
        ),
    )

    first_recording = await api.datasets.register_recording(
        session, dataset, "first.wav"
    )
    second_recording = await api.datasets.register_recording(
        session, other, "second.wav"
    )

    assert first_recording.id == second_recording.id
    first_binding, _ = await api.recordings.resolve_recording_storage(
        session, first_recording.uuid, dataset.uuid
    )
    second_binding, _ = await api.recordings.resolve_recording_storage(
        session, second_recording.uuid, other.uuid
    )
    assert first_binding.path == Path("first.wav")
    assert second_binding.path == Path("second.wav")


async def test_registration_preserves_binding_on_retry(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    first = random_wav_factory(path=dataset_dir / "first.wav")
    shutil.copy(first, dataset_dir / "copy.wav")

    recording = await api.datasets.register_recording(
        session, dataset, "first.wav"
    )
    repeated = await api.datasets.register_recording(
        session, dataset, "first.wav"
    )
    assert repeated.id == recording.id

    with pytest.raises(exceptions.DuplicateObjectError):
        await api.datasets.register_recording(session, dataset, "copy.wav")


async def test_scan_reports_first_binding_retries_duplicates_and_failures(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    first = random_wav_factory(path=dataset_dir / "b.wav")
    shutil.copy(first, dataset_dir / "a.wav")
    (dataset_dir / "bad.wav").write_bytes(b"invalid audio")

    initial = await api.datasets.scan_and_register_recordings(session, dataset)
    assert initial.counts == schemas.RegistrationCounts(1, 0, 1, 1)
    assert initial.registered[0].locator == "a.wav"
    assert initial.duplicates[0].locator == "b.wav"
    assert initial.duplicates[0].retained_locator == "a.wav"
    assert initial.duplicates[0].recording == initial.registered[0].recording
    assert initial.failures[0].locator == "bad.wav"
    assert initial.failures[0].code == "unreadable_audio"

    retry = await api.datasets.scan_and_register_recordings(session, dataset)
    assert retry.counts == schemas.RegistrationCounts(0, 1, 1, 1)
    assert retry.already_bound[0].locator == "a.wav"
    assert retry.duplicates[0].retained_locator == "a.wav"


async def test_batch_reports_invalid_locator_and_keeps_other_bindings(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    random_wav_factory(path=dataset_dir / "good.wav")
    report = await api.datasets.register_recordings(
        session, dataset, ["../outside.wav", "good.wav", "missing.wav"]
    )
    assert report.counts == schemas.RegistrationCounts(1, 0, 0, 2)
    assert {item.code for item in report.failures} == {
        "invalid_locator",
        "recording_not_found",
    }
    binding, _ = await api.recordings.resolve_recording_storage(
        session, report.registered[0].recording.uuid, dataset.uuid
    )
    assert binding.path == Path("good.wav")


async def test_batch_failures_keep_input_order_after_validation_and_scan(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    (dataset_dir / "bad.wav").write_bytes(b"not audio")
    random_wav_factory(path=dataset_dir / "good.wav")

    report = await api.datasets.register_recordings(
        session,
        dataset,
        ["missing.wav", "../outside.wav", "bad.wav", "good.wav"],
    )

    assert [item.locator for item in report.failures] == [
        "missing.wav",
        "../outside.wav",
        "bad.wav",
    ]
    assert [item.code for item in report.failures] == [
        "recording_not_found",
        "invalid_locator",
        "unreadable_audio",
    ]
    assert [item.locator for item in report.registered] == ["good.wav"]


async def test_failed_database_registration_rolls_back_only_its_locator(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    random_wav_factory(path=dataset_dir / "good.wav")
    bad_file = random_wav_factory(path=dataset_dir / "bad.wav")
    with bad_file.open("rb") as reader:
        bad_hash = hash_stream(reader)

    persist = api.recordings._persist_metadata

    async def fail_after_persist(
        session: AsyncSession, data: schemas.RecordingCreate
    ) -> schemas.Recording:
        recording = await persist(session, data)
        if data.hash == bad_hash:
            raise exceptions.DataIntegrityError("failed after metadata insert")
        return recording

    monkeypatch.setattr(
        api.recordings, "_persist_metadata", fail_after_persist
    )
    report = await api.datasets.register_recordings(
        session, dataset, ["good.wav", "bad.wav"]
    )

    assert report.counts == schemas.RegistrationCounts(1, 0, 0, 1)
    assert report.failures[0].code == "data_integrity"
    assert (
        await session.scalar(
            select(models.Recording.id).where(
                models.Recording.hash == bad_hash
            )
        )
        is None
    )
    assert (
        await session.get(
            models.DatasetRecording,
            (dataset.id, report.registered[0].recording.id),
        )
        is not None
    )


async def test_batch_registration_stays_in_caller_transaction(
    session: AsyncSession,
    dataset: schemas.Dataset,
    dataset_dir: Path,
    random_wav_factory: Callable[..., Path],
) -> None:
    random_wav_factory(path=dataset_dir / "sample.wav")
    report = await api.datasets.register_recordings(
        session, dataset, ["sample.wav"]
    )
    recording_id = report.registered[0].recording.id

    await session.rollback()

    assert await session.get(models.Recording, recording_id) is None


async def test_registration_reports_unavailable_and_unsafe_locators(
    session: AsyncSession, dataset: schemas.Dataset
) -> None:
    with pytest.raises(RecordingNotFoundError):
        await api.datasets.register_recording(session, dataset, "missing.wav")
    with pytest.raises(InvalidLocatorError):
        await api.datasets.register_recording(
            session, dataset, "../outside.wav"
        )
