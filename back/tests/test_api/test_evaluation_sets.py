from pathlib import Path

from soundevent import data
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas


class TestToSoundevent:
    async def test_uses_dataset_binding_locator(
        self,
        session: AsyncSession,
        evaluation_set: schemas.EvaluationSet,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session, recording=dataset_recording, start_time=0, end_time=0.1
        )
        annotation = await api.clip_annotations.create(session, clip=clip)
        await api.evaluation_sets.add_clip_annotation(
            session, evaluation_set, annotation
        )

        exported = await api.evaluation_sets.to_soundevent(
            session, evaluation_set
        )

        (exported_annotation,) = exported.clip_annotations
        assert exported_annotation.uuid == annotation.uuid
        assert exported_annotation.clip.recording.path == Path(
            "test_audio.wav"
        )
        assert (
            exported_annotation.clip.recording.hash == dataset_recording.hash
        )

    async def test_exports_nested_evaluation_recordings_with_binding_paths(
        self,
        session: AsyncSession,
        dataset_recording: schemas.Recording,
        user: schemas.SimpleUser,
    ) -> None:
        clip = await api.clips.create(
            session,
            recording=dataset_recording,
            start_time=0,
            end_time=0.1,
        )
        annotation = await api.clip_annotations.create(session, clip=clip)
        prediction = await api.clip_predictions.create(
            session, clip=clip, id=1
        )
        evaluation = await api.evaluations.create(
            session, score=0.5, task="clip_classification"
        )
        clip_evaluation = await api.clip_evaluations.create(
            session,
            evaluation=evaluation,
            clip_prediction=prediction,
            clip_annotation=annotation,
            score=0.7,
        )
        sound_event = await api.sound_events.create(
            session,
            recording=dataset_recording,
            geometry=data.BoundingBox(coordinates=[0, 0, 0.05, 100]),
        )
        sound_event_annotation = await api.sound_event_annotations.create(
            session,
            clip_annotation=annotation,
            sound_event=sound_event,
            created_by=user,
        )
        sound_event_prediction = await api.sound_event_predictions.create(
            session,
            clip_prediction=prediction,
            sound_event=sound_event,
            score=0.5,
            id=1,
        )
        await api.sound_event_evaluations.create(
            session,
            clip_evaluation=clip_evaluation,
            source=sound_event_prediction,
            target=sound_event_annotation,
            affinity=1,
            score=0.7,
        )

        exported = await api.evaluations.to_soundevent(session, evaluation)

        (converted,) = exported.clip_evaluations
        expected_path = Path("test_audio.wav")
        assert converted.annotations.clip.recording.path == expected_path
        assert converted.predictions.clip.recording.path == expected_path
        (match,) = converted.matches
        assert match.source is not None
        assert match.source.sound_event.recording.path == expected_path
        assert match.target is not None
        assert match.target.sound_event.recording.path == expected_path
