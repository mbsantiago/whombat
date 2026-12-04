import json
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.api.io.aoef import import_evaluation_set, import_model_run
from whombat.core.storages import LocalDatasetStorageConfig


class TestUserRunToSoundevent:
    async def test_exports_nonempty_user_run_with_binding_paths(
        self,
        session: AsyncSession,
        user_run: schemas.UserRun,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=0,
            end_time=0.1,
        )
        clip_prediction = await api.clip_predictions.create(
            session, clip=clip, id=1
        )
        await api.user_runs.add_clip_prediction(
            session, user_run, clip_prediction
        )

        exported = await api.user_runs.to_soundevent(session, user_run)

        (converted,) = exported.clip_predictions
        assert converted.clip.recording.path == Path("test_audio.wav")


class TestImportModelRun:
    async def test_imports_and_exports_legacy_predictions_with_dataset_report(
        self,
        session: AsyncSession,
        example_data_path: Path,
        example_audio_dir: Path,
        example_dataset_path: Path,
        user: schemas.SimpleUser,
    ) -> None:
        report = await api.datasets.import_dataset(
            session,
            example_dataset_path,
            storage_config=LocalDatasetStorageConfig(
                base_dir=example_audio_dir
            ),
        )
        assert report.dataset is not None
        evaluation_set = json.loads(
            (example_data_path / "example_evaluation_set.json").read_text()
        )
        await import_evaluation_set(
            session,
            evaluation_set,
            task="Sound Event Detection",
            imported_by=user,
            dataset_import=report,
        )

        imported = await import_model_run(
            session,
            example_data_path / "example_model_run.json",
            dataset_import=report,
        )
        model_run = await api.model_runs.get(session, imported.uuid)
        exported = await api.model_runs.to_soundevent(
            session, model_run, dataset=report.dataset
        )

        assert len(exported.clip_predictions) == 9
        assert any(
            prediction.sound_events for prediction in exported.clip_predictions
        )
        for prediction in exported.clip_predictions:
            recording = prediction.clip.recording
            assert not recording.path.is_absolute()
            assert (example_audio_dir / recording.path).is_file()
            assert recording.hash is not None and recording.hash.startswith(
                "sha256:"
            )
            for event in prediction.sound_events:
                assert event.sound_event.recording.uuid == recording.uuid
                assert event.sound_event.recording.path == recording.path
