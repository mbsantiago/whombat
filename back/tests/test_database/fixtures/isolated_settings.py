"""Isolate Whombat settings for tests and standalone migration snapshots."""

import os
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from whombat.system.settings import (
    Settings,
    get_settings,
    write_settings_to_file,
)


@contextmanager
def temporary_whombat_settings(
    *, audio_root: Path | None = None, parent_dir: Path | None = None
) -> Generator[Path]:
    """Use a temporary settings file and audio-root environment.

    Parameters
    ----------
    audio_root
        Audio root to persist and expose in the environment, if supplied.
    parent_dir
        Directory under which to create the temporary settings directory.

    Yields
    ------
    Path
        Temporary Whombat settings directory.
    """
    with tempfile.TemporaryDirectory(dir=parent_dir) as settings_dir:
        with patch.dict(os.environ, {"WHOMBAT_DATA_DIR": settings_dir}):
            if audio_root is None:
                os.environ.pop("WHOMBAT_AUDIO_DIR", None)
            else:
                os.environ["WHOMBAT_AUDIO_DIR"] = str(audio_root)
            get_settings.cache_clear()
            try:
                if audio_root is not None:
                    write_settings_to_file(Settings(audio_dir=audio_root))
                yield Path(settings_dir)
            finally:
                get_settings.cache_clear()
