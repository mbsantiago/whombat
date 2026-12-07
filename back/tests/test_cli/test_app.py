"""Tests for the top-level CLI configuration option."""

import asyncio
import json
from importlib import import_module

import pytest
from cryptography.fernet import Fernet

from whombat import api, models
from whombat.cli.app import app as cli
from whombat.core.encryption import decrypt
from whombat.system.settings import Settings


class TestHelp:
    def test_root_help_explains_default_launch(self, capsys):
        """New users can discover how to start the web app."""
        with pytest.raises(SystemExit) as result:
            cli(["--help"])
        assert result.value.code == 0
        output = capsys.readouterr().out
        assert "Run whombat on its own to start the web app" in output
        assert "Keep this terminal open" in output


class TestConfiguration:
    def test_explicit_config_selects_user_database(
        self, database_url, capsys, tmp_path, monkeypatch
    ):
        """Listing users reads the database selected by the root option."""

        async def populate():
            async with api.create_session(db_url=database_url) as session:
                await api.users.create(
                    session,
                    username="selected",
                    email="selected@example.com",
                    password="initial",
                )
                await session.commit()

        asyncio.run(populate())
        config = tmp_path / "whombat.json"
        config.write_text(Settings(db_url=str(database_url)).model_dump_json())
        module = import_module("whombat.cli.common")
        monkeypatch.setattr(
            module,
            "get_settings",
            lambda: Settings(db_url="sqlite+aiosqlite://"),
        )
        with pytest.raises(SystemExit) as result:
            cli(
                [
                    "users",
                    "list",
                    "--config-path",
                    str(config),
                    "--format",
                    "json",
                ]
            )
        assert result.value.code == 0
        assert (
            json.loads(capsys.readouterr().out)[0]["email"]
            == "selected@example.com"
        )

    def test_rotate_storage_secrets_command_reports_success(
        self, database_url, capsys, tmp_path
    ):
        config = tmp_path / "whombat.json"
        config.write_text(Settings(db_url=str(database_url)).model_dump_json())

        with pytest.raises(SystemExit) as result:
            cli(
                [
                    "datasets",
                    "rotate-storage-secrets",
                    "--config-path",
                    str(config),
                ]
            )

        assert result.value.code == 0
        assert json.loads(capsys.readouterr().out) == {
            "rotated": 0,
            "skipped_null": 0,
            "failed": 0,
            "failures": [],
        }

    def test_rotate_storage_secrets_commits_successful_rows_on_partial_failure(
        self, database_url, capsys, tmp_path, monkeypatch
    ):
        old_key = Fernet.generate_key().decode()
        new_key = Fernet.generate_key().decode()
        monkeypatch.setenv(
            "WHOMBAT_ENCRYPTION_KEYS", json.dumps([new_key, old_key])
        )
        valid_plaintext = b'{"token":"private-token"}'
        valid_ciphertext = (
            Fernet(old_key.encode()).encrypt(valid_plaintext).decode()
        )
        invalid_ciphertext = "private-invalid-ciphertext"

        async def populate():
            async with api.create_session(db_url=database_url) as session:
                datasets = [
                    await api.datasets.create(
                        session,
                        name=name,
                        storage={
                            "storage_type": "local",
                            "schema_version": 1,
                            "base_dir": str(tmp_path),
                        },
                    )
                    for name in ("valid rotation", "invalid rotation")
                ]
                rows = [
                    await session.get(models.DatasetStorage, dataset.id)
                    for dataset in datasets
                ]
                first_row, second_row = rows
                assert first_row is not None
                assert second_row is not None
                first_row.secrets = valid_ciphertext
                second_row.secrets = invalid_ciphertext
                await session.commit()
                return [dataset.id for dataset in datasets]

        dataset_ids = asyncio.run(populate())
        config = tmp_path / "whombat.json"
        config.write_text(Settings(db_url=str(database_url)).model_dump_json())

        with pytest.raises(SystemExit) as result:
            cli(
                [
                    "datasets",
                    "rotate-storage-secrets",
                    "--config-path",
                    str(config),
                ]
            )

        assert result.value.code == 1
        output = capsys.readouterr().out
        report = json.loads(output)
        assert report["rotated"] == 1
        assert report["failed"] == 1
        assert report["failures"] == [
            {"dataset_id": dataset_ids[1], "code": "rotation_failed"}
        ]
        assert "private-token" not in output
        assert valid_ciphertext not in output
        assert invalid_ciphertext not in output

        monkeypatch.setenv("WHOMBAT_ENCRYPTION_KEYS", json.dumps([new_key]))

        async def verify_committed_rows():
            async with api.create_session(db_url=database_url) as session:
                valid_row = await session.get(
                    models.DatasetStorage, dataset_ids[0]
                )
                invalid_row = await session.get(
                    models.DatasetStorage, dataset_ids[1]
                )
                assert valid_row is not None and valid_row.secrets is not None
                assert invalid_row is not None
                assert decrypt(valid_row.secrets) == valid_plaintext
                assert invalid_row.secrets == invalid_ciphertext

        asyncio.run(verify_committed_rows())

    def test_explicit_config_selects_web_server_port(
        self, tmp_path, monkeypatch
    ):
        """The no-command invocation launches on the configured port."""
        module = import_module("whombat.cli.app")
        config = tmp_path / "whombat.json"
        config.write_text(Settings(port=8123).model_dump_json())
        monkeypatch.setattr(
            import_module("whombat.cli.common"),
            "get_settings",
            lambda: Settings(port=5000),
        )
        calls = []
        monkeypatch.setattr(
            module.uvicorn,
            "run",
            lambda *_args, **kwargs: calls.append(kwargs),
        )
        with pytest.raises(SystemExit) as result:
            cli(["--config-path", str(config)])
        assert result.value.code == 0
        assert calls[0]["port"] == 8123
