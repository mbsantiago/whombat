"""Test the annotation task routes."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas


@pytest.fixture
async def searchable_task(
    session: AsyncSession,
    annotation_project: schemas.AnnotationProject,
    dataset_recording: schemas.Recording,
) -> schemas.AnnotationTask:
    clip = await api.clips.create(
        session, recording=dataset_recording, start_time=0, end_time=0.1
    )
    task = await api.annotation_tasks.create(
        session, annotation_project, clip, clip_annotation_id=None
    )
    await session.commit()
    return task


class TestTaskClipAnnotation:
    @pytest.mark.usefixtures("alternate_recording_dataset")
    async def test_uses_the_first_dataset_binding(
        self,
        client: TestClient,
        cookies: dict[str, str],
        session: AsyncSession,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session, recording=dataset_recording, start_time=0, end_time=0.1
        )
        annotation = await api.clip_annotations.create(session, clip=clip)
        task = await api.annotation_tasks.create(
            session, annotation_project, clip, clip_annotation_id=annotation.id
        )
        await session.commit()

        response = client.get(
            "/api/v1/annotation_tasks/detail/clip_annotation/",
            params={"annotation_task_uuid": str(task.uuid)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["recording_path"] == "test_audio.wav"

    def test_unbound_recording_has_no_locator(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/detail/clip_annotation/",
            params={"annotation_task_uuid": str(annotation_task.uuid)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["recording_path"] is None


class TestAnnotationTaskSearch:
    @pytest.mark.usefixtures("alternate_recording_dataset")
    def test_multiple_matching_bindings_return_one_task(
        self,
        client: TestClient,
        cookies: dict[str, str],
        searchable_task: schemas.AnnotationTask,
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={"search_recordings": "AUDIO"},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        page = response.json()
        assert page["total"] == 1
        assert [item["uuid"] for item in page["items"]] == [
            str(searchable_task.uuid)
        ]

    def test_can_filter_by_dataset_without_a_search_term(
        self,
        client: TestClient,
        cookies: dict[str, str],
        searchable_task: schemas.AnnotationTask,
        alternate_recording_dataset: schemas.Dataset,
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={"dataset__eq": str(alternate_recording_dataset.uuid)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert [item["uuid"] for item in response.json()["items"]] == [
            str(searchable_task.uuid)
        ]

    def test_dataset_scope_matches_only_its_locators(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset: schemas.Dataset,
        searchable_task: schemas.AnnotationTask,
        alternate_recording_dataset: schemas.Dataset,
    ) -> None:
        for selected, expected in (
            (dataset, []),
            (alternate_recording_dataset, [str(searchable_task.uuid)]),
        ):
            response = client.get(
                "/api/v1/annotation_tasks/",
                params={
                    "search_recordings": "other_audio",
                    "dataset__eq": str(selected.uuid),
                },
                cookies=cookies,
            )

            assert response.status_code == 200, response.text
            assert [
                item["uuid"] for item in response.json()["items"]
            ] == expected
