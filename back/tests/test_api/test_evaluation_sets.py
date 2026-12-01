from pathlib import Path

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
