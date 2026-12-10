"""Whombat REST API routes."""

from fastapi import APIRouter, Depends

from whombat.routes.admin import get_admin_router
from whombat.routes.annotation_projects import get_annotation_projects_router
from whombat.routes.annotation_tasks import get_annotation_tasks_router
from whombat.routes.audio import audio_router
from whombat.routes.auth import get_auth_router
from whombat.routes.clip_annotations import get_clip_annotations_router
from whombat.routes.clip_evaluations import clip_evaluations_router
from whombat.routes.clip_predictions import clip_predictions_router
from whombat.routes.clips import clips_router
from whombat.routes.datasets import dataset_router
from whombat.routes.dependencies import get_current_user_dependency
from whombat.routes.evaluation_sets import get_evaluation_sets_router
from whombat.routes.evaluations import evaluations_router
from whombat.routes.features import features_router
from whombat.routes.health import health_router
from whombat.routes.model_runs import get_model_runs_router
from whombat.routes.notes import notes_router
from whombat.routes.plugins import plugin_router
from whombat.routes.recordings import get_recording_router
from whombat.routes.sound_event_annotations import (
    get_sound_event_annotations_router,
)
from whombat.routes.sound_event_evaluations import (
    sound_event_evaluations_router,
)
from whombat.routes.sound_event_predictions import (
    sound_event_predictions_router,
)
from whombat.routes.sound_events import sound_events_router
from whombat.routes.spectrograms import spectrograms_router
from whombat.routes.tags import tags_router
from whombat.routes.user_runs import get_user_runs_router
from whombat.routes.users import get_users_router
from whombat.system.settings import Settings

__all__ = [
    "get_main_router",
]


def get_main_router(settings: Settings):
    """Create the main router.

    Every route requires an active signed-in user, except the public ones:
    the health check, the auth routes (login, register, password reset and
    verification), and first-user setup. Public routers are included on
    ``main_router`` directly. All other routers are included on
    ``protected_router``, so new routes are protected by default.
    """
    main_router = APIRouter(prefix="/api/v1")
    protected_router = APIRouter(
        dependencies=[Depends(get_current_user_dependency(settings))]
    )

    # Public routes
    main_router.include_router(health_router)

    # Admin
    auth_router = get_auth_router(settings)
    main_router.include_router(
        auth_router,
        prefix="/auth",
        tags=["Auth"],
    )

    # Descriptors
    users_router = get_users_router(settings)
    main_router.include_router(
        users_router,
        prefix="/users",
        tags=["Users"],
    )
    protected_router.include_router(
        get_admin_router(settings),
        prefix="/admin",
        tags=["Admin"],
    )
    protected_router.include_router(
        tags_router,
        prefix="/tags",
        tags=["Tags"],
    )
    protected_router.include_router(
        features_router,
        prefix="/features",
        tags=["Features"],
    )
    protected_router.include_router(
        notes_router,
        prefix="/notes",
        tags=["Notes"],
    )

    # Audio Metadata
    recording_router = get_recording_router(settings)
    protected_router.include_router(
        recording_router,
        prefix="/recordings",
        tags=["Recordings"],
    )
    protected_router.include_router(
        dataset_router,
        prefix="/datasets",
        tags=["Datasets"],
    )

    # Audio Content
    protected_router.include_router(
        audio_router,
        prefix="/audio",
        tags=["Audio"],
    )
    protected_router.include_router(
        spectrograms_router,
        prefix="/spectrograms",
        tags=["Spectrograms"],
    )

    # Acoustic Objects
    protected_router.include_router(
        sound_events_router,
        prefix="/sound_events",
        tags=["Sound Events"],
    )
    protected_router.include_router(
        clips_router,
        prefix="/clips",
        tags=["Clips"],
    )

    # Annotation
    sound_event_annotations_router = get_sound_event_annotations_router(
        settings
    )
    protected_router.include_router(
        sound_event_annotations_router,
        prefix="/sound_event_annotations",
        tags=["Sound Event Annotations"],
    )
    clip_annotations_router = get_clip_annotations_router(settings)
    protected_router.include_router(
        clip_annotations_router,
        prefix="/clip_annotations",
        tags=["Clip Annotations"],
    )
    annotation_tasks_router = get_annotation_tasks_router(settings)
    protected_router.include_router(
        annotation_tasks_router,
        prefix="/annotation_tasks",
        tags=["Annotation Tasks"],
    )
    annotation_projects_router = get_annotation_projects_router(settings)
    protected_router.include_router(
        annotation_projects_router,
        prefix="/annotation_projects",
        tags=["Annotation Projects"],
    )

    # Predictions
    protected_router.include_router(
        sound_event_predictions_router,
        prefix="/sound_event_predictions",
        tags=["Sound Event Predictions"],
    )
    protected_router.include_router(
        clip_predictions_router,
        prefix="/clip_predictions",
        tags=["Clip Predictions"],
    )
    model_runs_router = get_model_runs_router(settings)
    protected_router.include_router(
        model_runs_router,
        prefix="/model_runs",
        tags=["Model Runs"],
    )
    user_runs_router = get_user_runs_router(settings)
    protected_router.include_router(
        user_runs_router,
        prefix="/user_runs",
        tags=["User Runs"],
    )

    # Evaluation
    protected_router.include_router(
        sound_event_evaluations_router,
        prefix="/sound_event_evaluations",
        tags=["Sound Event Evaluations"],
    )
    protected_router.include_router(
        clip_evaluations_router,
        prefix="/clip_evaluations",
        tags=["Clip Evaluations"],
    )
    evaluation_sets_router = get_evaluation_sets_router(settings)
    protected_router.include_router(
        evaluation_sets_router,
        prefix="/evaluation_sets",
        tags=["Evaluation Sets"],
    )
    protected_router.include_router(
        evaluations_router,
        prefix="/evaluations",
        tags=["Evaluations"],
    )

    # Extensions
    protected_router.include_router(
        plugin_router,
        prefix="/plugins",
        tags=["Plugins"],
    )

    main_router.include_router(protected_router)
    return main_router
