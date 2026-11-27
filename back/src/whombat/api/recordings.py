"""API functions for interacting with recordings."""

import datetime
from collections.abc import Sequence
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

from soundevent import data
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models, schemas
from whombat.api import common
from whombat.api.common import BaseAPI
from whombat.api.features import features
from whombat.api.notes import notes
from whombat.api.tags import tags
from whombat.api.users import users
from whombat.core import build_storage
from whombat.core.db.create import (
    create_objects_without_duplicates,
    get_or_create_object,
)
from whombat.core.db.getters import get_objects_by_keys_batched
from whombat.core.db.types import CreateManyReport, CreateOutcome
from whombat.core.metadata import scan_recording_metadata
from whombat.core.storages import DatasetStorage, resolve_storage
from whombat.system import get_settings

__all__ = [
    "RecordingAPI",
    "recordings",
]


class RecordingAPI(
    BaseAPI[
        UUID,
        models.Recording,
        schemas.Recording,
        schemas.RecordingCreate,
        schemas.RecordingUpdate,
    ]
):
    _model = models.Recording
    _schema = schemas.Recording

    async def get_by_hash(
        self,
        session: AsyncSession,
        recording_hash: str,
    ) -> schemas.Recording:
        """Get a recording by hash.

        Parameters
        ----------
        session
            The database session to use.
        recording_hash
            The hash of the recording.

        Returns
        -------
        recording : schemas.recordings.Recording
            The recording.

        Raises
        ------
        NotFoundError
            If a recording with the given hash does not exist.
        """
        recording = await common.get_object(
            session,
            models.Recording,
            models.Recording.hash == recording_hash,
        )
        return schemas.Recording.model_validate(recording)

    async def create(
        self,
        session: AsyncSession,
        data: schemas.RecordingCreate,
    ) -> schemas.Recording:
        """Create recording metadata; reject duplicate identities."""
        outcome = await get_or_create_object(
            session,
            models.Recording,
            data.model_dump(mode="python"),
            data.hash,
            models.Recording.hash,
        )
        if outcome.status == "existing":
            raise exceptions.DuplicateObjectError(
                f"Recording with hash {data.hash} already exists"
            )
        if outcome.obj is None:
            raise exceptions.DataIntegrityError(
                "Could not create recording metadata"
            ) from outcome.error
        await session.refresh(outcome.obj)
        recording = schemas.Recording.model_validate(outcome.obj)
        self._update_cache(recording)
        return recording

    async def get_or_create(
        self,
        session: AsyncSession,
        data: schemas.RecordingCreate,
    ) -> schemas.Recording:
        """Return an existing recording with this hash or create one."""
        outcome = await get_or_create_object(
            session,
            models.Recording,
            data.model_dump(mode="python"),
            data.hash,
            models.Recording.hash,
        )
        if outcome.obj is None:
            raise exceptions.DataIntegrityError(
                "Could not create recording metadata"
            ) from outcome.error
        await session.refresh(outcome.obj)
        return schemas.Recording.model_validate(outcome.obj)

    async def create_from_file(
        self,
        session: AsyncSession,
        fp: str | Path | BinaryIO,
        *,
        time_expansion: float = 1,
        date: datetime.date | str | None = None,
        time: datetime.time | str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        rights: str | None = None,
    ) -> schemas.Recording:
        """Create a RecordingCreate object from a file."""
        if isinstance(fp, str):
            fp = Path(fp)

        if isinstance(fp, Path):
            if not fp.is_file() or not fp.exists():
                raise FileNotFoundError(f"File {fp} does not exist.")

            fp = fp.open("rb")

        with fp:
            metadata = scan_recording_metadata(fp)

        data = schemas.RecordingCreate.from_metadata(
            metadata,
            time_expansion=time_expansion,
            date=date,
            time=time,
            latitude=latitude,
            longitude=longitude,
            rights=rights,
        )

        return await self.create(session, data)

    async def create_many(
        self,
        session: AsyncSession,
        data: Sequence[dict],
    ) -> CreateManyReport[schemas.Recording]:
        """Report created, reused, duplicate, and failed metadata inputs."""
        outcomes = await create_objects_without_duplicates(
            session,
            model=models.Recording,
            data=data,
            key=lambda value: value["hash"],
            key_column=models.Recording.hash,
        )
        keys = list(
            dict.fromkeys(outcome.key for outcome in outcomes if outcome.obj)
        )
        # RETURNING provides scalar columns; the schema also includes related
        # notes, tags, features, and owners. Hydrate these relationships for
        # both new and reused rows in one query before schema validation.
        hydrated = {
            recording.hash: schemas.Recording.model_validate(recording)
            for recording in await get_objects_by_keys_batched(
                session, models.Recording, models.Recording.hash, keys
            )
        }
        if len(hydrated) != len(keys):
            raise exceptions.DataIntegrityError(
                "Could not load created recording metadata"
            )
        return CreateManyReport(
            [
                CreateOutcome(
                    status=outcome.status,
                    key=outcome.key,
                    values=outcome.values,
                    obj=hydrated[outcome.key] if outcome.obj else None,
                    error=outcome.error,
                )
                for outcome in outcomes
            ]
        )

    async def update(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        data: schemas.RecordingUpdate,
    ) -> schemas.Recording:
        """Update a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to update.
        data
            The data to update the recording with.
        audio_dir
            The root directory for audio files. If not given, it will
            default to the value of `settings.audio_dir`.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        if (
            data.time_expansion is not None
            and data.time_expansion != obj.time_expansion
        ):
            await self.adjust_time_expansion(session, obj, data.time_expansion)

        return await super().update(session, obj, data)

    async def adjust_time_expansion(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        time_expansion: float,
    ) -> None:
        """Adjust the time expansion of a recording.

        When the time expansion of a recording is adjusted several associated
        entities must be updated to reflect the new time expansion. Firstly
        the duration and samplerate of the recording must be updated. Secondly,
        the time and frequency coordinates of all associated objects must be
        updated.

        Parameters
        ----------
        obj
            The recording to adjust.
        time_expansion
            The new time expansion.
        """
        factor = time_expansion / obj.time_expansion
        duration = obj.duration / factor
        samplerate = int(obj.samplerate * factor)

        await common.update_object(
            session,
            models.Recording,
            models.Recording.id == obj.id,
            time_expansion=time_expansion,
            duration=duration,
            samplerate=samplerate,
        )

        # TODO: Update time and frequency coordinates of associated objects:
        # - clips
        # - sound_events

    async def add_note(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        note: schemas.Note,
    ) -> schemas.Recording:
        """Add a note to a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to add the note to.
        note
            The note to add.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for n in obj.notes:
            if n.uuid == note.uuid:
                raise exceptions.DuplicateObjectError(
                    f"Recording already has a note with UUID {note.uuid}"
                )

        await common.create_object(
            session,
            models.RecordingNote,
            recording_id=obj.id,
            note_id=note.id,
        )

        obj = obj.model_copy(update=dict(notes=[*obj.notes, note]))
        self._update_cache(obj)
        return obj

    async def add_tag(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        tag: schemas.Tag,
    ) -> schemas.Recording:
        """Add a tag to a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to add the tag to.
        tag
            The tag to add.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        if tag in obj.tags:
            raise exceptions.DuplicateObjectError(
                f"Recording already has the tag {tag}"
            )

        await common.create_object(
            session,
            models.RecordingTag,
            recording_id=obj.id,
            tag_id=tag.id,
        )

        obj = obj.model_copy(update=dict(tags=[*obj.tags, tag]))
        self._update_cache(obj)
        return obj

    async def add_feature(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        feature: schemas.Feature,
    ) -> schemas.Recording:
        """Add a feature to a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to add the feature to.
        feature
            The feature to add.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for f in obj.features:
            if f.name == feature.name:
                raise exceptions.DuplicateObjectError(
                    f"Recording already has a feature with name {feature.name}"
                )

        feature_name = await features.get_or_create(
            session,
            feature.name,
        )

        await common.create_object(
            session,
            models.RecordingFeature,
            recording_id=obj.id,
            feature_name_id=feature_name.id,
            value=feature.value,
        )

        obj = obj.model_copy(update=dict(features=[*obj.features, feature]))
        self._update_cache(obj)
        return obj

    async def add_owner(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        owner: schemas.SimpleUser,
    ) -> schemas.Recording:
        """Add an owner to a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to add the owner to.
        owner
            The owner to add.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for o in obj.owners:
            if o.id == owner.id:
                raise exceptions.DuplicateObjectError(
                    f"Recording already has an owner with ID {owner.id}"
                )

        await common.create_object(
            session,
            models.RecordingOwner,
            recording_id=obj.id,
            user_id=owner.id,
        )

        obj = obj.model_copy(update=dict(owners=[*obj.owners, owner]))
        self._update_cache(obj)
        return obj

    async def update_feature(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        feature: schemas.Feature,
    ) -> schemas.Recording:
        """Update a feature of a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to update the feature of.
        feature
            The feature to update.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for f in obj.features:
            if f.name == feature.name:
                break
        else:
            raise exceptions.NotFoundError(
                f"Recording does not have a feature with name {feature.name}"
            )

        feature_name = await features.get(session, feature.name)

        await common.update_object(
            session,
            models.RecordingFeature,
            and_(
                models.RecordingFeature.recording_id == obj.id,
                models.RecordingFeature.feature_name_id == feature_name.id,
            ),
            value=feature.value,
        )

        obj = obj.model_copy(
            update=dict(
                features=[
                    feature if feature.name == f.name else f
                    for f in obj.features
                ]
            )
        )
        self._update_cache(obj)
        return obj

    async def remove_note(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        note: schemas.Note,
    ):
        """Remove a note from a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to remove the note from.
        note
            The note to remove.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for n in obj.notes:
            if n.uuid == note.uuid:
                break
        else:
            raise exceptions.NotFoundError(
                f"Recording does not have a note with UUID {note.uuid}"
            )

        await common.delete_object(
            session,
            models.RecordingNote,
            and_(
                models.RecordingNote.recording_id == obj.id,
                models.RecordingNote.note_id == note.id,
            ),
        )

        obj = obj.model_copy(
            update=dict(notes=[n for n in obj.notes if n.uuid != note.uuid])
        )
        self._update_cache(obj)
        return obj

    async def remove_tag(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        tag: schemas.Tag,
    ) -> schemas.Recording:
        """Remove a tag from a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to remove the tag from.
        tag
            The tag to remove.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        if tag not in obj.tags:
            raise exceptions.NotFoundError(
                f"Recording does not have the tag {tag}"
            )

        await common.delete_object(
            session,
            models.RecordingTag,
            and_(
                models.RecordingTag.recording_id == obj.id,
                models.RecordingTag.tag_id == tag.id,
            ),
        )

        obj = obj.model_copy(
            update=dict(tags=[t for t in obj.tags if t != tag])
        )
        self._update_cache(obj)
        return obj

    async def remove_owner(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        owner: schemas.SimpleUser,
    ) -> schemas.Recording:
        """Remove an owner from a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to remove the owner from.
        owner
            The owner to remove.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for o in obj.owners:
            if o.id == owner.id:
                break
        else:
            raise exceptions.NotFoundError(
                f"Recording does not have an owner with ID {owner.id}"
            )

        await common.delete_object(
            session,
            models.RecordingOwner,
            and_(
                models.RecordingOwner.recording_id == obj.id,
                models.RecordingOwner.user_id == owner.id,
            ),
        )

        obj = obj.model_copy(
            update=dict(owners=[o for o in obj.owners if o != owner])
        )
        self._update_cache(obj)
        return obj

    async def remove_feature(
        self,
        session: AsyncSession,
        obj: schemas.Recording,
        feature: schemas.Feature,
    ):
        """Remove a feature from a recording.

        Parameters
        ----------
        session
            The database session to use.
        obj
            The recording to remove the feature from.
        feature
            The feature to remove.

        Returns
        -------
        recording : schemas.recordings.Recording
            The updated recording.
        """
        for f in obj.features:
            if f.name == feature.name:
                break
        else:
            raise exceptions.NotFoundError(
                f"Recording does not have a feature with name {feature.name}"
            )

        feature_name = await features.get(session, feature.name)

        await common.delete_object(
            session,
            models.RecordingFeature,
            and_(
                models.RecordingFeature.recording_id == obj.id,
                models.RecordingFeature.feature_name_id == feature_name.id,
            ),
        )

        obj = obj.model_copy(
            update=dict(
                features=[f for f in obj.features if f.name != feature.name]
            )
        )
        self._update_cache(obj)
        return obj

    async def from_soundevent(
        self,
        session: AsyncSession,
        recording: data.Recording,
        audio_dir: Path | None = None,
    ) -> schemas.Recording:
        """Create a recording from a soundevent.Recording.

        Parameters
        ----------
        session
            The database session to use.
        recording
            The soundevent.Recording to create the recording from.
        audio_dir
            The root directory for audio files. If not given, it will
            default to the value of `settings.audio_dir`.

        Returns
        -------
        recording : schemas.recordings.Recording
            The created recording.
        """
        if audio_dir is None:
            audio_dir = get_settings().audio_dir

        path = recording.path
        if not path.is_absolute():
            path = audio_dir / recording.path

        if not path.is_file():
            raise FileNotFoundError(f"File {path} does not exist.")

        created = await self.create_from_data(
            session,
            path=path.relative_to(audio_dir),
            time_expansion=recording.time_expansion,
            date=recording.date,
            time=recording.time,
            latitude=recording.latitude,
            longitude=recording.longitude,
            rights=recording.rights,
            uuid=recording.uuid,
            hash=recording.hash,
            duration=recording.duration,
            samplerate=recording.samplerate,
            channels=recording.channels,
        )
        created.path = path

        for owner in recording.owners:
            owner = await users.from_soundevent(session, owner)
            created = await self.add_owner(session, created, owner)

        for se_tag in recording.tags:
            tag = await tags.from_soundevent(session, se_tag)
            created = await self.add_tag(session, created, tag)

        for note in recording.notes:
            note = await notes.from_soundevent(session, note)
            created = await self.add_note(session, created, note)

        for feature in recording.features:
            feature = await features.from_soundevent(session, feature)
            created = await self.add_feature(
                session,
                created,
                feature,
            )

        return created

    def to_soundevent(
        self,
        recording: schemas.Recording,
        audio_dir: Path | None = None,
        *,
        path: Path | None = None,
    ) -> data.Recording:
        """Create a soundevent.Recording from a recording.

        Parameters
        ----------
        recording
            The recording to create the soundevent.Recording from.
        audio_dir
            The root directory for audio files. If not given, it will
            default to the value of `settings.audio_dir`.
        path
            Explicit path or portable export reference.

        Returns
        -------
        recording : soundevent.Recording
            The created soundevent.Recording.
        """
        if path is None:
            if recording.path is None:
                raise exceptions.NotFoundError("Recording has no file path")
            if audio_dir is None:
                audio_dir = get_settings().audio_dir
            path = audio_dir / recording.path

        rec_tags = [tags.to_soundevent(tag) for tag in recording.tags]

        rec_notes = [notes.to_soundevent(note) for note in recording.notes]

        rec_features = [
            features.to_soundevent(feature) for feature in recording.features
        ]

        rec_owners = [users.to_soundevent(owner) for owner in recording.owners]

        return data.Recording(
            uuid=recording.uuid,
            path=path,
            hash=recording.hash,
            time_expansion=recording.time_expansion,
            channels=recording.channels,
            samplerate=recording.samplerate,
            duration=recording.duration,
            date=recording.date,
            time=recording.time,
            latitude=recording.latitude,
            longitude=recording.longitude,
            rights=recording.rights,
            tags=rec_tags,
            notes=rec_notes,
            features=rec_features,
            owners=rec_owners,
        )

    async def resolve_storage(
        self,
        session: AsyncSession,
        recording: schemas.Recording,
    ) -> tuple[DatasetStorage, str]:
        """Resolve the storage for a recording.

        Parameters
        ----------
        recording
            The recording to resolve the storage for.

        Returns
        -------
        storage : models.Storage
            The storage that the recording is stored in.
        locator : str
            The locator of the recording in the storage.
        """
        stmt = (
            select(models.DatasetStorage, models.DatasetRecording.path)
            .join(
                models.DatasetRecording,
                models.DatasetStorage.dataset_id
                == models.DatasetRecording.dataset_id,
            )
            .where(models.DatasetRecording.recording_id == recording.id)
        )
        result = await session.execute(stmt)

        options = []
        for row in result:
            storage_info = row[0]
            locator = row[1]
            storage = build_storage(storage_info.config)
            options.append((storage, locator))

        return resolve_storage(options)


recordings = RecordingAPI()
