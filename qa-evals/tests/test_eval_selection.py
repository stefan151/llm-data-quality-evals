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


@pytest.mark.parametrize(
    ("args", "expected_test"),
    [
        (["-m", "live", "--cases", "qa-evals/cases/alerts.json"], "test_model_triages_alert[duplicate_pair]"),
        (["--dataset", "beijing_pm25"], "test_seed_case_ids_are_unique"),
    ],
    ids=["case-file", "dataset-flag"],
)
def test_root_command_accepts_eval_options(args, expected_test):
    root = Path(__file__).resolve().parents[2]
    if not (root / "pytest.ini").is_file():
        pytest.skip("Repository-root pytest shortcut is only available in the full checkout.")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", *args],
        cwd=root,
        env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS=""),
        text=True,
        capture_output=True,
        timeout=20,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert expected_test in result.stdout
