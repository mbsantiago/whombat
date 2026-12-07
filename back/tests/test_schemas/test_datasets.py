"""Dataset response schema tests."""

from sqlalchemy.ext.asyncio import AsyncSession

from whombat import models, schemas


class TestDataset:
    async def test_storage_replaces_legacy_audio_dir(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> None:
        row = await session.get(models.Dataset, dataset.id)
        assert row is not None

        result = schemas.Dataset.model_validate(row).model_dump(mode="json")

        assert "audio_dir" not in result
        assert dataset.storage is not None
        assert result["storage"]["config"]["storage_type"] == "local"
        assert result["storage"]["config"]["base_dir"] == str(
            dataset.storage.config["base_dir"]
        )
        assert "secrets" not in result["storage"]
        assert "storage_type" not in result["storage"]
