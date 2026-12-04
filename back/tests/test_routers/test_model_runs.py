"""Test model-run import and evaluation through the HTTP API."""

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from soundevent import data
from soundevent.io.aoef import to_aeof

from whombat import api, schemas


class TestModelRunEvaluation:
    def test_import_and_evaluate_predictions_for_bound_audio(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        recording = api.recordings.to_soundevent(
            dataset_recording, path=Path("test_audio.wav")
        )
        clip = data.Clip(recording=recording, start_time=0, end_time=0.1)
        tags = [
            data.Tag(key="species", value=name)
            for name in ("Bat", "Owl", "Frog")
        ]
        geometries = [
            data.BoundingBox(coordinates=[0.01, freq, 0.05, freq + 10])
            for freq in (10, 30, 50)
        ]
        target = data.EvaluationSet(
            name="Evaluation set",
            evaluation_tags=tags,
            clip_annotations=[
                data.ClipAnnotation(
                    clip=clip,
                    sound_events=[
                        data.SoundEventAnnotation(
                            sound_event=data.SoundEvent(
                                recording=recording, geometry=geometry
                            ),
                            tags=[tag],
                        )
                        for tag, geometry in zip(tags, geometries, strict=True)
                    ],
                )
            ],
        )
        response = client.post(
            "/api/v1/evaluation_sets/import/",
            files={
                "evaluation_set": (
                    "evaluation.json",
                    to_aeof(target).model_dump_json(),
                )
            },
            data={"task": "Sound Event Detection"},
            cookies=cookies,
        )
        assert response.status_code == 200, response.text

        source_recording = recording.model_copy(
            update={"uuid": uuid4(), "path": Path("original-location.wav")}
        )
        model_run = data.ModelRun(
            name="Test run",
            model=data.Model(
                info=data.ModelInfo(name="Test model"), version="1"
            ),
            clip_predictions=[
                data.ClipPrediction(
                    clip=clip.model_copy(
                        update={"recording": source_recording}
                    ),
                    sound_events=[
                        data.SoundEventPrediction(
                            sound_event=data.SoundEvent(
                                recording=source_recording, geometry=geometry
                            ),
                            tags=[data.PredictedTag(tag=tag, score=1)],
                            score=1,
                        )
                        for tag, geometry in zip(tags, geometries, strict=True)
                    ],
                )
            ],
        )
        response = client.post(
            "/api/v1/model_runs/import/",
            params={"dataset_uuid": str(dataset.uuid)},
            data={"evaluation_set_uuid": str(target.uuid)},
            files={
                "model_run": (
                    "predictions.json",
                    to_aeof(model_run).model_dump_json(),
                )
            },
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        assert response.json()["uuid"] == str(model_run.uuid)

        params = {
            "model_run_uuid": str(model_run.uuid),
            "evaluation_set_uuid": str(target.uuid),
        }
        response = client.post(
            "/api/v1/model_runs/detail/evaluate/",
            params=params,
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        evaluation = response.json()
        assert evaluation["score"] == 1

        response = client.get(
            "/api/v1/model_runs/detail/evaluation/",
            params=params,
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        assert response.json() == evaluation
