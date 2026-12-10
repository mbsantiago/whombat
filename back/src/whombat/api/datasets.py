"""API functions for interacting with datasets."""

import datetime
import json
import uuid
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from io import BytesIO
from math import isfinite
from pathlib import Path, PureWindowsPath
from typing import Any, BinaryIO, Sequence

import pandas as pd
from pydantic import (
    BaseModel,
    SecretStr,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    model_serializer,
)
from soundevent import data
from soundevent.io.aoef import AOEFObject, to_aeof
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api import common
from whombat.api.annotation_project_sources import assert_bindings_unpinned
from whombat.api.common import BaseAPI
from whombat.api.io.aoef import datasets as aoef_datasets
from whombat.api.recordings import recordings
from whombat.core.audio.exceptions import InvalidAudioFileError
from whombat.core.db import exceptions as db_exceptions
from whombat.core.db.create import (
    create_objects_without_duplicates,
    get_or_create_object,
)
from whombat.core.db.delete import delete_object
from whombat.core.encryption import (
    EncryptionConfigurationError,
    decrypt,
    encrypt,
)
from whombat.core.metadata import (
    scan_recording_metadata,
    scan_recordings_metadata,
)
from whombat.core.storages import DatasetStorage as StorageBackend
from whombat.core.storages import (
    InvalidLocatorError,
    LocalDatasetStorageConfig,
    StorageConfigurationError,
    StorageError,
    build_storage,
    build_storage_with_encrypted_secrets,
)
from whombat.filters.base import Filter
from whombat.filters.recordings import DatasetFilter
from whombat.schemas.dataset_import import DatasetImportReport

__all__ = [
    "DatasetAPI",
    "StorageSecretRotationFailure",
    "StorageSecretRotationReport",
    "datasets",
]


def _encrypt_storage_secrets(
    secrets: BaseModel | Mapping[str, object] | None,
) -> str | None:
    if secrets is None:
        return None
    values = dict(secrets)
    normalized = {
        key: value.get_secret_value()
        if isinstance(value, SecretStr)
        else value
        for key, value in values.items()
    }
    return encrypt(json.dumps(normalized, ensure_ascii=False).encode("utf-8"))


class _DatasetAOEFObject(AOEFObject):
    """Temporary workaround for portable dataset locator serialization.

    Remove this class when the dataset import/export implementation is
    redesigned to handle portable locators directly.
    """

    @model_serializer(mode="wrap")
    def serialize_portable_locators(
        self,
        handler: SerializerFunctionWrapHandler,
        info: SerializationInfo,
    ) -> Any:
        """Serialize dataset locators with portable POSIX separators."""
        document = handler(self)
        if info.mode != "json":
            return document

        dataset = document["data"]
        if dataset.get("collection_type") != "dataset":
            return document

        for recording in dataset.get("recordings", []):
            recording["path"] = recording["path"].replace("\\", "/")
        return document


@dataclass(frozen=True)
class StorageSecretRotationFailure:
    """Safe identifier and status for one failed credential rotation."""

    dataset_id: int
    code: str = "rotation_failed"


