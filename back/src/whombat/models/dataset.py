"""Dataset model.

A dataset is a collection of audio recordings that are grouped together
within a single directory. The purpose of a dataset is to organize and
group recordings that belong together, such as all recordings from a
single deployment or field study. Usually, recordings within a dataset
are made by the same group of people, using similar equipment, and
following a predefined protocol. However, this is not a strict
requirement.

Each dataset can be named and described, making it easier to identify
and manage multiple datasets within the app. Users can add new datasets
to the app and import recordings into them, or remove datasets and their
associated recordings from the app.
"""

from typing import Any
from uuid import UUID, uuid4

import sqlalchemy.orm as orm
from sqlalchemy import (
    JSON,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    inspect,
    select,
)

from whombat.core.storages import get_dataset_storage_config_model
from whombat.models.base import Base
from whombat.models.recording import Recording

__all__ = [
    "Dataset",
    "DatasetStorage",
    "DatasetRecording",
    "DatasetRecordingSource",
]


class Dataset(Base):
    """Dataset identity and its recording bindings."""

    __tablename__ = "dataset"

    id: orm.Mapped[int] = orm.mapped_column(primary_key=True, init=False)
    """The database id of the dataset."""

    uuid: orm.Mapped[UUID] = orm.mapped_column(
        default_factory=uuid4,
        unique=True,
        kw_only=True,
    )
    """The UUID of the dataset."""

    name: orm.Mapped[str] = orm.mapped_column(unique=True)
    """The name of the dataset."""

    description: orm.Mapped[str] = orm.mapped_column(nullable=True)
    """A textual description of the dataset."""

    # Relations
    recordings: orm.Mapped[list[Recording]] = orm.relationship(
        "Recording",
        secondary="dataset_recording",
        viewonly=True,
        default_factory=list,
        repr=False,
        init=False,
    )

    # Secondary relations
    dataset_recordings: orm.Mapped[list["DatasetRecording"]] = (
        orm.relationship(
            "DatasetRecording",
            init=False,
            repr=False,
            back_populates="dataset",
            cascade="all, delete-orphan",
            default_factory=list,
        )
    )

    storage: orm.Mapped["DatasetStorage | None"] = orm.relationship(
        "DatasetStorage",
        init=False,
        repr=False,
        lazy="joined",
        back_populates="dataset",
        cascade="all, delete-orphan",
        uselist=False,
    )


class DatasetStorage(Base):
    """Dataset storage configuration."""

    __tablename__ = "dataset_storage"

    dataset_id: orm.Mapped[int] = orm.mapped_column(
        ForeignKey("dataset.id", ondelete="CASCADE"),
        nullable=False,
        primary_key=True,
    )
    """The id of the dataset."""

    storage_type: orm.Mapped[str] = orm.mapped_column(default="local")
    """The storage backend type."""

    config: orm.Mapped[dict[str, Any]] = orm.mapped_column(
        JSON, default_factory=dict
    )
    """Storage-specific configuration values."""

    secrets: orm.Mapped[str | None] = orm.mapped_column(
        nullable=True, default=None, repr=False
    )
    """Encrypted storage credentials, never exposed in ordinary serialization."""

    dataset: orm.Mapped[Dataset] = orm.relationship(
        init=False,
        repr=False,
        back_populates="storage",
    )

    @property
    def parsed_config(self) -> Any:
        """Return the storage config using the registered loader when available."""
        config_model = get_dataset_storage_config_model(self.storage_type)
        if config_model is None:
            return self.config
        return config_model.model_validate(self.config)


class DatasetRecording(Base):
    """Dataset Recording Model.

    A dataset recording is a link between a dataset and a recording. It
    contains the locator to the recording within the dataset.

    Notes
    -----
    The dataset recording model is a many-to-many relationship between the
    dataset and recording models. This means that a recording can be part of
    multiple datasets. This is useful when a recording is used in multiple
    studies or deployments. However, as we do not want to duplicate recordings
    in the database, we use a many-to-many relationship to link recordings to
    datasets.
    """

    __tablename__ = "dataset_recording"
    __table_args__ = (UniqueConstraint("dataset_id", "recording_id"),)

    dataset_id: orm.Mapped[int] = orm.mapped_column(
        ForeignKey("dataset.id"),
        nullable=False,
        primary_key=True,
    )
    """The id of the dataset."""

    recording_id: orm.Mapped[int] = orm.mapped_column(
        ForeignKey("recording.id"),
        nullable=False,
        primary_key=True,
    )
    """The id of the recording."""

    path: orm.Mapped[str]
    """The locator of recording within the dataset."""

    # Relations
    dataset: orm.Mapped[Dataset] = orm.relationship(
        init=False,
        repr=False,
        back_populates="dataset_recordings",
    )

    recording: orm.Mapped[Recording] = orm.relationship(
        Recording,
        init=False,
        repr=False,
        lazy="joined",
        back_populates="recording_datasets",
    )


class DatasetRecordingSource(Base):
    """Verified AOEF recording identity in a dataset."""

    __tablename__ = "dataset_recording_source"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "recording_id"],
            ["dataset_recording.dataset_id", "dataset_recording.recording_id"],
            ondelete="CASCADE",
        ),
        Index("ix_dataset_recording_source_source_uuid", "source_uuid"),
    )

    dataset_id: orm.Mapped[int] = orm.mapped_column(primary_key=True)
    source_uuid: orm.Mapped[UUID] = orm.mapped_column(primary_key=True)
    recording_id: orm.Mapped[int]


# Add a property to the Dataset model that returns the number of recordings
# associated with the dataset.
inspect(Dataset).add_property(
    "recording_count",
    orm.column_property(
        select(func.count(DatasetRecording.recording_id))
        .where(DatasetRecording.dataset_id == Dataset.id)
        .correlate_except(DatasetRecording)
        .scalar_subquery(),
        deferred=False,
    ),
)
