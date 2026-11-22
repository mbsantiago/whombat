"""Filters for Annotation Tasks."""

import datetime
from uuid import UUID

from soundevent import data
from sqlalchemy import Select, and_, or_

from whombat import models
from whombat.filters import base
from whombat.filters.recordings import matching_recording_ids

__all__ = [
    "AnnotationProjectFilter",
    "ClipAnnotationTagFilter",
    "RecordingDateFilter",
    "RecordingTimeFilter",
    "DatasetFilter",
    "AnnotationTaskFilter",
    "SearchRecordingsFilter",
]


class RecordingTagFilter(base.Filter):
    """Filter for tasks by recording tag."""

    key: str | None = None
    value: str | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.key is None and self.value is None:
            return query

        query = (
            query.join(
                models.Clip,
                models.Clip.id == models.AnnotationTask.clip_id,
            )
            .join(
                models.Recording,
                models.Recording.id == models.Clip.recording_id,
            )
            .join(
                models.RecordingTag,
                models.RecordingTag.recording_id == models.Recording.id,
            )
            .join(
                models.Tag,
                models.Tag.id == models.RecordingTag.tag_id,
            )
        )

        if self.key is None:
            return query.where(
                models.Tag.value == self.value,
            )

        if self.value is None:
            return query.where(
                models.Tag.key == self.key,
            )

        return query.where(
            models.Tag.key == self.key,
            models.Tag.value == self.value,
        )


class PendingFilter(base.Filter):
    """Filter for annotation tasks if pending."""

    eq: bool | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.where(
            models.AnnotationTask.status_badges.any(
                models.AnnotationStatusBadge.state
                == data.AnnotationState.completed,
            )
            != self.eq,
        )


class IsVerifiedFilter(base.Filter):
    """Filter for tasks if verified."""

    eq: bool | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.where(
            models.AnnotationTask.status_badges.any(
                models.AnnotationStatusBadge.state
                == data.AnnotationState.verified,
            )
            == self.eq,
        )


class IsRejectedFilter(base.Filter):
    """Filter for tasks if rejected."""

    eq: bool | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.where(
            models.AnnotationTask.status_badges.any(
                models.AnnotationStatusBadge.state
                == data.AnnotationState.rejected,
            )
            == self.eq,
        )


class IsCompletedFilter(base.Filter):
    """Filter for tasks if rejected."""

    eq: bool | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.where(
            models.AnnotationTask.status_badges.any(
                models.AnnotationStatusBadge.state
                == data.AnnotationState.completed,
            )
            == self.eq,
        )


class IsAssignedFilter(base.Filter):
    """Filter for tasks if assigned."""

    eq: bool | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.where(
            models.AnnotationTask.status_badges.any(
                models.AnnotationStatusBadge.state
                == data.AnnotationState.assigned,
            )
            == self.eq,
        )


class AssignedToFilter(base.Filter):
    """Filter for tasks by assigned user."""

    eq: UUID | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.join(
            models.AnnotationStatusBadge,
        ).where(
            models.AnnotationStatusBadge.state
            == data.AnnotationState.assigned,
            models.AnnotationStatusBadge.user_id == self.eq,
        )


class AnnotationProjectFilter(base.Filter):
    """Filter for tasks by project."""

    eq: UUID | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.eq is None:
            return query

        return query.join(
            models.AnnotationProject,
            models.AnnotationProject.id
            == models.AnnotationTask.annotation_project_id,
        ).where(
            models.AnnotationProject.uuid == self.eq,
        )


class DatasetFilter(base.Filter):
    """Filter for tasks by dataset."""

    eq: UUID | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if not self.eq:
            return query

        return (
            query.join(
                models.Clip,
                models.Clip.id == models.AnnotationTask.clip_id,
            )
            .join(
                models.Recording,
                models.Recording.id == models.Clip.recording_id,
            )
            .join(
                models.DatasetRecording,
                models.DatasetRecording.recording_id == models.Recording.id,
            )
            .join(
                models.Dataset,
                models.Dataset.id == models.DatasetRecording.dataset_id,
            )
            .where(models.Dataset.uuid == self.eq)
        )


def _parse_uuid(value: str | None) -> UUID | None:
    """Return the UUID encoded in a search term, or None."""
    if value is None:
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


