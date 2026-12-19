"""REST API routes for datasets."""

import asyncio
import datetime
import logging
from collections.abc import Sequence
from fnmatch import fnmatchcase
from io import StringIO
from pathlib import Path, PureWindowsPath
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import (
    BaseModel,
    DirectoryPath,
    Field,
    ValidationError,
    computed_field,
)
from soundevent.io.aoef import DatasetObject
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from whombat import api, exceptions, models, schemas
from whombat.core.db import exceptions as db_exceptions
from whombat.core.files import is_within_root, resolve_within_root
from whombat.core.storages import (
    LocalDatasetStorageConfig,
    StorageConfigurationError,
    StoragePermissionError,
    StorageUnavailableError,
    build_storage,
)
from whombat.filters.datasets import DatasetFilter
from whombat.routes.dependencies import Session, WhombatSettings
from whombat.routes.types import Limit, Offset
from whombat.schemas.dataset_import import DatasetImportReport

__all__ = [
    "dataset_router",
]

dataset_router = APIRouter()

logger = logging.getLogger(__name__)


class DatasetCreateFromDirectory(BaseModel):
    """Dataset creation request from the local-directory form."""

    name: str = Field(min_length=1)
    description: str | None = None
    audio_dir: Path
    include_subfolders: bool = True
    tag_recordings_by_folder: bool = False


class DatasetResponse(schemas.Dataset):
    """REST dataset with the local audio directory used by the web app."""

    @computed_field
    @property
    def audio_dir(self) -> Path | None:
        """Return the configured local storage root."""
        if (
            self.storage is None
            or self.storage.config.get("storage_type") != "local"
        ):
            return None

        base_dir = self.storage.config.get("base_dir")
        return Path(str(base_dir)) if base_dir is not None else None


class DatasetCreated(DatasetResponse):
    """REST dataset with a summary of the audio registered at creation."""

    registration: schemas.DatasetRegistrationSummary


class DatasetInfo(DatasetResponse):
    """REST dataset details with the current number of registered recordings."""

    recording_count: int


def _log_dataset_report(
    report: schemas.RegistrationReport | DatasetImportReport,
    *,
    dataset_uuid: UUID | None = None,
) -> None:
    """Log the failure summary followed by the affected recordings."""
    failures = report.failures
    if not failures:
        return

    if isinstance(report, DatasetImportReport):
        counts = report.counts
        logger.warning(
            "Dataset AOEF import: %d of %d recordings failed",
            counts.failures,
            counts.total,
        )
    else:
        counts = report.counts
        logger.warning(
            "Dataset %s registration: %s registered, %s duplicates, %s failed",
            dataset_uuid,
            counts.registered,
            counts.duplicates,
            counts.failures,
        )

    for failure in failures:
        filename = PureWindowsPath(failure.locator).name
        if isinstance(failure, schemas.RegistrationFailure):
            logger.info(
                "Dataset %s registration failed for %r at %s: %s. Error: %s",
                dataset_uuid,
                filename,
                failure.stage,
                failure.code,
                failure.error,
            )
        else:
            logger.info(
                "Dataset AOEF import failed for recording %s (%r): %s",
                failure.source_uuid,
                filename,
                type(failure.error).__name__,
            )


async def _with_recording_counts(
    session: Session, datasets: Sequence[schemas.Dataset]
) -> list[DatasetInfo]:
    if not datasets:
        return []

    result = await session.execute(
        select(
            models.DatasetRecording.dataset_id,
            func.count(models.DatasetRecording.recording_id),
        )
        .where(
            models.DatasetRecording.dataset_id.in_(
                [dataset.id for dataset in datasets]
            )
        )
        .group_by(models.DatasetRecording.dataset_id)
    )
    counts = {dataset_id: count for dataset_id, count in result.tuples()}
    return [
        DatasetInfo.model_validate(
            {**vars(dataset), "recording_count": counts.get(dataset.id, 0)}
        )
        for dataset in datasets
    ]


def _browse_directories(
    root: Path, path: str
) -> tuple[Path, Path, list[schemas.DatasetDirectory]] | str:
    """List the child directories of ``path`` inside ``root``.

    Returns an error message when ``path`` is not a directory. Raises
    ``PathOutsideRootError`` when ``path`` resolves outside ``root``,
    including through ``..`` segments or symbolic links.
    """
    root = root.expanduser().resolve()
    requested = Path(path).expanduser()
    candidate = requested if requested.is_absolute() else root / requested
    directory = resolve_within_root(candidate, root)
    if not directory.is_dir():
        return "Path is not an existing directory"
    directories = sorted(
        (
            schemas.DatasetDirectory(
                name=child.name,
                path=child.relative_to(root).as_posix(),
                absolute=str(child),
            )
            for child in directory.iterdir()
            if child.is_dir() and is_within_root(child, root)
        ),
        key=lambda child: child.name.casefold(),
    )
    return directory, root, directories


