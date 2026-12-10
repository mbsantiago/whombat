"""Common API functions."""

from whombat.api.common.associations import (
    add_feature_to_object,
    add_note_to_object,
    add_tag_to_object,
    remove_feature_from_object,
    remove_note_from_object,
    remove_tag_from_object,
    update_feature_on_object,
)
from whombat.api.common.base import BaseAPI

__all__ = [
    "BaseAPI",
    "add_feature_to_object",
    "add_note_to_object",
    "add_tag_to_object",
    "remove_feature_from_object",
    "remove_note_from_object",
    "remove_tag_from_object",
    "update_feature_on_object",
]
