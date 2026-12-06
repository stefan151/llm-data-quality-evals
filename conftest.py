import csv
import json
from hashlib import sha256
from pathlib import Path

import pytest

from llm_data_quality_evals.prompts import PROMPTS
from llm_data_quality_evals.public_data import SOURCES, scan_api_dataset


PROJECT = Path(__file__).resolve().parent
EVALS_DIR = PROJECT / "evals"
SEED_PATH = PROJECT / "cases" / "alerts.json"
PUBLIC_CASE_PATH = PROJECT / "reports" / "public" / "rag-cases.json"
SEED_CASES = json.loads(SEED_PATH.read_text(encoding="utf-8"))
CASE_SELECTION = pytest.StashKey[tuple[list[dict], str]]()
collect_ignore = ["reports"]


def pytest_addoption(parser):
    parser.addoption(
        "--dataset",
        choices=tuple(SOURCES),
        help="Fetch and scan one public UCI dataset for live evals",
    )
    parser.addoption(
        "--cases",
        type=Path,
        help="Override the default case list with a JSON case file or scan report",
    )
    parser.addoption(
        "--api",
        choices=("responses", "chat"),
        default="chat",
        help="API endpoint for live evals (default: chat)",
    )
    parser.addoption(
        "--prompt",
        choices=tuple(PROMPTS),
        default="candidate",
        help="Prompt version for live evals (default: candidate)",
    )


def pytest_configure(config):
    if config.getoption("--cases") and config.getoption("--dataset"):
        raise pytest.UsageError("Choose either --cases or --dataset.")

    # An explicit eval path also supports IDE gutter runs.
    targets_evals = config.args_source == pytest.Config.ArgsSource.ARGS and any(
        Path(target.split("::", 1)[0]).resolve().is_relative_to(EVALS_DIR)
        for target in config.args
    )
    if not config.getoption("markexpr") and not targets_evals:
        config.option.markexpr = "not live"


def load_case_selection(path):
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
    return cases, sha256(case_text.encode("utf-8")).hexdigest()


def load_live_selection(config):
    override = config.getoption("--cases")
    if override:
        return load_case_selection(override)
    if config.getoption("markexpr") == "not live":
        return load_case_selection(SEED_PATH)

    dataset = config.getoption("--dataset")
    if dataset:
        try:
            scan = scan_api_dataset(dataset)
        except (OSError, ValueError, csv.Error) as error:
            raise pytest.UsageError(f"Cannot fetch UCI dataset {dataset!r}: {error}") from error
        scan_text = json.dumps(scan, sort_keys=True)
        return scan["cases"], sha256(scan_text.encode("utf-8")).hexdigest()

    return load_case_selection(PUBLIC_CASE_PATH if PUBLIC_CASE_PATH.is_file() else SEED_PATH)


def pytest_generate_tests(metafunc):
    config = metafunc.config
    override = config.getoption("--cases")
    if "alert_case" in metafunc.fixturenames:
        cases = load_case_selection(override)[0] if override else SEED_CASES
        metafunc.parametrize("alert_case", cases, ids=[case["id"] for case in cases])
    if "live_case" in metafunc.fixturenames:
        if CASE_SELECTION not in config.stash:
            config.stash[CASE_SELECTION] = load_live_selection(config)
        cases, _ = config.stash[CASE_SELECTION]
        metafunc.parametrize("live_case", cases, ids=[case["id"] for case in cases])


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