@dataclass(frozen=True)
class StorageSecretRotationReport:
    """Summary of encrypted dataset credential rotation."""

    rotated: int
    skipped_null: int
    failures: list[StorageSecretRotationFailure]

    @property
    def failed(self) -> int:
        """Number of rows that could not be rotated."""
        return len(self.failures)

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible, credential-free representation."""
        return {
            "rotated": self.rotated,
            "skipped_null": self.skipped_null,
            "failed": self.failed,
            "failures": [asdict(failure) for failure in self.failures],
        }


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

    async def delete(
        self,
        session: AsyncSession,
        obj: schemas.Dataset,
    ) -> schemas.Dataset:
        """Delete a dataset unless annotation projects use its bindings.

        Raises
        ------
        DataIntegrityError
            If an annotation project pins a binding of the dataset as a
            recording source.
        """
        await assert_bindings_unpinned(session, obj.id)
        return await super().delete(session, obj)

    async def rotate_storage_secrets(
        self, session: AsyncSession
    ) -> StorageSecretRotationReport:
        """Re-encrypt stored credentials with the primary configured key.

        The caller owns the transaction and decides whether to commit. Failed
        rows remain unchanged and are reported using only their dataset IDs.
        """
        rows = (
            await session.scalars(
                select(models.DatasetStorage).order_by(
                    models.DatasetStorage.dataset_id
                )
            )
        ).all()
        rotated = 0
        skipped_null = 0
        failures: list[StorageSecretRotationFailure] = []

        for row in rows:
            if row.secrets is None:
                skipped_null += 1
                continue
            try:
                plaintext = decrypt(row.secrets)
                replacement = encrypt(plaintext)
            except EncryptionConfigurationError:
                failures.append(
                    StorageSecretRotationFailure(dataset_id=row.dataset_id)
                )
                continue
            row.secrets = replacement
            rotated += 1

        await session.flush()
        return StorageSecretRotationReport(
            rotated=rotated, skipped_null=skipped_null, failures=failures
        )

    async def get_storage(
        self, session: AsyncSession, dataset: schemas.Dataset
    ) -> StorageBackend:
        """Load the dataset's configured backend from the database."""
        row = await common.get_object(
            session,
            models.DatasetStorage,
            models.DatasetStorage.dataset_id == dataset.id,
        )
        if row.config.get("storage_type") != row.storage_type:
            raise StorageConfigurationError(
                "Stored dataset storage type does not match its config"
            )
        return build_storage_with_encrypted_secrets(
            row.config, encrypted_secrets=row.secrets
        )

    async def get_recording(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        locator: str,
    ) -> schemas.Recording:
        """Get metadata bound to a dataset locator."""
        storage = await self.get_storage(session, dataset)
        relative = storage.normalize_locator(locator)
        result = await session.execute(
            select(models.Recording)
            .join(
                models.DatasetRecording,
                models.DatasetRecording.recording_id == models.Recording.id,
            )
            .where(
                models.DatasetRecording.dataset_id == dataset.id,
                models.DatasetRecording.path == relative,
            )
        )
        recording = result.unique().scalar_one_or_none()
        if recording is None:
            raise exceptions.NotFoundError(
                "Dataset recording binding not found"
            )
        return schemas.Recording.model_validate(recording)

    async def get_recording_locator(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        recording: schemas.Recording,
    ) -> str:
        """Return the locator of a recording bound to a dataset."""
        locator = await session.scalar(
            select(models.DatasetRecording.path).where(
                models.DatasetRecording.dataset_id == dataset.id,
                models.DatasetRecording.recording_id == recording.id,
            )
        )
        if locator is None:
            raise exceptions.NotFoundError(
                "Dataset recording binding not found"
            )
        return locator

    async def get_recording_locators(
        self,
        session: AsyncSession,
        recording_ids: Sequence[int],
        *,
        dataset_uuid: uuid.UUID | None = None,
    ) -> dict[int, str]:
        """Get stored locators without checking storage availability.

        Parameters
        ----------
        session
            Database session.
        recording_ids
            IDs of the recordings to look up.
        dataset_uuid
            Dataset to search. By default, use the lowest dataset ID for
            each recording.

        Returns
        -------
        dict[int, str]
            Locators by recording ID for recordings with matching bindings.
        """
        if not recording_ids:
            return {}

        stmt = (
            select(
                models.DatasetRecording.recording_id,
                models.DatasetRecording.path,
            )
            .where(models.DatasetRecording.recording_id.in_(recording_ids))
            .order_by(models.DatasetRecording.dataset_id)
        )
        if dataset_uuid is not None:
            stmt = stmt.join(models.Dataset).where(
                models.Dataset.uuid == dataset_uuid
            )

        locators: dict[int, str] = {}
        for recording_id, locator in (await session.execute(stmt)).tuples():
            locators.setdefault(recording_id, locator)
        return locators

    async def update_storage_config(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        config: BaseModel | Mapping[str, object],
    ) -> StorageBackend:
        """Validate and persist a replacement config in the caller's session.

        A complete, valid replacement can also repair an inconsistent stored
        config while regular storage reads report the inconsistency. Existing
        encrypted credentials are preserved unchanged.
        """
        row = await common.get_object(
            session,
            models.DatasetStorage,
            models.DatasetStorage.dataset_id == dataset.id,
        )
        config_data = (
            config.model_dump(mode="json")
            if isinstance(config, BaseModel)
            else dict(config)
        )
        if config_data.get("storage_type") != row.storage_type:
            raise StorageConfigurationError(
                "Dataset storage type cannot be changed"
            )

        replacement = build_storage_with_encrypted_secrets(
            config_data, encrypted_secrets=row.secrets
        )
        row.config = replacement.config.model_dump(mode="json")
        await session.flush()
        return replacement

    async def update_storage_secrets(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        secrets: BaseModel | Mapping[str, object] | None,
    ) -> StorageBackend:
        """Validate and replace or clear credentials without changing config.

        Passing ``None`` clears stored credentials. Backends may then use their
        normal ambient authentication mechanism.
        """
        row = await common.get_object(
            session,
            models.DatasetStorage,
            models.DatasetStorage.dataset_id == dataset.id,
        )
        if row.config.get("storage_type") != row.storage_type:
            raise StorageConfigurationError(
                "Stored dataset storage type does not match its config"
            )

        replacement = build_storage(row.config, secrets=secrets)
        encrypted_secrets = _encrypt_storage_secrets(secrets)
        row.secrets = encrypted_secrets
        await session.flush()
        return replacement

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
        path: str,
        *,
        date: datetime.date | None = None,
        time: datetime.time | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        time_expansion: float = 1.0,
        rights: str | None = None,
    ) -> schemas.Recording:
        """Register one path and return its global recording identity."""
        if not isfinite(time_expansion) or time_expansion <= 0:
            raise ValueError("time_expansion must be positive and finite")

        storage = await self.get_storage(session, dataset)
        normalized = storage.normalize_locator(path)

        with storage.open_recording(normalized) as fp:
            metadata = scan_recording_metadata(fp)

        data = schemas.RecordingCreate.from_metadata(
            metadata,
            date=date,
            time=time,
            latitude=latitude,
            longitude=longitude,
            time_expansion=time_expansion,
            rights=rights,
        )
        async with session.begin_nested():
            recording = await recordings.get_or_create(session, data)
            outcome = await get_or_create_object(
                session,
                models.DatasetRecording,
                {
                    "dataset_id": dataset.id,
                    "recording_id": recording.id,
                    "path": normalized,
                },
                (dataset.id, recording.id),
                tuple_(
                    models.DatasetRecording.dataset_id,
                    models.DatasetRecording.recording_id,
                ),
            )
            if outcome.obj is None:
                raise db_exceptions.DataIntegrityError(
                    "Could not create dataset recording binding"
                ) from outcome.error
            if outcome.obj.path != normalized:
                raise db_exceptions.DuplicateObjectError(
                    f"Recording is already bound at {outcome.obj.path}"
                )
        return recording

    @staticmethod
    def _verify_recording_path(
        storage: StorageBackend, path: str, recording: schemas.Recording
    ) -> None:
        """Check that a storage path contains the recording's encoded bytes."""
        with storage.open_recording(path) as reader:
            actual_hash = scan_recording_metadata(reader).hash
        if actual_hash != recording.hash:
            raise db_exceptions.DataIntegrityError(
                "File content does not match the recording hash"
            )

    async def add_recording(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        recording: schemas.Recording,
        path: str,
        *,
        verify: bool = True,
    ) -> schemas.Recording:
        """Bind existing metadata to a matching file.

        Set ``verify=False`` for a trusted locator to skip file I/O.
        """
        storage = await self.get_storage(session, dataset)
        normalized = storage.normalize_locator(path)
        if verify:
            self._verify_recording_path(storage, normalized, recording)
        outcome = await get_or_create_object(
            session,
            models.DatasetRecording,
            {
                "dataset_id": dataset.id,
                "recording_id": recording.id,
                "path": normalized,
            },
            (dataset.id, recording.id),
            tuple_(
                models.DatasetRecording.dataset_id,
                models.DatasetRecording.recording_id,
            ),
        )
        if outcome.obj is None:
            raise db_exceptions.DataIntegrityError(
                "Could not create dataset recording binding"
            ) from outcome.error
        if outcome.obj.path != normalized:
            raise db_exceptions.DuplicateObjectError(
                f"Recording is already bound at {outcome.obj.path}"
            )
        return recording

    async def add_recordings(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        entries: Sequence[tuple[schemas.Recording, str]],
    ) -> schemas.RegistrationReport:
        """Bind existing recordings to trusted locators in one bulk operation.

        The caller supplies recordings whose bytes match their locators. Each
        valid locator is normalized; the files are not opened or rescanned.
        """
        storage = await self.get_storage(session, dataset)
        report = schemas.RegistrationReport()
        ready: list[tuple[schemas.Recording, str, str]] = []
        for recording, locator in entries:
            try:
                normalized = storage.normalize_locator(locator)
            except StorageError as error:
                report.add_failure(locator, error, stage="locator")
            else:
                ready.append((recording, locator, normalized))

        bindings = await create_objects_without_duplicates(
            session,
            models.DatasetRecording,
            [
                {
                    "dataset_id": dataset.id,
                    "recording_id": recording.id,
                    "path": normalized,
                }
                for recording, _, normalized in ready
            ],
            key=lambda value: (value["dataset_id"], value["recording_id"]),
            key_column=tuple_(
                models.DatasetRecording.dataset_id,
                models.DatasetRecording.recording_id,
            ),
        )
        by_key = {}
        for outcome in bindings:
            by_key.setdefault(outcome.key, outcome)
        seen: set[tuple[int, int]] = set()
        for recording, locator, normalized in ready:
            key = (dataset.id, recording.id)
            outcome = by_key[key]
            if outcome.obj is None:
                report.add_failure(
                    locator,
                    outcome.error
                    or db_exceptions.DataIntegrityError(
                        "Could not create dataset binding"
                    ),
                    stage="binding",
                )
                continue
            retained = (
                None
                if outcome.status == "created" and key not in seen
                else outcome.obj.path
            )
            report.record_binding(normalized, recording, retained)
            seen.add(key)
        return report

    async def update_recording_path(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        recording: schemas.Recording,
        new_path: str,
        *,
        verify: bool = True,
    ) -> schemas.Recording:
        """Change a binding to a matching file.

        Set ``verify=False`` for a trusted locator to skip file I/O.
        """
        storage = await self.get_storage(session, dataset)
        normalized = storage.normalize_locator(new_path)
        binding = await session.get(
            models.DatasetRecording, (dataset.id, recording.id)
        )
        if binding is None:
            raise exceptions.NotFoundError(
                "Dataset recording binding not found"
            )
        if verify:
            self._verify_recording_path(storage, normalized, recording)
        binding.path = normalized
        await session.flush()
        return recording

    async def register_recordings(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
        locators: Sequence[str],
    ) -> schemas.RegistrationReport:
        """Scan files, create global metadata, then bind successful entries."""
        storage = await self.get_storage(session, dataset)
        report = schemas.RegistrationReport()
        ready: list[tuple[str, schemas.RecordingCreate]] = []
        for result in scan_recordings_metadata(storage, locators):
            if result.metadata is None:
                error = result.error or InvalidAudioFileError(
                    f"Failed to read audio file: {result.locator}"
                )
                report.add_failure(
                    result.locator,
                    error,
                    stage=(
                        "locator"
                        if isinstance(error, InvalidLocatorError)
                        else "scan"
                    ),
                )
                continue
            try:
                data = schemas.RecordingCreate.from_metadata(result.metadata)
            except ValueError as error:
                report.add_failure(result.locator, error, stage="metadata")
            else:
                ready.append((result.locator, data))

        # A pending caller change failing here remains the caller's error.
        await session.flush()
        metadata = await recordings.create_many(
            session,
            [data.model_dump(mode="python") for _, data in ready],
        )
        by_hash = {outcome.key: outcome for outcome in metadata.outcomes}
        bindings: list[tuple[schemas.Recording, str]] = []
        for locator, data in ready:
            outcome = by_hash[data.hash]
            if outcome.obj is None:
                report.add_failure(
                    locator,
                    outcome.error
                    or db_exceptions.DataIntegrityError(
                        "Could not create recording metadata"
                    ),
                    stage="metadata",
                )
            else:
                bindings.append((outcome.obj, locator))

        bound = await self.add_recordings(session, dataset, bindings)
        report.registered.extend(bound.registered)
        report.already_bound.extend(bound.already_bound)
        report.duplicates.extend(bound.duplicates)
        report.failures.extend(bound.failures)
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
        path: str,
    ) -> bool:
        """Delete a dataset binding and report whether it existed."""
        storage = await self.get_storage(session, dataset)
        relative = storage.normalize_locator(path)
        bound = await session.scalar(
            select(models.DatasetRecording.recording_id).where(
                models.DatasetRecording.dataset_id == dataset.id,
                models.DatasetRecording.path == relative,
            )
        )
        if bound is not None:
            await assert_bindings_unpinned(session, dataset.id, {bound})
        return await delete_object(
            session,
            models.DatasetRecording,
            (models.DatasetRecording.dataset_id == dataset.id)
            & (models.DatasetRecording.path == relative),
        )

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

        Returns
        -------
        files : list[schemas.DatasetFile]
        """
        storage = await self.get_storage(session, obj)
        file_list = storage.list_locators()

        # Compare stored locators directly without loading recording metadata.
        query = select(models.DatasetRecording.path).where(
            models.DatasetRecording.dataset_id == obj.id
        )
        result = await session.execute(query)
        db_files = list(result.scalars().all())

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
        """Import a soundevent dataset from a local audio directory."""
        storage_config = LocalDatasetStorageConfig(base_dir=dataset_audio_dir)
        document = to_aeof(data, audio_dir=dataset_audio_dir)
        report = await self.import_dataset(
            session,
            BytesIO(document.model_dump_json().encode()),
            storage_config=storage_config,
        )
        if report.dataset is None:
            raise db_exceptions.DataIntegrityError(
                "Dataset import did not produce a dataset"
            )
        return report.dataset

    async def to_soundevent(
        self,
        session: AsyncSession,
        obj: schemas.Dataset,
    ) -> data.Dataset:
        """Create a soundevent dataset from a dataset.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The dataset.

        Returns
        -------
        dataset : soundevent.Dataset
            The soundevent dataset.
        """
        storage = obj.storage
        if storage is None or storage.config.get("storage_type") != "local":
            raise StorageConfigurationError(
                "AOEF export requires local storage"
            )
        recs, _ = await self.get_recordings(session, obj, limit=-1)
        bindings = await session.execute(
            select(
                models.DatasetRecording.recording_id,
                models.DatasetRecording.path,
            ).where(models.DatasetRecording.dataset_id == obj.id)
        )
        paths = dict(bindings.tuples().all())
        soundevent_recordings = []
        for recording in recs:
            locator = paths[recording.id]
            path = Path(locator)
            if (
                path.is_absolute()
                or not path.parts
                or ".." in path.parts
                or path.as_posix() != locator
                or "\\" in locator
                or PureWindowsPath(locator).drive
            ):
                raise exceptions.DataFormatError(
                    "Recording locator is not a portable AOEF path",
                    format="aoef-dataset",
                )
            soundevent_recordings.append(
                recordings.to_soundevent(recording, path=path)
            )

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
        storage: schemas.DatasetStorageCreate | Mapping[str, object],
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
        if isinstance(storage, schemas.DatasetStorageCreate):
            data = schemas.DatasetCreate(
                name=name, description=description, storage=storage
            )
            name = data.name
            description = data.description
            storage_config = data.storage.config
            storage_secrets = data.storage.secrets
        else:
            if not name:
                raise ValueError("Dataset name must not be empty")
            storage_config = storage
            storage_secrets = None

        validated_storage = build_storage(
            storage_config, secrets=storage_secrets
        )
        encrypted_secrets = _encrypt_storage_secrets(storage_secrets)

        async with session.begin_nested():
            outcome = await get_or_create_object(
                session,
                models.Dataset,
                {
                    "name": name,
                    "description": description,
                    **kwargs,
                },
                name,
                models.Dataset.name,
            )
            if outcome.status == "existing":
                raise db_exceptions.DuplicateObjectError(
                    f"Dataset named {name} already exists"
                )
            if outcome.obj is None:
                raise db_exceptions.DataIntegrityError(
                    "Could not create dataset"
                ) from outcome.error
            db_obj = outcome.obj
            storage_outcome = await get_or_create_object(
                session,
                models.DatasetStorage,
                {
                    "dataset_id": db_obj.id,
                    "storage_type": validated_storage.config.storage_type,
                    "config": validated_storage.config.model_dump(mode="json"),
                    "secrets": encrypted_secrets,
                },
                db_obj.id,
                models.DatasetStorage.dataset_id,
            )
            if storage_outcome.obj is None:
                raise db_exceptions.DataIntegrityError(
                    "Could not create dataset storage"
                ) from storage_outcome.error
        await session.refresh(db_obj, ["storage"])
        obj = self._schema.model_validate(db_obj)
        self._update_cache(obj)
        return obj

    async def create_and_register_recordings(
        self,
        session: AsyncSession,
        name: str,
        storage: schemas.DatasetStorageCreate,
        description: str | None = None,
    ) -> tuple[schemas.Dataset, schemas.RegistrationReport]:
        """Create a dataset and register audio discovered in its storage.

        Parameters
        ----------
        session
            Caller-owned transaction.
        name
            Name of the new dataset.
        storage
            Storage configuration to persist and scan.
        description
            Optional description of the dataset.

        Returns
        -------
        tuple[schemas.Dataset, schemas.RegistrationReport]
            The dataset and per-file outcomes. Successful registrations remain
            pending in the caller's transaction.

        Raises
        ------
        StorageError
            If discovery fails. The new dataset is rolled back.
        """
        async with session.begin_nested():
            dataset = await self.create(
                session, name=name, storage=storage, description=description
            )
            report = await self.scan_and_register_recordings(session, dataset)

        return dataset, report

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
        bindings = await session.execute(
            select(
                models.DatasetRecording.recording_id,
                models.DatasetRecording.path,
            ).where(models.DatasetRecording.dataset_id == dataset.id)
        )
        paths = {recording_id: path for recording_id, path in bindings.all()}
        return pd.DataFrame(
            [
                dict(
                    uuid=rec.uuid,
                    hash=rec.hash,
                    path=paths[rec.id],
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
        *,
        storage_config: LocalDatasetStorageConfig,
    ) -> DatasetImportReport:
        """Create a dataset from AOEF and report every recording outcome.

        Parameters
        ----------
        session : AsyncSession
            Session whose caller owns the transaction.
        dataset : Path or BinaryIO or str
            AOEF document source.
        storage_config : LocalDatasetStorageConfig
            Local storage containing the referenced audio files.

        Returns
        -------
        DatasetImportReport
            New dataset and per-entry outcomes. An import with entries that
            all fail returns a report without a dataset.

        Raises
        ------
        DuplicateObjectError
            A dataset with the source UUID or name already exists.
        StorageConfigurationError
            The supplied configuration is not for local storage.
        """
        return await aoef_datasets.import_dataset(
            self, session, dataset, storage_config
        )

    async def export_dataset(
        self,
        session: AsyncSession,
        dataset: schemas.Dataset,
    ) -> AOEFObject:
        """Export recording metadata and local dataset-relative locators."""
        exported = to_aeof(await self.to_soundevent(session, dataset))
        return _DatasetAOEFObject.model_validate(
            exported.model_dump(mode="python")
        )


datasets = DatasetAPI()
