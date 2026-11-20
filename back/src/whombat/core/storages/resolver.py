from typing import Sequence

from whombat.core.storages.filesystem import LocalFilesystemStorage
from whombat.core.storages.types import DatasetStorage

__all__ = ["resolve_storage"]


def resolve_storage(
    options: Sequence[tuple[DatasetStorage, str]],
) -> tuple[DatasetStorage, str]:
    """Resolve a storage backend and locator from a list of options.

    Currently this prioritises local storage and simply returns the first
    available option, but it could be extended to support more complex
    selection logic.
    """
    sorted_options = sorted(
        options,
        key=lambda option: (
            0 if isinstance(option[0], LocalFilesystemStorage) else 1
        ),
    )

    for storage, locator in sorted_options:
        if storage.has_locator(locator):
            return storage, locator

    # TODO: Think if this needs to be a more specific exception type, or if it
    # should be handled differently.
    raise RuntimeError(
        "No available storage backend could resolve the locator."
    )
