"""Test application logging under Whombat's runtime configuration."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("mode", ["development", "production", "legacy"])
def test_application_warnings_reach_console_once(
    mode: str, tmp_path: Path
) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
import json
import logging
from logging.config import dictConfig
from pathlib import Path
import sys

from whombat.system.logging import generate_logging_config, get_logging_config
from whombat.system.settings import Settings

mode = sys.argv[1]
config_path = Path(sys.argv[2])
settings = Settings(dev=mode == 'development', log_to_file=False,
                    log_to_stdout=True, log_config=config_path)
if mode == 'legacy':
    config = generate_logging_config(settings)
    del config['handlers']['console.application']
    for name in ('whombat', 'uvicorn'):
        config['loggers'][name]['handlers'] = ['console']
    config_path.write_text(json.dumps(config))

dictConfig(get_logging_config(settings))
logging.getLogger('whombat.routes.datasets').warning(
    'Dataset %s registration: %d registered, %d duplicates, %d failed',
    'demo', 1, 0, 1,
)
""",
            mode,
            str(tmp_path / "logging.json"),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )

    assert result.stdout.count("Dataset demo registration:") == 1
    assert "--- Logging error ---" not in result.stderr
