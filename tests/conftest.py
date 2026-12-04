import json
import os
from hashlib import sha256
from pathlib import Path

import pytest

from llm_data_quality_evals.prompts import PROMPTS


CASE_PATH = Path(__file__).resolve().parents[1] / "cases" / "alerts.json"
CASE_TEXT = CASE_PATH.read_text(encoding="utf-8")
SEED_CASES = json.loads(CASE_TEXT)


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", help="Call the configured model API")
    parser.addoption(
        "--api",
        choices=("responses", "chat"),
        default="responses",
        help="API endpoint for live evals (default: responses)",
    )
    parser.addoption(
        "--prompt",
        choices=tuple(PROMPTS),
        default="candidate",
        help="Prompt version for live evals (default: candidate)",
    )


def pytest_configure(config):
    if config.getoption("--live"):
        missing = [
            name
            for name in ("OPENAI_API_KEY", "OPENAI_MODEL")
            if not os.getenv(name, "").strip()
        ]
        if missing:
            raise pytest.UsageError(f"--live requires {', '.join(missing)}")


def pytest_generate_tests(metafunc):
    if "alert_case" in metafunc.fixturenames:
        metafunc.parametrize("alert_case", SEED_CASES, ids=[case["id"] for case in SEED_CASES])


@pytest.fixture(scope="session")
def seed_cases():
    return SEED_CASES


@pytest.fixture(scope="session")
def dataset_hash():
    return sha256(CASE_TEXT.encode("utf-8")).hexdigest()
