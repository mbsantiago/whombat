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


class TestTaskLookups:
    """Task lookups by the UUID of the task or of one of its annotations."""

    TASK_URL = "/api/v1/annotation_tasks/detail/"
    CLIP_ANNOTATION_URL = "/api/v1/clip_annotations/detail/annotation_task/"
    SOUND_EVENT_ANNOTATION_URL = (
        "/api/v1/sound_event_annotations/detail/annotation_task/"
    )
    UNKNOWN = "00000000-0000-4000-8000-000000000000"

    def test_task_is_found_in_its_project(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_project: schemas.AnnotationProject,
        annotation_task: schemas.AnnotationTask,
    ) -> None:
        response = client.get(
            self.TASK_URL,
            params={
                "annotation_task_uuid": str(annotation_task.uuid),
                "annotation_project_uuid": str(annotation_project.uuid),
            },
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        assert response.json()["uuid"] == str(annotation_task.uuid)

    def test_task_is_not_found_in_another_project(
        self,
        client: TestClient,
        cookies: dict[str, str],
        other_project: schemas.AnnotationProject,
        annotation_task: schemas.AnnotationTask,
    ) -> None:
        response = client.get(
            self.TASK_URL,
            params={
                "annotation_task_uuid": str(annotation_task.uuid),
                "annotation_project_uuid": str(other_project.uuid),
            },
            cookies=cookies,
        )
        assert response.status_code == 404, response.text

    def test_project_is_optional_for_the_task_lookup(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
    ) -> None:
        response = client.get(
            self.TASK_URL,
            params={"annotation_task_uuid": str(annotation_task.uuid)},
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        assert response.json()["uuid"] == str(annotation_task.uuid)

    def test_annotations_resolve_to_their_task(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
        clip_annotation: schemas.ClipAnnotation,
        sound_event_annotation: schemas.SoundEventAnnotation,
    ) -> None:
        for url, params in [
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
        ]:
            response = client.get(url, params=params, cookies=cookies)
            assert response.status_code == 200, (url, response.text)
            assert response.json()["uuid"] == str(annotation_task.uuid)

    def test_unknown_uuids_are_not_found(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ) -> None:
        for url, name in [
            (self.TASK_URL, "annotation_task_uuid"),
            (self.CLIP_ANNOTATION_URL, "clip_annotation_uuid"),
            (self.SOUND_EVENT_ANNOTATION_URL, "sound_event_annotation_uuid"),
        ]:
            response = client.get(
                url, params={name: self.UNKNOWN}, cookies=cookies
            )
            assert response.status_code == 404, (url, response.text)


class TestRecordingRangeParams:
    """The listing route accepts the clip tag, date and time filters."""

    @pytest.mark.parametrize(
        "params",
        [
            {"clip_annotation_tag__key": "none"},
            {
                "recording_date__ge": "2024-10-01",
                "recording_date__le": "2024-10-31",
            },
            {
                "recording_time__ge": "22:00:00",
                "recording_time__le": "04:00:00",
            },
        ],
    )
    def test_filters_are_accepted(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
        params: dict[str, str],
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/", params=params, cookies=cookies
        )

        assert response.status_code == 200, response.text
        # The test recording has no date or time, and no clip tags.
        assert response.json()["items"] == []

    def test_malformed_date_is_rejected(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={"recording_date__ge": "not-a-date"},
            cookies=cookies,
        )

        assert response.status_code == 422


class TestSortParams:
    """The listing route sorts by the new keys and takes a seed."""

    @pytest.mark.parametrize(
        "sort_by",
        [
            "created_on",
            "-created_on",
            "completed_on",
            "-completed_on",
            "recording_date",
            "-recording_date",
            "random",
        ],
    )
    def test_sort_keys_are_accepted(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
        sort_by: str,
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={"sort_by": sort_by},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert [i["uuid"] for i in response.json()["items"]] == [
            str(annotation_task.uuid)
        ]

    def test_seed_is_accepted_for_random(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={"sort_by": "random", "seed": 42},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text


class TestAnnotationTaskListing:
    async def test_includes_the_name_of_the_dataset_of_the_recording(
        self,
        client: TestClient,
        cookies: dict[str, str],
        session: AsyncSession,
        annotation_task: schemas.AnnotationTask,
        annotation_project: schemas.AnnotationProject,
        dataset_recording: schemas.Recording,
    ) -> None:
        clip = await api.clips.create(
            session, recording=dataset_recording, start_time=0.1, end_time=0.2
        )
        clip_annotation = await api.clip_annotations.create(session, clip=clip)
        dataset_task = await api.annotation_tasks.create(
            session,
            annotation_project=annotation_project,
            clip=clip,
            clip_annotation_id=clip_annotation.id,
        )
        await session.commit()

        response = client.get(
            "/api/v1/annotation_tasks/",
            params={
                "annotation_project__eq": str(annotation_project.uuid),
                "limit": -1,
            },
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        tasks = {task["uuid"]: task for task in response.json()["items"]}
        assert tasks[str(dataset_task.uuid)]["dataset_name"] == "test_dataset"
        assert tasks[str(annotation_task.uuid)]["dataset_name"] is None

    def test_search_finds_a_task_by_its_exact_uuid(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
        annotation_project: schemas.AnnotationProject,
    ) -> None:
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={
                "annotation_project__eq": str(annotation_project.uuid),
                "search_recordings": str(annotation_task.uuid),
                "limit": -1,
            },
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert [task["uuid"] for task in response.json()["items"]] == [
            str(annotation_task.uuid),
        ]

    def test_uuid_search_stays_inside_the_requested_dataset(
        self,
        client: TestClient,
        cookies: dict[str, str],
        annotation_task: schemas.AnnotationTask,
        annotation_project: schemas.AnnotationProject,
        dataset: schemas.Dataset,
    ) -> None:
        # The task's recording is not part of the dataset, so scoping the
        # search to that dataset must hide it even when its UUID matches.
        response = client.get(
            "/api/v1/annotation_tasks/",
            params={
                "annotation_project__eq": str(annotation_project.uuid),
                "search_recordings": str(annotation_task.uuid),
                "dataset__eq": str(dataset.uuid),
                "limit": -1,
            },
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["items"] == []
