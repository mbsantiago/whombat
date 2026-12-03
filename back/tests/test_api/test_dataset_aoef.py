"""Dataset AOEF interchange through the Python API."""

import hashlib
import json
import shutil
from io import BytesIO
from pathlib import Path
from typing import Callable
from uuid import uuid4

import numpy as np
import pytest
import soundfile as sf
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.core.db import exceptions as db_exceptions
from whombat.core.storages import LocalDatasetStorageConfig


class TestExportDataset:
    async def test_exports_binding_when_local_root_is_offline(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        locator = await api.datasets.get_recording_locator(
            session, dataset, dataset_recording
        )
        dataset_dir.rename(dataset_dir.with_name("offline"))

        exported = await api.datasets.export_dataset(session, dataset)

        entries = json.loads(exported.model_dump_json())["data"]["recordings"]
        assert [(entry["path"], entry["hash"]) for entry in entries] == [
            (locator, dataset_recording.hash)
        ]


class TestDatasetAOEFSerialization:
    async def test_serializes_windows_locators_with_portable_separators(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        locator = await api.datasets.get_recording_locator(
            session, dataset, dataset_recording
        )
        exported = await api.datasets.export_dataset(session, dataset)
        recordings = getattr(exported.data, "recordings", None)
        assert recordings
        object.__setattr__(
            recordings[0],
            "path",
            str(recordings[0].path).replace("/", "\\"),
        )

        document = json.loads(exported.model_dump_json())

        assert document["data"]["recordings"][0]["path"] == locator


class TestDatasetAOEFRoundTrip:
    async def test_round_trips_bound_recording_into_fresh_database(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        database_template: Path,
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        locator = "station-a/2025/rec.wav"
        source = random_wav_factory(path=dataset_dir / locator)
        original = await api.datasets.register_recording(
            session, dataset, locator, rights="CC BY 4.0"
        )

        exported = await api.datasets.export_dataset(session, dataset)
        document = exported.model_dump_json()
        entries = json.loads(document)["data"]["recordings"]
        assert [entry["path"] for entry in entries] == [locator]
        assert str(dataset_dir) not in document

        destination_root = tmp_path / "destination-audio"
        target = destination_root / locator
        target.parent.mkdir(parents=True)
        shutil.copyfile(source, target)
        expected, rate = sf.read(target, always_2d=True)
        destination_db = shutil.copyfile(
            database_template, tmp_path / "destination.db"
        )
        url = URL.create("sqlite+aiosqlite", database=str(destination_db))

        async with api.create_session(db_url=url) as destination:
            report = await api.datasets.import_dataset(
                destination,
                BytesIO(document.encode()),
                storage_config=LocalDatasetStorageConfig(
                    base_dir=destination_root
                ),
            )
            assert report.dataset is not None
            assert report.dataset.name == dataset.name
            assert report.dataset.description == dataset.description
            assert len(report.entries) == 1
            assert report.entries[0].error is None

            imported = await api.datasets.get_recording(
                destination, report.dataset, locator
            )
            assert (
                imported.hash
                == original.hash
                == f"sha256:{hashlib.sha256(source.read_bytes()).hexdigest()}"
            )
            assert imported.rights == "CC BY 4.0"
            samples, samplerate = await api.audio.load_recording(
                destination, imported, dataset=report.dataset
            )
            assert samplerate == rate
            np.testing.assert_array_equal(samples, expected)


class TestImportDataset:
    @pytest.mark.parametrize("conflict", ["uuid", "name", "both"])
    async def test_rejects_existing_dataset(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        conflict: str,
    ) -> None:
        document = {
            "version": "1.1.0",
            "data": {
                "collection_type": "dataset",
                "uuid": str(uuid4() if conflict == "name" else dataset.uuid),
                "name": "Another dataset"
                if conflict == "uuid"
                else dataset.name,
                "recordings": [
                    {
                        "uuid": str(uuid4()),
                        "path": "missing.wav",
                        "duration": 0.1,
                        "channels": 1,
                        "samplerate": 22_100,
                    }
                ],
            },
        }

        with pytest.raises(
            db_exceptions.DuplicateObjectError, match="UUID or name"
        ):
            await api.datasets.import_dataset(
                session,
                BytesIO(json.dumps(document).encode()),
                storage_config=LocalDatasetStorageConfig(base_dir=dataset_dir),
            )

        _, count = await api.datasets.get_many(session)
        assert count == 1
        _, bound = await api.datasets.get_recordings(session, dataset)
        assert bound == 0

    async def test_duplicate_content_keeps_first_locator_in_new_dataset(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
    ) -> None:
        exported = await api.datasets.export_dataset(session, dataset)
        document = json.loads(exported.model_dump_json())
        document["data"].update(uuid=str(uuid4()), name="Imported dataset")
        (first,) = document["data"]["recordings"]
        shutil.copyfile(dataset_dir / first["path"], dataset_dir / "copy.wav")
        document["data"]["recordings"].append({**first, "path": "copy.wav"})

        report = await api.datasets.import_dataset(
            session,
            BytesIO(json.dumps(document).encode()),
            storage_config=LocalDatasetStorageConfig(base_dir=dataset_dir),
        )

        assert report.dataset is not None
        outcomes = {entry.locator: entry for entry in report.entries}
        assert outcomes[first["path"]].outcome == "bound"
        duplicate = outcomes["copy.wav"]
        assert duplicate.outcome == "duplicate"
        assert duplicate.binding is not None
        assert duplicate.binding.path == first["path"]
        recordings, total = await api.datasets.get_recordings(
            session, report.dataset
        )
        assert total == 1
        assert [recording.uuid for recording in recordings] == [
            dataset_recording.uuid
        ]

    async def test_reports_item_failures_and_binds_later_verified_file(
        self,
        session: AsyncSession,
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        root = tmp_path / "import-audio"
        valid = random_wav_factory(path=root / "valid.wav")
        other = random_wav_factory(path=root / "mismatch.wav")
        (root / "unreadable.wav").write_bytes(b"not a WAV file")
        expected_hash = (
            f"sha256:{hashlib.sha256(valid.read_bytes()).hexdigest()}"
        )
        assert other.read_bytes() != valid.read_bytes()
        locators = [
            "missing.wav",
            "unreadable.wav",
            "mismatch.wav",
            "valid.wav",
        ]
        document = {
            "version": "1.1.0",
            "data": {
                "collection_type": "dataset",
                "uuid": str(uuid4()),
                "name": "Mixed AOEF import",
                "recordings": [
                    {
                        "uuid": str(uuid4()),
                        "path": locator,
                        "hash": expected_hash,
                        "duration": 0.1,
                        "channels": 1,
                        "samplerate": 22_100,
                    }
                    for locator in locators
                ],
            },
        }

        report = await api.datasets.import_dataset(
            session,
            BytesIO(json.dumps(document).encode()),
            storage_config=LocalDatasetStorageConfig(base_dir=root),
        )

        assert report.dataset is not None
        assert len(report.entries) == len(locators)
        outcomes = {entry.locator: entry for entry in report.entries}
        assert set(outcomes) == set(locators)
        for locator, reason in (
            ("missing.wav", "not found"),
            ("unreadable.wav", "audio"),
            ("mismatch.wav", "hash"),
        ):
            failure = outcomes[locator]
            assert failure.error is not None
            assert reason in str(failure.error).lower()
            assert failure.recording is None
            assert failure.binding is None
        assert outcomes["valid.wav"].error is None
        bound, count = await api.datasets.get_recordings(
            session, report.dataset
        )
        assert count == 1
        assert [recording.hash for recording in bound] == [expected_hash]
        assert (
            await api.datasets.get_recording_locator(
                session, report.dataset, bound[0]
            )
            == "valid.wav"
        )