@dataset_router.get(
    "/browse/",
    response_model=schemas.DatasetDirectoryBrowse,
)
async def browse_dataset_directories(
    settings: WhombatSettings,
    path: str = "",
):
    """Browse directories within the configured audio directory."""
    try:
        result = await asyncio.to_thread(
            _browse_directories, settings.audio_dir, path
        )
    except (exceptions.PathOutsideRootError, OSError, RuntimeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        logger.exception("Unexpected dataset directory browse failure")
        raise HTTPException(
            status_code=500, detail="Could not browse dataset directories"
        ) from error
    if isinstance(result, str):
        raise HTTPException(status_code=400, detail=result)
    directory, root, directories = result

    relative_path = directory.relative_to(root).as_posix()
    if relative_path == ".":
        relative_path = ""
    parent = (
        directory.parent.relative_to(root).as_posix()
        if directory != root
        else None
    )
    if parent == ".":
        parent = ""
    return schemas.DatasetDirectoryBrowse(
        path=relative_path,
        absolute=str(directory),
        parent=parent,
        directories=directories,
    )


@dataset_router.get(
    "/complete/",
    response_model=list[schemas.DatasetDirectory],
)
async def complete_dataset_directories(
    settings: WhombatSettings,
    path: str = "",
):
    """Complete a partial directory path within the audio root."""
    normalized = path.replace("\\", "/")
    if normalized.endswith("/"):
        parent, prefix = normalized.rstrip("/"), ""
    else:
        parent, _, prefix = normalized.rpartition("/")

    try:
        result = await asyncio.to_thread(
            _browse_directories, settings.audio_dir, parent
        )
    except (exceptions.PathOutsideRootError, OSError, RuntimeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        logger.exception("Unexpected dataset directory completion failure")
        raise HTTPException(
            status_code=500, detail="Could not complete dataset directories"
        ) from error
    if isinstance(result, str):
        raise HTTPException(status_code=400, detail=result)

    _, _, directories = result
    prefix = prefix.casefold()
    return [
        directory
        for directory in directories
        if (
            fnmatchcase(directory.name.casefold(), prefix)
            if any(character in prefix for character in "*?")
            else directory.name.casefold().startswith(prefix)
        )
    ][:20]


@dataset_router.get(
    "/detail/",
    response_model=DatasetInfo,
)
async def get_dataset(
    session: Session,
    dataset_uuid: UUID,
):
    """Get a dataset by UUID."""
    dataset = await api.datasets.get(session, dataset_uuid)
    return (await _with_recording_counts(session, [dataset]))[0]


@dataset_router.get(
    "/",
    response_model=schemas.Page[DatasetInfo],
)
async def get_datasets(
    session: Session,
    filter: Annotated[
        DatasetFilter,  # type: ignore
        Depends(DatasetFilter),
    ],
    limit: Limit = 10,
    offset: Offset = 0,
):
    """Get a page of datasets."""
    datasets, total = await api.datasets.get_many(
        session,
        limit=limit,
        offset=offset,
        filters=[filter],
    )

    return schemas.Page(
        items=await _with_recording_counts(session, datasets),
        total=total,
        offset=offset,
        limit=limit,
    )


@dataset_router.post(
    "/",
    response_model=DatasetCreated,
)
async def create_dataset(
    session: Session,
    dataset: schemas.DatasetCreate | DatasetCreateFromDirectory,
):
    """Create a dataset and register discovered audio files."""
    if isinstance(dataset, DatasetCreateFromDirectory):
        try:
            storage = schemas.DatasetStorageCreate(
                config={
                    "storage_type": "local",
                    "schema_version": 1,
                    "base_dir": dataset.audio_dir,
                },
                secrets=None,
            )
        except ValidationError as error:
            raise HTTPException(
                422, "Dataset audio directory must be absolute"
            ) from error
    else:
        storage = dataset.storage

    try:
        created, report = await api.datasets.create_and_register_recordings(
            session,
            name=dataset.name,
            description=dataset.description,
            storage=storage,
            include_subfolders=dataset.include_subfolders,
            tag_recordings_by_folder=dataset.tag_recordings_by_folder,
        )
    except StoragePermissionError as error:
        raise HTTPException(403, "Dataset storage access denied") from error
    except StorageUnavailableError as error:
        raise HTTPException(503, "Dataset storage unavailable") from error

    await session.commit()
    _log_dataset_report(report, dataset_uuid=created.uuid)
    return DatasetCreated.model_validate(
        {
            **vars(created),
            "registration": schemas.DatasetRegistrationSummary.from_report(
                report
            ),
        }
    )


@dataset_router.post(
    "/storage/check/",
    response_model=schemas.DatasetStorageCheckResult,
)
async def check_dataset_storage(
    storage: schemas.DatasetStorageCreate,
) -> schemas.DatasetStorageCheckResult:
    """Check storage read access without creating or saving a dataset."""
    try:
        backend = build_storage(storage.config, secrets=storage.secrets)
    except StorageConfigurationError:
        raise HTTPException(422, "Invalid storage configuration") from None

    status = await run_in_threadpool(backend.check_status)
    return schemas.DatasetStorageCheckResult(healthy=status.healthy)


@dataset_router.patch(
    "/detail/",
    response_model=DatasetResponse,
)
async def update_dataset(
    session: Session,
    dataset_uuid: UUID,
    data: schemas.DatasetUpdate,
):
    """Update a dataset."""
    dataset = await api.datasets.get(session, dataset_uuid)
    updated = await api.datasets.update(session, dataset, data)
    await session.commit()
    return DatasetResponse.model_validate(updated)


@dataset_router.get(
    "/detail/state/",
    response_model=list[schemas.DatasetFile],
)
async def get_file_state(
    session: Session,
    dataset_uuid: UUID,
):
    """Get the status of the files in a dataset."""
    dataset = await api.datasets.get(session, dataset_uuid)
    return await api.datasets.get_state(session, dataset)


@dataset_router.delete(
    "/detail/",
    response_model=DatasetResponse,
)
async def delete_dataset(
    session: Session,
    dataset_uuid: UUID,
):
    """Delete a dataset."""
    dataset = await api.datasets.get(session, dataset_uuid)

    try:
        deleted = await api.datasets.delete(session, dataset)
    except IntegrityError as error:
        raise db_exceptions.DataIntegrityError(
            "Cannot delete this dataset because it is currently in use. "
            "This dataset may be associated with active annotation projects "
            "or other processes. Please ensure that the dataset is not being "
            "used in any active tasks before attempting to delete it."
        ) from error

    await session.commit()
    return DatasetResponse.model_validate(deleted)


@dataset_router.get(
    "/detail/download/json/",
    response_model=DatasetObject,
)
async def download_dataset_json(
    session: Session,
    dataset_uuid: UUID,
):
    """Export a dataset."""
    whombat_dataset = await api.datasets.get(session, dataset_uuid)
    obj = await api.datasets.export_dataset(session, whombat_dataset)
    filename = f"{whombat_dataset.name}_{obj.created_on.isoformat()}.json"
    return Response(
        obj.model_dump_json(),
        media_type="application/json",
        status_code=200,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@dataset_router.get("/detail/download/csv/")
async def download_dataset_csv(
    session: Session,
    dataset_uuid: UUID,
):
    """Export the dataset recordings in csv format."""
    dataset = await api.datasets.get(session, dataset_uuid)
    df = await api.datasets.to_dataframe(session, dataset)
    buffer = StringIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)
    filename = f"{dataset.name}_{datetime.datetime.now()}.csv"
    return StreamingResponse(
        buffer,
        media_type="text/csv",
        status_code=200,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@dataset_router.post(
    "/import/",
    response_model=DatasetResponse,
)
async def import_dataset(
    session: Session,
    settings: WhombatSettings,
    dataset: UploadFile,
    audio_dir: Annotated[DirectoryPath, Body()],
):
    """Import a dataset from the selected local audio directory."""
    root = audio_dir.resolve()
    if not root.is_relative_to(settings.audio_dir.resolve()):
        raise HTTPException(
            422, "Dataset directory must be inside the configured audio root"
        )
    report = await api.datasets.import_dataset(
        session,
        dataset.file,
        storage_config=LocalDatasetStorageConfig(base_dir=root),
    )
    _log_dataset_report(report)
    if report.dataset is None:
        raise exceptions.DataFormatError(
            "No recordings could be imported", format="aoef-dataset"
        )
    await session.commit()
    return DatasetResponse.model_validate(report.dataset)
