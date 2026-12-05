import json
from hashlib import sha256
from pathlib import Path

import pytest

from llm_data_quality_evals.prompts import PROMPTS
from llm_data_quality_evals.settings import ModelSettings, load_model_settings


CASE_PATH = Path(__file__).resolve().parent / "cases" / "alerts.json"
CASE_TEXT = CASE_PATH.read_text(encoding="utf-8")
SEED_CASES = json.loads(CASE_TEXT)
CASE_SELECTION = pytest.StashKey[tuple[list[dict], str]]()
MODEL_SETTINGS = pytest.StashKey[ModelSettings]()


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", help="Call the configured model API")
    parser.addoption("--rag", action="store_true", help="Retrieve requirements and contracts through MCP")
    parser.addoption(
        "--cases",
        type=Path,
        help="Use a case list or batch scan report JSON in place of the seed dataset",
    )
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
    path = config.getoption("--cases")
    if path is None:
        cases, case_text = SEED_CASES, CASE_TEXT
    else:
        try:
            case_text = path.read_text(encoding="utf-8")
            document = json.loads(case_text)
        except (OSError, ValueError) as error:
            raise pytest.UsageError(f"Cannot load cases from {path}: {error}") from error
        cases = document.get("cases") if isinstance(document, dict) else document
        if not isinstance(cases, list) or not cases or not all(
            isinstance(case, dict)
            and isinstance(case.get("id"), str)
            and case["id"]
            and isinstance(case.get("alert"), dict)
            and isinstance(case.get("expected"), dict)
            for case in cases
        ):
            raise pytest.UsageError(f"{path} needs a nonempty list of cases with id, alert, and expected.")
        if len({case["id"] for case in cases}) != len(cases):
            raise pytest.UsageError(f"{path} contains duplicate case IDs.")
    config.stash[CASE_SELECTION] = (cases, sha256(case_text.encode("utf-8")).hexdigest())

    use_rag = config.getoption("--rag")
    rag_cases = [
        case for case in cases if "requirement_id" in case["expected"] and "dataset" in case["alert"]
    ]
    if use_rag and len(rag_cases) != len(cases):
        raise pytest.UsageError("--rag requires a public dataset report via --cases.")
    if config.getoption("--live"):
        if not use_rag and rag_cases:
            raise pytest.UsageError("Public dataset live evals require --rag.")
        try:
            config.stash[MODEL_SETTINGS] = load_model_settings()
        except ValueError as error:
            raise pytest.UsageError(str(error)) from error


def pytest_generate_tests(metafunc):
    if "alert_case" in metafunc.fixturenames:
        cases, _ = metafunc.config.stash[CASE_SELECTION]
        metafunc.parametrize("alert_case", cases, ids=[case["id"] for case in cases])


@pytest.fixture(scope="session")
def seed_cases():
    return SEED_CASES


@pytest.fixture(scope="session")
def selected_cases(pytestconfig):
    cases, _ = pytestconfig.stash[CASE_SELECTION]
    return cases


@pytest.fixture(scope="session")
def dataset_hash(pytestconfig):
    _, case_hash = pytestconfig.stash[CASE_SELECTION]
    return case_hash


@pytest.fixture(scope="session")
def model_settings(pytestconfig):
    if not pytestconfig.getoption("--live"):
        pytest.skip("requires --live")
    return pytestconfig.stash[MODEL_SETTINGS]
