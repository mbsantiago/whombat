"""Test the recording routes."""

import pytest
from fastapi.testclient import TestClient

from whombat import schemas


class TestRecordingListItem:
    def test_dataset_list_uses_its_own_locator(
        self,
        client: TestClient,
        cookies: dict[str, str],
        alternate_recording_dataset: schemas.Dataset,
    ) -> None:
        response = client.get(
            "/api/v1/recordings/",
            params={"dataset__eq": str(alternate_recording_dataset.uuid)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        (recording,) = response.json()["items"]
        assert recording["path"] == "other_audio.wav"

    def test_unscoped_list_omits_locator(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset_recording: schemas.Recording,
    ) -> None:
        response = client.get("/api/v1/recordings/", cookies=cookies)

        assert response.status_code == 200, response.text
        (recording,) = response.json()["items"]
        assert recording["uuid"] == str(dataset_recording.uuid)
        assert "path" not in recording


class TestRecordingDetail:
    def test_uses_the_selected_dataset_path(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ) -> None:
        response = client.get(
            "/api/v1/recordings/detail/",
            params={
                "recording_uuid": str(dataset_recording.uuid),
                "dataset_uuid": str(alternate_recording_dataset.uuid),
            },
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["path"] == "other_audio.wav"

    def test_unbound_recording_has_no_path(
        self,
        client: TestClient,
        cookies: dict[str, str],
        recording: schemas.Recording,
    ) -> None:
        response = client.get(
            "/api/v1/recordings/detail/",
            params={"recording_uuid": str(recording.uuid)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert "path" not in response.json()


class TestRecordingSearch:
    @pytest.mark.usefixtures("alternate_recording_dataset")
    def test_multiple_matching_bindings_return_one_recording(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset_recording: schemas.Recording,
    ) -> None:
        response = client.get(
            "/api/v1/recordings/", params={"search": "AUDIO"}, cookies=cookies
        )

        assert response.status_code == 200, response.text
        page = response.json()
        assert page["total"] == 1
        assert [item["uuid"] for item in page["items"]] == [
            str(dataset_recording.uuid)
        ]

    @pytest.mark.usefixtures("alternate_recording_dataset")
    def test_unscoped_search_matches_a_locator_from_another_dataset(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset_recording: schemas.Recording,
    ) -> None:
        response = client.get(
            "/api/v1/recordings/",
            params={"search": "other_audio"},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert [item["uuid"] for item in response.json()["items"]] == [
            str(dataset_recording.uuid)
        ]

    def test_dataset_scope_matches_only_its_locators(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        alternate_recording_dataset: schemas.Dataset,
    ) -> None:
        for selected, expected in (
            (dataset, []),
            (alternate_recording_dataset, [str(dataset_recording.uuid)]),
        ):
            response = client.get(
                "/api/v1/recordings/",
                params={
                    "search": "other_audio",
                    "dataset__eq": str(selected.uuid),
                },
                cookies=cookies,
            )

            assert response.status_code == 200, response.text
            assert [
                item["uuid"] for item in response.json()["items"]
            ] == expected
