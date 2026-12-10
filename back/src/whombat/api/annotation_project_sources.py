"""Recording sources pinned by annotation projects.

An annotation project keeps one Dataset Binding per Recording while it uses
the recording. The helpers here capture, resolve, and release those choices.
They return structured results and leave logging to REST routes.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from whombat import exceptions, models
from whombat.core.db import exceptions as db_exceptions

__all__ = [
    "RecordingSourceReport",
    "get_recording_sources",
    "pin_recording_sources",
    "release_unused_recording_sources",
    "capture_recording_sources",
    "assert_bindings_unpinned",
]


@dataclass
class RecordingSourceReport:
    """Outcome of pinning sources for a set of recordings.

    Attributes
    ----------
    pinned
        Dataset ID chosen for each newly pinned recording ID.
    reused
        Dataset ID of the existing source for each recording ID that was
        already pinned.
    missing
        IDs of recordings with no usable binding. No source was stored.
    """

    pinned: dict[int, int] = field(default_factory=dict)
    reused: dict[int, int] = field(default_factory=dict)
    missing: set[int] = field(default_factory=set)

    @property
    def sources(self) -> dict[int, int]:
        """Dataset ID of every recording that now has a source."""
        return {**self.reused, **self.pinned}


async def get_recording_sources(
    session: AsyncSession,
    annotation_project_id: int,
    recording_ids: Collection[int] | None = None,
) -> dict[int, int]:
    """Return the pinned dataset ID of each recording in a project.

    Parameters
    ----------
    session
        Database session.
    annotation_project_id
        ID of the annotation project.
    recording_ids
        Recordings to look up. By default, all pinned recordings.

    Returns
    -------
    dict[int, int]
        Dataset ID by recording ID. Recordings without a source are absent.
    """
    stmt = select(
        models.AnnotationProjectRecordingSource.recording_id,
        models.AnnotationProjectRecordingSource.dataset_id,
    ).where(
        models.AnnotationProjectRecordingSource.annotation_project_id
        == annotation_project_id
    )
    if recording_ids is not None:
        if not recording_ids:
            return {}
        stmt = stmt.where(
            models.AnnotationProjectRecordingSource.recording_id.in_(
                recording_ids
            )
        )
    return {
        recording_id: dataset_id
        for recording_id, dataset_id in (await session.execute(stmt)).tuples()
    }


async def pin_recording_sources(
    session: AsyncSession,
    annotation_project_id: int,
    recording_ids: Collection[int],
    *,
    dataset_id: int | None = None,
    preferred: Mapping[int, int] | None = None,
) -> RecordingSourceReport:
    """Reuse or capture the project's source for each recording.

    An existing source is always reused. Otherwise the binding is the one in
    ``dataset_id`` when given, the dataset in ``preferred`` when it binds the
    recording, and the lowest dataset ID that binds the recording.

    Parameters
    ----------
    session
        Database session.
    annotation_project_id
        ID of the annotation project.
    recording_ids
        Recordings the project uses.
    dataset_id
        Dataset that must supply every recording that is not yet pinned.
    preferred
        Dataset ID to choose by recording ID when that dataset binds the
        recording.

    Returns
    -------
    RecordingSourceReport
        Sources that were pinned, reused, or unavailable.

    Raises
    ------
    DataIntegrityError
        If ``dataset_id`` conflicts with an existing source.
    """
    report = RecordingSourceReport()
    if not recording_ids:
        return report

    existing = await get_recording_sources(
        session, annotation_project_id, recording_ids
    )
    if dataset_id is not None and (
        conflicts := {r for r, d in existing.items() if d != dataset_id}
    ):
        raise db_exceptions.DataIntegrityError(
            "Annotation project already uses a different recording source "
            f"for recordings {sorted(conflicts)}"
        )
    report.reused = existing

    unpinned = set(recording_ids) - existing.keys()
    if not unpinned:
        return report

    stmt = (
        select(
            models.DatasetRecording.recording_id,
            models.DatasetRecording.dataset_id,
        )
        .where(models.DatasetRecording.recording_id.in_(unpinned))
        .order_by(models.DatasetRecording.dataset_id)
    )
    if dataset_id is not None:
        stmt = stmt.where(models.DatasetRecording.dataset_id == dataset_id)

    options: dict[int, list[int]] = {}
    for recording_id, option in (await session.execute(stmt)).tuples():
        options.setdefault(recording_id, []).append(option)

    for recording_id in sorted(unpinned):
        choices = options.get(recording_id)
        if not choices:
            report.missing.add(recording_id)
            continue
        wanted = (preferred or {}).get(recording_id)
        report.pinned[recording_id] = (
            wanted if wanted in choices else choices[0]
        )

    session.add_all(
        models.AnnotationProjectRecordingSource(
            annotation_project_id=annotation_project_id,
            recording_id=recording_id,
            dataset_id=chosen,
        )
        for recording_id, chosen in report.pinned.items()
    )
    await session.flush()
    return report


async def capture_recording_sources(
    session: AsyncSession,
    annotation_project_id: int,
    recording_ids: Collection[int],
    *,
    dataset_id: int | None = None,
) -> RecordingSourceReport:
    """Pin sources for recordings a project is about to use.

    Recordings without any binding stay unpinned so the project keeps the
    work; playback and export report them as missing. When ``dataset_id`` is
    given, the dataset must bind every recording that is not yet pinned.

    Raises
    ------
    NotFoundError
        If ``dataset_id`` is given and does not bind a recording.
    DataIntegrityError
        If ``dataset_id`` conflicts with an existing source.
    """
    report = await pin_recording_sources(
        session, annotation_project_id, recording_ids, dataset_id=dataset_id
    )
    if dataset_id is not None and report.missing:
        raise exceptions.NotFoundError(
            f"Dataset {dataset_id} has no binding for recordings "
            f"{sorted(report.missing)}"
        )
    return report


async def release_unused_recording_sources(
    session: AsyncSession,
    annotation_project_id: int,
) -> int:
    """Release sources of recordings that no task of the project uses.

    Parameters
    ----------
    session
        Database session.
    annotation_project_id
        ID of the annotation project.

    Returns
    -------
    int
        Number of released sources.
    """
    source = models.AnnotationProjectRecordingSource
    in_use = (
        select(models.AnnotationTask.id)
        .join(models.Clip, models.Clip.id == models.AnnotationTask.clip_id)
        .where(
            models.AnnotationTask.annotation_project_id
            == annotation_project_id,
            models.Clip.recording_id == source.recording_id,
        )
    )
    result = await session.execute(
        delete(source)
        .where(
            source.annotation_project_id == annotation_project_id,
            ~exists(in_use),
        )
        .returning(source.recording_id)
        .execution_options(synchronize_session=False)
    )
    released = len(result.all())
    await session.flush()
    return released


async def assert_bindings_unpinned(
    session: AsyncSession,
    dataset_id: int,
    recording_ids: Collection[int] | None = None,
) -> None:
    """Fail when a project still uses dataset bindings as recording sources.

    Parameters
    ----------
    session
        Database session.
    dataset_id
        Dataset that owns the bindings.
    recording_ids
        Recordings whose bindings are being removed. By default, all
        bindings of the dataset.

    Raises
    ------
    DataIntegrityError
        If an annotation project pins any of the bindings.
    """
    source = models.AnnotationProjectRecordingSource
    stmt = (
        select(models.AnnotationProject.name)
        .join(
            source,
            source.annotation_project_id == models.AnnotationProject.id,
        )
        .where(source.dataset_id == dataset_id)
        .distinct()
        .order_by(models.AnnotationProject.name)
    )
    if recording_ids is not None:
        stmt = stmt.where(source.recording_id.in_(recording_ids))
    names = (await session.execute(stmt)).scalars().all()
    if names:
        raise db_exceptions.DataIntegrityError(
            "Dataset recordings are in use as recording sources by "
            f"annotation projects: {', '.join(names)}"
        )
