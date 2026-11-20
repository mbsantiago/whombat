"""API functions for interacting with datasets."""

import datetime
import uuid
from collections.abc import Mapping
from math import isfinite
from pathlib import Path
from typing import BinaryIO, Sequence

import pandas as pd
from pydantic import BaseModel
from soundevent import data
from soundevent.io.aoef import AOEFObject, to_aeof
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api import common
from whombat.api.common import (
    BaseAPI,
    create_objects_without_duplicates,
    get_or_create_object,
)
from whombat.api.io import aoef
from whombat.api.recordings import recordings
from whombat.core import files
from whombat.core.metadata import scan_recordings_metadata
from whombat.core.storages import DatasetStorage as StorageBackend
from whombat.core.storages import build_storage
from whombat.core.storages.exceptions import StorageConfigurationError
from whombat.exceptions import InvalidAudioFileError
from whombat.filters.base import Filter
from whombat.filters.recordings import DatasetFilter
from whombat.system import get_settings

__all__ = [
    "DatasetAPI",
    "datasets",
]


class DatasetAPI(
    BaseAPI[
        uuid.UUID,
        models.Dataset,
        schemas.Dataset,
        schemas.DatasetCreate,
        schemas.DatasetUpdate,
    ]
):
    _model = models.Dataset
    _schema = schemas.Dataset

    @staticmethod
    def _build_storage_from_row(row: models.DatasetStorage) -> StorageBackend:
        if row.config.get("storage_type") != row.storage_type:
            raise StorageConfigurationError(
                "Stored dataset storage type does not match its config"
            )
        return build_storage(row.config)

    async def get_storage(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> StorageBackend:
        """Load the dataset's configured backend from the database."""
        row = await common.get_object(
            session,
            models.DatasetStorage,
            models.DatasetStorage.dataset_id == dataset.id,
        )
        return self._build_storage_from_row(row)

    async def update_storage_config(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        config: BaseModel | Mapping[str, object],
    ) -> StorageBackend:
        """Validate and persist a replacement config in the caller's session.

        A complete, valid replacement can also repair an inconsistent stored
        config while regular storage reads report the inconsistency.
        """
        row = await common.get_object(
            session,
            models.DatasetStorage,
            models.DatasetStorage.dataset_id == dataset.id,
        )
        try:
            storage = self._build_storage_from_row(row)
        except StorageConfigurationError:
            storage = build_storage(config)
        storage.update_config(config)
        replacement = storage.config.model_dump(mode="json")
        row.storage_type = replacement["storage_type"]
        row.config = replacement
        await session.flush()
        return storage

    async def update(
        self,
        session: AsyncSession,
        obj: schemas.Dataset,
        data: schemas.DatasetUpdate,
    ) -> schemas.Dataset:
        """Update a dataset.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The dataset to update.
        data
            The data to update the dataset with.

        Returns
        -------
        dataset : schemas.Dataset

        Raises
        ------
        whombat.exceptions.NotFoundError
            If no dataset with the given UUID exists.
        """
        return await super().update(session, obj, data)

    async def get_by_audio_dir(
        self,
        session: AsyncSession,
        audio_dir: Path,
    ) -> schemas.Dataset:
        """Get a dataset by audio directory.

        Parameters
        ----------
        session
            The database session to use.
        audio_dir
            The audio directory of the dataset to get.

        Returns
        -------
        dataset : schemas.Dataset

        Raises
        ------
        whombat.exceptions.NotFoundError
            If no dataset with the given audio directory exists.
        """
        dataset = await common.get_object(
            session,
            models.Dataset,
            models.Dataset.audio_dir == audio_dir,
        )
        return self._schema.model_validate(dataset)

    async def get_by_name(
        self,
        session: AsyncSession,
        name: str,
    ) -> schemas.Dataset:
        """Get a dataset by name.

        Parameters
        ----------
        session
            The database session to use.
        name
            The name of the dataset to get.

        Returns
        -------
        dataset : schemas.Dataset

        Raises
        ------
        whombat.exceptions.NotFoundError
            If no dataset with the given name exists.
        """
        dataset = await common.get_object(
            session,
            models.Dataset,
            models.Dataset.name == name,
        )
        return self._schema.model_validate(dataset)

    async def register_recording(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        locator: str,
        *,
        date: datetime.date | None = None,
        time: datetime.time | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        time_expansion: float = 1.0,
        rights: str | None = None,
    ) -> schemas.Recording:
        """Register one locator and return its global recording identity."""
        if not isfinite(time_expansion) or time_expansion <= 0:
            raise ValueError("time_expansion must be positive and finite")

        storage = await self.get_storage(session, dataset)
        normalized = storage.normalize_locator(locator)

        async with session.begin_nested():
            with storage.open_recording(normalized) as fp:
                recording = await recordings.create_from_file(
                    session,
                    fp,
                    date=date,
                    time=time,
                    latitude=latitude,
                    longitude=longitude,
                    time_expansion=time_expansion,
                    rights=rights,
                )

            await get_or_create_object(
                session,
                model=models.DatasetRecording,
                condition=tuple_(
                    models.DatasetRecording.dataset_id,
                    models.DatasetRecording.recording_id,
                )
                == (dataset.id, recording.id),
                data={
                    "dataset_id": dataset.id,
                    "recording_id": recording.id,
                    "path": normalized,
                },
            )
        return recording

    async def register_recordings(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        locators: Sequence[str],
    ) -> schemas.RegistrationReport:
        """Register locators independently, preserving each category's input order."""
        storage = await self.get_storage(session, dataset)
        report = schemas.RegistrationReport()
        normalized_locators = [
            storage.normalize_locator(locator) for locator in locators
        ]
        results = scan_recordings_metadata(storage, normalized_locators)

        recording_data = []
        recording_mapping = {}
        for result in results:
            if not result.metadata:
                error = result.error or InvalidAudioFileError(
                    f"Failed to read audio file: {result.locator}"
                )
                report.add_failure(locator=result.locator, error=error)
                continue

            metadata = schemas.RecordingCreate.from_metadata(result.metadata)
            recording_mapping[metadata.hash] = result.locator
            recording_data.append(metadata.model_dump(mode="json"))

        recs = await recordings.create_many(session, recording_data)

        binding_data = [
            {
                "dataset_id": dataset.id,
                "recording_id": rec.id,
                "path": recording_mapping[rec.hash],
            }
            for rec in recs
        ]
        binding_mapping = {rec.id: rec for rec in recs}

        created = await create_objects_without_duplicates(
            session,
            model=models.DatasetRecording,
            data=binding_data,
            key=lambda obj: (obj["dataset_id"], obj["recording_id"]),
            key_column=tuple_(
                models.DatasetRecording.dataset_id,
                models.DatasetRecording.recording_id,
            ),
            return_all=True,
        )

        for binding in created:
            report.record_binding(
                locator=binding.path,
                recording=binding_mapping[binding.recording_id],
            )

        return report

    async def scan_and_register_recordings(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> schemas.RegistrationReport:
        """Discover local audio in lexical order and register each locator."""
        storage = await self.get_storage(session, dataset)
        return await self.register_recordings(
            session, dataset, sorted(storage.list_locators())
        )

    async def remove_recording(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        locator: str,
    ) -> schemas.Recording:
        """Remove one binding and prune unreferenced metadata at its last link."""
        storage = await self.get_storage(session, dataset)
        relative = storage.normalize_locator(locator)
        binding = await session.scalar(
            select(models.DatasetRecording).where(
                models.DatasetRecording.dataset_id == dataset.id,
                models.DatasetRecording.path == Path(relative),
            )
        )
        if binding is None:
            raise exceptions.NotFoundError(
                "Dataset recording binding not found"
            )
        recording = await session.get(models.Recording, binding.recording_id)
        if recording is None:
            raise exceptions.NotFoundError("Recording not found")
        result = schemas.Recording.model_validate(recording)
        await session.delete(binding)
        await session.flush()
        return result

    async def get_recordings(
        self,
        session: AsyncSession,
        obj: schemas.Dataset,
        *,
        limit: int = 1000,
        offset: int = 0,
        filters: Sequence[Filter] | None = None,
        sort_by: str | None = "-created_on",
    ) -> tuple[list[schemas.Recording], int]:
        """Get all recordings of a dataset.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The ID of the dataset to get the recordings of.
        limit
            The maximum number of recordings to return, by default 1000.
            If set to -1, all recordings will be returned.
        offset
            The number of recordings to skip, by default 0.
        filters
            A list of filters to apply to the query, by default None.
        sort_by
            The column to sort the recordings by, by default None.

        Returns
        -------
        recordings : list[schemas.DatasetRecording]
        count : int
            The total number of recordings in the dataset.
        """
        database_recordings, count = await common.get_objects(
            session,
            models.Recording,
            limit=limit,
            offset=offset,
            filters=[
                DatasetFilter(eq=obj.uuid),
                *(filters or []),
            ],
            sort_by=sort_by,
        )
        return [
            schemas.Recording.model_validate(x) for x in database_recordings
        ], count

    async def get_state(
        self,
        session: AsyncSession,
        obj: schemas.Dataset,
        audio_dir: Path | None = None,
    ) -> list[schemas.DatasetFile]:
        """Compute the state of the dataset recordings.

        The dataset directory is scanned for audio files and compared to the
        registered dataset recordings in the database. The following states are
        possible:

        - ``missing``: A file is registered in the database and but is missing.

        - ``registered``: A file is registered in the database and is present.

        - ``unregistered``: A file is not registered in the database but is
            present in the dataset directory.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The dataset to get the state of.
        audio_dir
            The root audio directory, by default None. If None, the root audio
            directory from the settings will be used.

        Returns
        -------
        files : list[schemas.DatasetFile]
        """
        if audio_dir is None:
            audio_dir = get_settings().audio_dir

        # Get the files in the dataset directory.
        file_list = files.get_audio_files_in_folder(
            audio_dir / obj.audio_dir,
            relative=True,
        )

        # NOTE: Better to use this query than reusing the get_recordings
        # function because we don't need to retrieve all information about the
        # recordings.
        query = select(models.DatasetRecording.path).where(
            models.DatasetRecording.dataset_id == obj.id
        )
        result = await session.execute(query)
        db_files = [Path(path) for path in result.scalars().all()]

        existing_files = set(file_list) & set(db_files)
        missing_files = set(db_files) - set(file_list)
        unregistered_files = set(file_list) - set(db_files)

        ret = []
        for path in existing_files:
            ret.append(
                schemas.DatasetFile(
                    path=path,
                    state=schemas.FileState.REGISTERED,
                )
            )

        for path in missing_files:
            ret.append(
                schemas.DatasetFile(
                    path=path,
                    state=schemas.FileState.MISSING,
                )
            )

        for path in unregistered_files:
            ret.append(
                schemas.DatasetFile(
                    path=path,
                    state=schemas.FileState.UNREGISTERED,
                )
            )

        return ret

    async def from_soundevent(
        self,
        session: AsyncSession,
        data: data.Dataset,
        dataset_audio_dir: Path,
    ) -> schemas.Dataset:
        """Reject legacy imports until storage-backed import is implemented."""
        del session, data, dataset_audio_dir
        raise NotImplementedError(
            "Dataset import is deferred until storage-backed import is rebuilt"
        )

    async def to_soundevent(
        self,
        session: AsyncSession,
        obj: schemas.Dataset,
        audio_dir: Path | None = None,
    ) -> data.Dataset:
        """Create a soundevent dataset from a dataset.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The dataset.
        audio_dir
            The root audio directory, by default None. If None, the root audio
            directory from the settings will be used.

        Returns
        -------
        dataset : soundevent.Dataset
            The soundevent dataset.
        """
        if audio_dir is None:
            audio_dir = get_settings().audio_dir

        recs, _ = await self.get_recordings(session, obj, limit=-1)

        soundevent_recordings = [
            recordings.to_soundevent(r, audio_dir=audio_dir) for r in recs
        ]

        return data.Dataset(
            uuid=obj.uuid,
            name=obj.name,
            description=obj.description,
            created_on=obj.created_on,
            recordings=soundevent_recordings,
        )

    async def create(
        self,
        session: AsyncSession,
        name: str,
        storage: schemas.DatasetStorageCreate,
        description: str | None = None,
        **kwargs,
    ) -> schemas.Dataset:
        """Create a dataset.

        Persist the dataset and its storage configuration in the caller's
        session. Recordings are registered separately.

        Parameters
        ----------
        session
            The database session to use.
        name
            The name of the dataset.
        storage
            The storage configuration of the dataset.
        description
            The description of the dataset, by default None.
        **kwargs
            Additional keyword arguments to pass to the creation function.

        Returns
        -------
        dataset : schemas.Dataset

        Raises
        ------
        ValueError
            If a dataset with the given name already exists.
        pydantic.ValidationError
            If the storage configuration is invalid.
        """
        # Validate the creation data.
        data = schemas.DatasetCreate(
            name=name,
            description=description,
            storage=storage,
        )

        storage_config = data.storage.to_config()

        db_obj = await common.create_object(
            session,
            models.Dataset,
            name=data.name,
            description=data.description,
            audio_dir=Path(),
            **kwargs,
        )
        await common.create_object(
            session,
            models.DatasetStorage,
            dataset_id=db_obj.id,
            storage_type=data.storage.storage_type,
            config=storage_config.model_dump(mode="json"),
        )
        await session.refresh(db_obj, ["storage"])
        obj = self._schema.model_validate(db_obj)
        self._update_cache(obj)
        return obj

    async def to_dataframe(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
    ) -> pd.DataFrame:
        """Convert a dataset to a pandas DataFrame.

        Generates a DataFrame containing information about the recordings in
        the dataset. The DataFrame includes the following columns: 'uuid',
        'hash', 'path', 'samplerate', 'duration', 'channels', 'time_expansion',
        'date', 'time', 'latitude', 'longitude', 'rights'.

        Owners, tags, and features receive special treatment. Owners are
        concatenated into a string with the format 'user1:user2:user3'. Each
        tag is added as a column with the name 'tag_<key>', and features as
        'feature_<name>'.

        Parameters
        ----------
        session
            The database session to use.
        dataset
            The dataset to convert to a DataFrame.

        Returns
        -------
        df : pandas.DataFrame
            The dataset as a DataFrame.

        Notes
        -----
        The encoding of the dataset as a DataFrame is not lossless. Notes are
        excluded from the DataFrame, and there is no way to recover all owner
        information from the concatenated string of usernames. For full dataset
        recovery, use the `to_soundevent` method instead, returning a sound
        event dataset that can be exported to a JSON file and later imported,
        recovering all information.
        """
        recordings, _ = await self.get_recordings(session, dataset, limit=-1)
        return pd.DataFrame(
            [
                dict(
                    uuid=rec.uuid,
                    hash=rec.hash,
                    path=(
                        rec.path.relative_to(dataset.audio_dir)
                        if rec.path is not None
                        else None
                    ),
                    samplerate=rec.samplerate,
                    duration=rec.duration,
                    channels=rec.channels,
                    time_expansion=rec.time_expansion,
                    date=rec.date,
                    time=rec.time,
                    latitude=rec.latitude,
                    longitude=rec.longitude,
                    rights=rec.rights,
                    owners=":".join(
                        [
                            owner.name if owner.name else owner.username
                            for owner in rec.owners
                        ]
                    ),
                    **{f"tag_{tag.key}": tag.value for tag in rec.tags},
                    **{
                        f"feature_{feature.name}": feature.value
                        for feature in rec.features
                    },
                )
                for rec in recordings
            ]
        )

    async def import_dataset(
        self,
        session: AsyncSession,
        dataset: Path | BinaryIO | str,
        dataset_audio_dir: Path,
        audio_dir: Path | None = None,
    ) -> schemas.Dataset:
        db_dataset = await aoef.import_dataset(
            session,
            dataset,
            dataset_dir=dataset_audio_dir,
            audio_dir=audio_dir or Path.cwd(),
        )
        await session.commit()
        await session.refresh(db_dataset)
        return self._schema.model_validate(db_dataset)

    async def export_dataset(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        audio_dir: Path | None = None,
    ) -> AOEFObject:
        if audio_dir is None:
            audio_dir = get_settings().audio_dir

        dataset_audio_dir = audio_dir / dataset.audio_dir

        soundevent_dataset = await self.to_soundevent(
            session,
            dataset,
            audio_dir=audio_dir,
        )
        return to_aeof(soundevent_dataset, audio_dir=dataset_audio_dir)


datasets = DatasetAPI()
