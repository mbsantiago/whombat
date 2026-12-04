import json
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from whombat import api, schemas
from whombat.api.io.aoef import import_evaluation_set
from whombat.core.storages import LocalDatasetStorageConfig


class TestImportEvaluationSet:
    async def test_imports_unchanged_legacy_references_with_dataset_report(
        self,
        session: AsyncSession,
        example_data_path: Path,
        example_audio_dir: Path,
        example_dataset_path: Path,
        user: schemas.SimpleUser,
    ) -> None:
        report = await api.datasets.import_dataset(
            session,
            example_dataset_path,
            storage_config=LocalDatasetStorageConfig(
                base_dir=example_audio_dir
            ),
        )
        assert report.dataset is not None
        source = json.loads(
            (example_data_path / "example_evaluation_set.json").read_text()
        )

        imported = await import_evaluation_set(
            session,
            source,
            task="Sound Event Detection",
            imported_by=user,
            dataset_import=report,
        )
        evaluation_set = await api.evaluation_sets.get(session, imported.uuid)
        annotations, count = await api.evaluation_sets.get_clip_annotations(
            session, evaluation_set, limit=-1
        )
        assert count == len(source["data"]["clip_annotations"]) > 0
        assert {str(ann.uuid) for ann in annotations} == {
            ann["uuid"] for ann in source["data"]["clip_annotations"]
        }
