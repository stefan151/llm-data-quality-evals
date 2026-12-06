"""Register the eval flags before pytest looks for tests under qa-evals."""

from pathlib import Path

import pytest

from llm_alert_workflow.prompts import PROMPTS
from llm_alert_workflow.public_data import SOURCES


def pytest_addoption(parser):
    parser.addoption(
        "--dataset",
        choices=tuple(SOURCES),
        help="Fetch and scan one public UCI dataset for live evals",
    )
    parser.addoption(
        "--cases",
        type=Path,
        help="Use a JSON case file or scan report",
    )
    parser.addoption("--api", choices=("responses", "chat"), default="chat", help="Model API (default: chat)")
    parser.addoption("--prompt", choices=tuple(PROMPTS), default="candidate", help="Prompt (default: candidate)")


def pytest_configure(config):
    if config.getoption("--cases") and config.getoption("--dataset"):
        raise pytest.UsageError("Choose either --cases or --dataset.")

    # A case path can lead pytest to the QA config while the shell is still at the repo root.
    qa_dir = config.rootpath
    if (
        config.args_source == pytest.Config.ArgsSource.INVOCATION_DIR
        and config.invocation_params.dir / "qa-evals" == qa_dir
    ):
        config.args = [str(qa_dir / "tests"), str(qa_dir / "evals")]
