import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("args", "offline", "live"),
    [
        ([], True, False),
        (["."], True, False),
        (["-m", "live"], False, True),
        (["evals/test_live.py::test_model_triages_alert"], False, True),
    ],
    ids=["default", "project-folder", "live-marker", "ide-file-target"],
)
def test_pytest_selects_the_requested_suite(args, offline, live):
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", *args],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        text=True,
        capture_output=True,
        timeout=20,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    nodes = result.stdout.replace("\\", "/")
    assert ("tests/test_dataset.py::" in nodes) == offline
    assert ("evals/test_live.py::" in nodes) == live
