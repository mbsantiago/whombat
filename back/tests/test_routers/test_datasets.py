import json
import logging
import shutil
from collections.abc import Callable
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest
from fastapi.testclient import TestClient
from soundevent import data
from soundevent.io import aoef

from whombat import schemas
from whombat.core.metadata import recording_uuid_from_hash


def _canonical_uuid(path: Path) -> str:
    return str(
        recording_uuid_from_hash(
            f"sha256:{sha256(path.read_bytes()).hexdigest()}"
        )
    )


class TestCreateDataset:
    def test_accepts_audio_directory_from_the_web_form(
        self,
        client: TestClient,
        cookies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "external-audio"
        root.mkdir()
        response = client.post(
            "/api/v1/datasets/",
            json={"name": "Web form", "audio_dir": str(root)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["audio_dir"] == str(root)
        assert response.json()["storage"]["config"]["base_dir"] == str(root)

    def test_reports_registration_summary(
        self,
        client: TestClient,
        cookies: dict[str, str],
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        root = tmp_path / "duplicates"
        original = random_wav_factory(path=root / "a.wav")
        shutil.copy(original, root / "b.wav")
        (root / "bad.wav").write_bytes(b"invalid audio")

        response = client.post(
            "/api/v1/datasets/",
            json={"name": "Duplicates", "audio_dir": str(root)},
            cookies=cookies,
        )

        assert response.status_code == 200, response.text
        assert response.json()["registration"] == {
            "files_found": 3,
            "registered": 1,
            "already_bound": 0,
            "duplicates": 1,
            "failures": 1,
            "failed": [
                {
                    "locator": "bad.wav",
                    "code": "unreadable_audio",
                    "stage": "scan",
                }
            ],
            "folder_tag_warning": None,
        }

    def test_include_subfolders_and_folder_tags_are_applied(
        self,
        client: TestClient,
        cookies: dict[str, str],
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        root = tmp_path / "folders"
        random_wav_factory(path=root / "root.wav")
        random_wav_factory(path=root / "birds" / "one.wav")

        flat = client.post(
            "/api/v1/datasets/",
            json={
                "name": "Flat",
                "audio_dir": str(root),
                "include_subfolders": False,
                "tag_recordings_by_folder": True,
            },
            cookies=cookies,
        )
        assert flat.status_code == 200, flat.text
        assert flat.json()["registration"]["registered"] == 1
        assert (
            "No folder tags were added"
            in flat.json()["registration"]["folder_tag_warning"]
        )

        recursive = client.post(
            "/api/v1/datasets/",
            json={
                "name": "Recursive",
                "audio_dir": str(root),
                "tag_recordings_by_folder": True,
            },
            cookies=cookies,
        )
        assert recursive.status_code == 200, recursive.text
        summary = recursive.json()["registration"]
        assert summary["files_found"] == 2
        assert summary["already_bound"] == 0
        assert summary["folder_tag_warning"] is None

    def test_registers_audio_from_an_absolute_root(
        self,
        client: TestClient,
        cookies: dict[str, str],
        tmp_path: Path,
        random_wav_factory: Callable[..., Path],
    ) -> None:
        root = tmp_path / "external-audio"
        random_wav_factory(path=root / "valid.wav")
        (root / "bad.wav").write_bytes(b"invalid audio")

        response = client.post(
            "/api/v1/datasets/",
            json={
                "name": "Scanned",
                "storage": {
                    "config": {
                        "storage_type": "local",
                        "schema_version": 1,
                        "base_dir": str(root),
                    },
                    "secrets": None,
                },
            },
            cookies=cookies,
        )
        assert response.status_code == 200, response.text
        created = response.json()
        assert created["name"] == "Scanned"
        assert "recording_count" not in created

        detail = client.get(
            "/api/v1/datasets/detail/",
            params={"dataset_uuid": created["uuid"]},
            cookies=cookies,
        )
        assert detail.status_code == 200
        assert detail.json()["recording_count"] == 1

    def test_logs_each_failed_registration_at_info(
        self,
        client: TestClient,
        cookies: dict[str, str],
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        for name in ("bad-a.wav", "bad-b.wav"):
            (tmp_path / name).write_bytes(b"invalid audio")

        logger_name = "whombat.routes.datasets"
        with caplog.at_level(logging.INFO, logger=logger_name):
            response = client.post(
                "/api/v1/datasets/",
                json={"name": "Scan failures", "audio_dir": str(tmp_path)},
                cookies=cookies,
            )

        assert response.status_code == 200, response.text
        uuid = response.json()["uuid"]
        assert [
            (record.levelno, record.getMessage().partition(". Error:")[0])
            for record in caplog.records
            if record.name == logger_name
        ] == [
            (
                logging.WARNING,
                f"Dataset {uuid} registration: 0 registered, 0 duplicates, 2 failed",
            ),
            (
                logging.INFO,
                f"Dataset {uuid} registration failed for 'bad-a.wav' at scan: unreadable_audio",
            ),
            (
                logging.INFO,
                f"Dataset {uuid} registration failed for 'bad-b.wav' at scan: unreadable_audio",
            ),
        ]

    def test_invalid_storage_secrets_are_not_echoed(
        self,
        client: TestClient,
        cookies: dict[str, str],
    ) -> None:
        sentinel = "SENTINEL_STORAGE_SECRET"
        response = client.post(
            "/api/v1/datasets/",
            json={
                "name": "Invalid credentials",
                "storage": {
                    "config": {
                        "storage_type": "s3",
                        "schema_version": 1,
                        "bucket": "not-accessed",
                    },
                    "secrets": {
                        "profile": sentinel,
                        "unexpected": sentinel,
                    },
                },
            },
            cookies=cookies,
        )

        assert response.status_code == 422
        assert sentinel not in response.text
        storage_error = next(
            error
            for error in response.json()["detail"]
            if "storage" in error["loc"]
        )
        assert storage_error["type"] == "value_error"
        assert "Invalid storage credentials" in storage_error["msg"]

    def test_unavailable_root_returns_storage_error(
        self, client: TestClient, cookies: dict[str, str], tmp_path: Path
    ) -> None:
        root = tmp_path / "offline"
        response = client.post(
            "/api/v1/datasets/",
            json={
                "name": "Offline",
                "storage": {
                    "config": {
                        "storage_type": "local",
                        "schema_version": 1,
                        "base_dir": str(root),
                    },
                    "secrets": None,
                },
            },
            cookies=cookies,
        )
        assert response.status_code == 503
        assert response.json()["detail"] == "Dataset storage unavailable"


class TestDatasetInfo:
    def test_list_and_detail_expose_the_configured_audio_directory(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        cookies: dict[str, str],
    ) -> None:
        detail = client.get(
            "/api/v1/datasets/detail/",
            params={"dataset_uuid": str(dataset.uuid)},
            cookies=cookies,
        )
        listing = client.get("/api/v1/datasets/", cookies=cookies)

        assert detail.status_code == listing.status_code == 200
        (item,) = listing.json()["items"]
        assert (
            detail.json()["audio_dir"] == item["audio_dir"] == str(dataset_dir)
        )

    def test_detail_shows_zero_recordings(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        cookies: dict[str, str],
    ) -> None:
        response = client.get(
            "/api/v1/datasets/detail/",
            params={"dataset_uuid": str(dataset.uuid)},
            cookies=cookies,
        )

        assert response.status_code == 200
        assert response.json()["recording_count"] == 0

    def test_detail_and_list_show_registered_recordings(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_recording: schemas.Recording,
        cookies: dict[str, str],
    ) -> None:
        assert dataset_recording.id > 0
        detail = client.get(
            "/api/v1/datasets/detail/",
            params={"dataset_uuid": str(dataset.uuid)},
            cookies=cookies,
        )
        listing = client.get("/api/v1/datasets/", cookies=cookies)

        assert detail.status_code == 200
        assert detail.json()["recording_count"] == 1
        assert listing.status_code == 200
        items = listing.json()["items"]
        info = next(
            item for item in items if item["uuid"] == str(dataset.uuid)
        )
        assert info["recording_count"] == 1


class TestImportDatasetLogging:
    def test_logs_each_failed_recording_at_info(
        self,
        client: TestClient,
        cookies: dict[str, str],
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        files = [
            random_wav_factory(dataset_dir / name)
            for name in ("valid.wav", "missing-a.wav", "missing-b.wav")
        ]
        recordings = [data.Recording.from_file(file) for file in files]
        document = aoef.to_aeof(
            data.Dataset(name="Partial import", recordings=recordings),
            audio_dir=dataset_dir,
        )
        for file in files[1:]:
            file.unlink()

        logger_name = "whombat.routes.datasets"
        with caplog.at_level(logging.INFO, logger=logger_name):
            response = client.post(
                "/api/v1/datasets/import/",
                files={
                    "dataset": ("dataset.json", document.model_dump_json())
                },
                data={"audio_dir": str(dataset_dir)},
                cookies=cookies,
            )

        assert response.status_code == 200, response.text
        assert [
            (record.levelno, record.getMessage())
            for record in caplog.records
            if record.name == logger_name
        ] == [
            (logging.WARNING, "Dataset AOEF import: 2 of 3 recordings failed"),
            (
                logging.INFO,
                f"Dataset AOEF import failed for recording {recordings[1].uuid} ('missing-a.wav'): RecordingNotFoundError",
            ),
            (
                logging.INFO,
                f"Dataset AOEF import failed for recording {recordings[2].uuid} ('missing-b.wav'): RecordingNotFoundError",
            ),
        ]


class TestExportDataset:
    def test_can_export_empty_dataset(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        cookies: dict[str, str],
    ):
        # Download
        response = client.get(
            "/api/v1/datasets/detail/download/json/",
            params={
                "dataset_uuid": str(dataset.uuid),
            },
            cookies=cookies,
        )
        assert response.status_code == 200
        content = aoef.AOEFObject.model_validate(response.json())
        assert content.data.collection_type == "dataset"

    def test_exported_paths_are_relative(
        self,
        client: TestClient,
        dataset: schemas.Dataset,
        dataset_dir: Path,
        dataset_recording: schemas.Recording,
        cookies: dict[str, str],
    ):
        # Download
        response = client.get(
            "/api/v1/datasets/detail/download/json/",
            params={
                "dataset_uuid": str(dataset.uuid),
            },
            cookies=cookies,
        )
        assert response.status_code == 200
        content = aoef.AOEFObject.model_validate(response.json())
        assert content.data.collection_type == "dataset"
        assert len(content.data.recordings) == 1
        assert content.data.recordings[0].uuid == dataset_recording.uuid

        recording = content.data.recordings[0]
        assert not recording.path.is_absolute()
        assert (dataset_dir / recording.path).exists()

    def test_can_import_dataset(
        self,
        client: TestClient,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
        cookies: dict[str, str],
    ):
        recording_path = random_wav_factory(dataset_dir / "test.wav")
        recording = data.Recording.from_file(recording_path)
        dataset = data.Dataset(
            name="test_dataset",
            description="test_description",
            recordings=[recording],
        )

        # Save to in memory file
        dataset_file = BytesIO(
            aoef.to_aeof(dataset).model_dump_json().encode("utf-8")
        )

        response = client.post(
            "/api/v1/datasets/import/",
            files={"dataset": dataset_file},
            data={"audio_dir": str(dataset_dir)},
            cookies=cookies,
        )
        assert response.status_code == 200

        response_data = response.json()
        assert response_data["name"] == "test_dataset"
        assert response_data["description"] == "test_description"
        assert "recording_count" not in response_data

        # Check the recording exists
        response = client.get(
            "/api/v1/recordings/detail/",
            params={
                "recording_uuid": _canonical_uuid(recording_path),
            },
            cookies=cookies,
        )
        assert response.status_code == 200

    def test_can_import_dataset_with_windows_paths(
        self,
        client: TestClient,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
        cookies: dict[str, str],
    ):
        relative_path = Path("subdir") / "test.wav"
        recording_path = random_wav_factory(dataset_dir / relative_path)
        recording = data.Recording.from_file(recording_path)

        dataset = data.Dataset(
            name="test_dataset",
            description="test_description",
            recordings=[recording],
        )

        # Save to in memory file
        aoef_obj = aoef.to_aeof(dataset, audio_dir=dataset_dir).model_dump(
            mode="json"
        )

        aoef_obj["data"]["recordings"][0]["path"] = str(
            PureWindowsPath(relative_path)
        )

        dataset_file = BytesIO(json.dumps(aoef_obj).encode("utf-8"))

        response = client.post(
            "/api/v1/datasets/import/",
            files={"dataset": dataset_file},
            data={"audio_dir": str(dataset_dir)},
            cookies=cookies,
        )
        assert response.status_code == 200

        response_data = response.json()
        assert response_data["name"] == "test_dataset"
        assert response_data["description"] == "test_description"
        assert "recording_count" not in response_data

        # Check the recording exists
        response = client.get(
            "/api/v1/recordings/detail/",
            params={
                "recording_uuid": _canonical_uuid(recording_path),
            },
            cookies=cookies,
        )
        assert response.status_code == 200

    def test_can_import_dataset_with_posix_paths(
        self,
        client: TestClient,
        dataset_dir: Path,
        random_wav_factory: Callable[..., Path],
        cookies: dict[str, str],
    ):
        relative_path = Path("subdir") / "test.wav"
        recording_path = random_wav_factory(dataset_dir / relative_path)
        recording = data.Recording.from_file(recording_path)

        dataset = data.Dataset(
            name="test_dataset",
            description="test_description",
            recordings=[recording],
        )

        # Save to in memory file
        aoef_obj = aoef.to_aeof(dataset, audio_dir=dataset_dir).model_dump(
            mode="json"
        )

        aoef_obj["data"]["recordings"][0]["path"] = str(
            PurePosixPath(relative_path)
        )

        dataset_file = BytesIO(json.dumps(aoef_obj).encode("utf-8"))

        response = client.post(
            "/api/v1/datasets/import/",
            files={"dataset": dataset_file},
            data={"audio_dir": str(dataset_dir)},
            cookies=cookies,
        )
        assert response.status_code == 200

        response_data = response.json()
        assert response_data["name"] == "test_dataset"
        assert response_data["description"] == "test_description"
        assert "recording_count" not in response_data

        # Check the recording exists
        response = client.get(
            "/api/v1/recordings/detail/",
            params={
                "recording_uuid": _canonical_uuid(recording_path),
            },
            cookies=cookies,
        )
        assert response.status_code == 200

    def test_fails_with_invalid_aoef_format(
        self,
        client: TestClient,
        dataset_dir: Path,
        cookies: dict[str, str],
    ):
        file = BytesIO()
        file.write(json.dumps({}).encode("utf-8"))

        response = client.post(
            "/api/v1/datasets/import/",
            files={"dataset": file},
            data={"audio_dir": str(dataset_dir)},
            cookies=cookies,
        )
        assert response.status_code == 400
        assert (
            "Expected a JSON file in AOEF format" in response.json()["message"]
        )

    def test_fails_when_aoef_collection_type_is_mismatched(
        self,
        client: TestClient,
        dataset_dir: Path,
        cookies: dict[str, str],
    ):
        annotation_project = data.AnnotationProject(
            name="test_project",
            description="test_description",
        )

        file = BytesIO()
        file.write(
            aoef.to_aeof(annotation_project).model_dump_json().encode("utf-8")
        )

        response = client.post(
            "/api/v1/datasets/import/",
            files={"dataset": file},
            data={"audio_dir": str(dataset_dir)},
            cookies=cookies,
        )
        assert response.status_code == 400
        assert (
            "Detected object type: 'annotation_project'"
            in response.json()["message"]
        )


class _AuthenticatedDirectoryTests:
    """Directory browsing needs a signed-in user like every dataset route."""

    @pytest.fixture(autouse=True)
    def _sign_in(self, client: TestClient, cookies: dict[str, str]) -> None:
        client.cookies.update(cookies)


class TestBrowseDatasetDirectories(_AuthenticatedDirectoryTests):
    def test_lists_audio_root(self, client: TestClient, audio_dir: Path):
        (audio_dir / "zeta").mkdir()
        (audio_dir / "Alpha").mkdir()
        (audio_dir / "recording.wav").touch()

        response = client.get("/api/v1/datasets/browse/")

        assert response.status_code == 200
        assert response.json() == {
            "path": "",
            "absolute": str(audio_dir.resolve()),
            "parent": None,
            "directories": [
                {
                    "name": "Alpha",
                    "path": "Alpha",
                    "absolute": str(audio_dir.resolve() / "Alpha"),
                },
                {
                    "name": "zeta",
                    "path": "zeta",
                    "absolute": str(audio_dir.resolve() / "zeta"),
                },
            ],
        }

    def test_lists_nested_directory(self, client: TestClient, audio_dir: Path):
        nested = audio_dir / "sub" / "dir"
        (nested / "child").mkdir(parents=True)
        (nested / "file.txt").touch()

        response = client.get(
            "/api/v1/datasets/browse/", params={"path": "sub/dir"}
        )

        assert response.status_code == 200
        assert response.json() == {
            "path": "sub/dir",
            "absolute": str(nested.resolve()),
            "parent": "sub",
            "directories": [
                {
                    "name": "child",
                    "path": "sub/dir/child",
                    "absolute": str((nested / "child").resolve()),
                }
            ],
        }

    def test_rejects_escaping_paths(self, client: TestClient, audio_dir: Path):
        for path in ("..", "../outside"):
            response = client.get(
                "/api/v1/datasets/browse/", params={"path": path}
            )
            assert response.status_code == 400

    def test_rejects_symlink_escape(
        self, client: TestClient, audio_dir: Path, tmp_path: Path
    ):
        outside = tmp_path / "outside"
        outside.mkdir()
        (audio_dir / "escape").symlink_to(outside, target_is_directory=True)

        response = client.get(
            "/api/v1/datasets/browse/", params={"path": "escape"}
        )

        assert response.status_code == 400


class TestCompleteDatasetDirectories(_AuthenticatedDirectoryTests):
    def test_completes_case_insensitive_nested_prefix(
        self, client: TestClient, audio_dir: Path
    ):
        (audio_dir / "Birds" / "Night").mkdir(parents=True)
        (audio_dir / "Birds" / "Nest").mkdir()
        (audio_dir / "Other").mkdir()

        response = client.get(
            "/api/v1/datasets/complete/", params={"path": "birds/n"}
        )

        assert response.status_code == 200
        assert [entry["path"] for entry in response.json()] == [
            "Birds/Nest",
            "Birds/Night",
        ]

        response = client.get(
            "/api/v1/datasets/complete/",
            params={"path": "Birds/*ight"},
        )
        assert response.status_code == 200
        assert [entry["path"] for entry in response.json()] == ["Birds/Night"]

    def test_completion_is_confined_and_limited(
        self, client: TestClient, audio_dir: Path
    ):
        for index in range(21):
            (audio_dir / f"entry{index:02}").mkdir()

        response = client.get(
            "/api/v1/datasets/complete/", params={"path": ""}
        )
        assert response.status_code == 200
        assert len(response.json()) == 20

        response = client.get(
            "/api/v1/datasets/complete/", params={"path": "../"}
        )
        assert response.status_code == 400


class TestBrowseDatasetDirectoryEdgeCases(_AuthenticatedDirectoryTests):
    def test_symlink_escape_is_not_listed(
        self, client: TestClient, audio_dir: Path, tmp_path: Path
    ):
        outside = tmp_path / "outside"
        outside.mkdir()
        (audio_dir / "escape").symlink_to(outside, target_is_directory=True)
        (audio_dir / "inside").mkdir()

        response = client.get("/api/v1/datasets/browse/")

        names = [entry["name"] for entry in response.json()["directories"]]
        assert names == ["inside"]

    def test_rejects_nonexistent_directory(self, client: TestClient):
        response = client.get(
            "/api/v1/datasets/browse/", params={"path": "missing"}
        )

        assert response.status_code == 400

    def test_rejects_file_path(self, client: TestClient, audio_dir: Path):
        (audio_dir / "file.txt").touch()

        response = client.get(
            "/api/v1/datasets/browse/", params={"path": "file.txt"}
        )

        assert response.status_code == 400
