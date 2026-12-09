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


@pytest.fixture
async def other_project(session: AsyncSession) -> schemas.AnnotationProject:
    project = await api.annotation_projects.create(
        session, name="other_project", description="other"
    )
    await session.commit()
    return project


class TestProjectScopedLookups:
    """Lookups accept `annotation_project_uuid` to scope the search."""

    TASK_URL = "/api/v1/annotation_tasks/detail/"
    CLIP_ANNOTATION_URL = "/api/v1/clip_annotations/detail/annotation_task/"
    SOUND_EVENT_ANNOTATION_URL = (
        "/api/v1/sound_event_annotations/detail/annotation_task/"
    )

    @pytest.fixture
    def lookups(
        self,
        annotation_task: schemas.AnnotationTask,
        clip_annotation: schemas.ClipAnnotation,
        sound_event_annotation: schemas.SoundEventAnnotation,
    ) -> list[tuple[str, dict[str, str]]]:
        return [
            (
                self.TASK_URL,
                {"annotation_task_uuid": str(annotation_task.uuid)},
            ),
            (
                self.CLIP_ANNOTATION_URL,
                {"clip_annotation_uuid": str(clip_annotation.uuid)},
            ),
            (
                self.SOUND_EVENT_ANNOTATION_URL,
                {
                    "sound_event_annotation_uuid": str(
                        sound_event_annotation.uuid
                    )
                },
            ),
        ]

    def test_returns_the_task_for_the_right_project(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_project: schemas.AnnotationProject,
        annotation_task: schemas.AnnotationTask,
        lookups: list[tuple[str, dict[str, str]]],
    ) -> None:
        for url, params in lookups:
            response = client.get(
                url,
                params={
                    **params,
                    "annotation_project_uuid": str(annotation_project.uuid),
                },
                cookies=cookies,
            )
            assert response.status_code == 200, (url, response.text)
            assert response.json()["uuid"] == str(annotation_task.uuid)

    def test_returns_not_found_for_another_project(
        self,
        client: TestClient,
        cookies: dict[str, str],
        other_project: schemas.AnnotationProject,
        lookups: list[tuple[str, dict[str, str]]],
    ) -> None:
        for url, params in lookups:
            response = client.get(
                url,
                params={
                    **params,
                    "annotation_project_uuid": str(other_project.uuid),
                },
                cookies=cookies,
            )
            assert response.status_code == 404, (url, response.text)

    def test_returns_not_found_for_an_unknown_uuid(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_project: schemas.AnnotationProject,
    ) -> None:
        unknown = "00000000-0000-4000-8000-000000000000"
        for url, name in [
            (self.TASK_URL, "annotation_task_uuid"),
            (self.CLIP_ANNOTATION_URL, "clip_annotation_uuid"),
            (self.SOUND_EVENT_ANNOTATION_URL, "sound_event_annotation_uuid"),
        ]:
            response = client.get(
                url,
                params={
                    name: unknown,
                    "annotation_project_uuid": str(annotation_project.uuid),
                },
                cookies=cookies,
            )
            assert response.status_code == 404, (url, response.text)

    def test_project_is_optional(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
        lookups: list[tuple[str, dict[str, str]]],
    ) -> None:
        for url, params in lookups:
            response = client.get(url, params=params, cookies=cookies)
            assert response.status_code == 200, (url, response.text)
            assert response.json()["uuid"] == str(annotation_task.uuid)
