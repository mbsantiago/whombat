"""Test evaluation-set interchange through the HTTP API."""

from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from soundevent import data
from soundevent.io.aoef import AOEFObject, EvaluationSetObject, to_aeof

from whombat import api, schemas


class TestEvaluationSetInterchange:
    def test_import_by_content_hash_and_download_dataset_locator(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
    ) -> None:
        source_recording = api.recordings.to_soundevent(
            dataset_recording, path=Path("original-location.wav")
        ).model_copy(update={"uuid": uuid4()})
        source = data.EvaluationSet(
            name="Imported evaluation set",
            clip_annotations=[
                data.ClipAnnotation(
                    clip=data.Clip(
                        recording=source_recording, start_time=0, end_time=0.1
                    )
                )
            ],
        )
        response = client.post(
            "/api/v1/evaluation_sets/import/",
            params={"dataset_uuid": str(dataset.uuid)},
            files={
                "evaluation_set": (
                    "evaluation.json",
                    to_aeof(source).model_dump_json(),
                )
            },
            data={"task": "Sound Event Detection"},
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        imported = response.json()
        assert imported["uuid"] == str(source.uuid)
        assert imported["name"] == source.name
        assert imported["task"] == "Sound Event Detection"

        response = client.get(
            "/api/v1/evaluation_sets/detail/download/",
            params={
                "evaluation_set_uuid": imported["uuid"],
                "dataset_uuid": str(dataset.uuid),
            },
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "application/json"
        assert response.headers["content-disposition"].startswith(
            "attachment;"
        )
        exported = AOEFObject.model_validate(response.json()).data
        assert isinstance(exported, EvaluationSetObject)
        (recording,) = exported.recordings or []
        (clip,) = exported.clips or []
        (annotation,) = exported.clip_annotations or []
        assert recording.path == Path("test_audio.wav")
        assert recording.uuid == clip.recording == dataset_recording.uuid
        assert recording.hash == dataset_recording.hash
        assert annotation.uuid == source.clip_annotations[0].uuid