class SearchRecordingsFilter(base.Filter):
    """Search tasks by their recording locators within an optional dataset."""

    search_recordings: str | None = None
    dataset__eq: UUID | None = None

    def filter(self, query: Select) -> Select:
        """Filter tasks by the bindings of their clips' recordings."""
        if self.search_recordings is None and self.dataset__eq is None:
            return query

        recording_ids = matching_recording_ids(
            self.search_recordings, self.dataset__eq
        )
        recording_match = models.AnnotationTask.clip.has(
            models.Clip.recording_id.in_(recording_ids)
        )

        task_uuid = _parse_uuid(self.search_recordings)
        if task_uuid is None:
            return query.where(recording_match)

        # A search term that is a UUID may also name the task itself. Keep
        # the dataset scope, if any, so the task must still belong to it.
        task_match = models.AnnotationTask.uuid == task_uuid
        if self.dataset__eq is not None:
            task_match = and_(
                task_match,
                models.AnnotationTask.clip.has(
                    models.Clip.recording_id.in_(
                        matching_recording_ids(None, self.dataset__eq)
                    )
                ),
            )
        return query.where(or_(recording_match, task_match))


class ClipAnnotationTagFilter(base.Filter):
    """Filter for tasks by a tag on their clip annotation."""

    key: str | None = None
    value: str | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.key is None and self.value is None:
            return query

        conditions = []
        if self.key is not None:
            conditions.append(models.Tag.key == self.key)
        if self.value is not None:
            conditions.append(models.Tag.value == self.value)

        return query.where(
            models.AnnotationTask.clip_annotation.has(
                models.ClipAnnotation.clip_annotation_tags.any(
                    models.ClipAnnotationTag.tag.has(and_(*conditions))
                )
            )
        )


class RecordingDateFilter(base.Filter):
    """Filter for tasks by the date of their recording.

    Both bounds are inclusive and optional. Tasks whose recording has no date
    are excluded when either bound is set.
    """

    ge: datetime.date | None = None
    le: datetime.date | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        conditions = []
        if self.ge is not None:
            conditions.append(models.Recording.date >= self.ge)
        if self.le is not None:
            conditions.append(models.Recording.date <= self.le)

        if not conditions:
            return query

        return query.where(
            models.AnnotationTask.clip.has(
                models.Clip.recording.has(and_(*conditions))
            )
        )


class RecordingTimeFilter(base.Filter):
    """Filter for tasks by the time of day of their recording.

    Both bounds are inclusive and optional. When `ge` is later than `le` the
    range wraps past midnight, e.g. 22:00 to 04:00 matches both 23:30 and
    02:00. Tasks whose recording has no time are excluded when either bound is
    set.
    """

    ge: datetime.time | None = None
    le: datetime.time | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.ge is None and self.le is None:
            return query

        if self.ge is not None and self.le is not None and self.ge > self.le:
            condition = or_(
                models.Recording.time >= self.ge,
                models.Recording.time <= self.le,
            )
            return query.where(
                models.AnnotationTask.clip.has(
                    models.Clip.recording.has(condition)
                )
            )

        conditions = []
        if self.ge is not None:
            conditions.append(models.Recording.time >= self.ge)
        if self.le is not None:
            conditions.append(models.Recording.time <= self.le)

        return query.where(
            models.AnnotationTask.clip.has(
                models.Clip.recording.has(and_(*conditions))
            )
        )


class SoundEventAnnotationTagFilter(base.Filter):
    """Filter for tasks by sound event annotation tag."""

    key: str | None = None
    value: str | None = None

    def filter(self, query: Select) -> Select:
        """Filter the query."""
        if self.key is None and self.value is None:
            return query

        # Go through the clip annotation of the task itself: a clip can be
        # annotated in several projects, and their tags must not match.
        query = (
            query.join(
                models.ClipAnnotation,
                models.ClipAnnotation.id
                == models.AnnotationTask.clip_annotation_id,
            )
            .join(
                models.SoundEventAnnotation,
                models.SoundEventAnnotation.clip_annotation_id
                == models.ClipAnnotation.id,
            )
            .join(
                models.SoundEventAnnotationTag,
                models.SoundEventAnnotationTag.sound_event_annotation_id
                == models.SoundEventAnnotation.id,
            )
            .join(
                models.Tag,
                models.Tag.id == models.SoundEventAnnotationTag.tag_id,
            )
        )
        if self.key is None:
            return query.where(
                models.Tag.value == self.value,
            )

        if self.value is None:
            return query.where(
                models.Tag.key == self.key,
            )

        return query.where(
            models.Tag.key == self.key,
            models.Tag.value == self.value,
        )


AnnotationTaskFilter = base.combine(
    SearchRecordingsFilter,
    assigned_to=AssignedToFilter,
    pending=PendingFilter,
    verified=IsVerifiedFilter,
    rejected=IsRejectedFilter,
    completed=IsCompletedFilter,
    assigned=IsAssignedFilter,
    annotation_project=AnnotationProjectFilter,
    recording_tag=RecordingTagFilter,
    sound_event_annotation_tag=SoundEventAnnotationTagFilter,
    clip_annotation_tag=ClipAnnotationTagFilter,
    recording_date=RecordingDateFilter,
    recording_time=RecordingTimeFilter,
)
