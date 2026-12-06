"""Summarize paired pytest JUnit reports from the live alert evals."""

import argparse
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree


LIVE_TEST = "test_model_triages_alert["


@dataclass(frozen=True)
class Report:
    model: str
    api: str
    prompt: str
    dataset: str
    cases: dict[str, bool]


def read_report(path: Path) -> Report:
    suite = next(ElementTree.parse(path).getroot().iter("testsuite"), None)
    if suite is None:
        raise ValueError(f"{path} contains no pytest test suite")

    properties = {
        entry.get("name"): entry.get("value")
        for entry in suite.findall("./properties/property")
    }
    fields = ("eval_model", "eval_api", "eval_prompt", "eval_dataset")
    if not all(properties.get(field) for field in fields):
        raise ValueError(f"{path} is missing live eval metadata")

    cases = {}
    for test in suite.findall("testcase"):
        name = test.get("name", "")
        if not name.startswith(LIVE_TEST) or not name.endswith("]"):
            continue

        case_id = name[len(LIVE_TEST):-1]
        if case_id in cases:
            raise ValueError(f"{path} contains repeated results for {case_id!r}")
        output = test.findtext("system-out", default="")
        if any(test.find(tag) is not None for tag in ("error", "skipped")) or (
            "\nRaw response:\n" not in output
        ):
            raise ValueError(f"{path} has no completed model reply for {case_id!r}")
        cases[case_id] = test.find("failure") is None

    if not cases:
        raise ValueError(f"{path} contains no live eval cases")
    return Report(
        model=properties["eval_model"],
        api=properties["eval_api"],
        prompt=properties["eval_prompt"],
        dataset=properties["eval_dataset"],
        cases=cases,
    )


def summarize(baseline: Report, candidate: Report) -> str:
    if (baseline.prompt, candidate.prompt) != ("baseline", "candidate"):
        raise ValueError("Pass the baseline report first and the candidate report second")
    if (baseline.api, baseline.model) != (candidate.api, candidate.model):
        raise ValueError("Both runs must use the same API and model")
    if baseline.dataset != candidate.dataset or baseline.cases.keys() != candidate.cases.keys():
        raise ValueError("Both runs must use the same dataset and selected cases")

    baseline_passes = {case_id for case_id, passed in baseline.cases.items() if passed}
    candidate_passes = {case_id for case_id, passed in candidate.cases.items() if passed}
    fixed = ", ".join(sorted(candidate_passes - baseline_passes)) or "none"
    regressed = ", ".join(sorted(baseline_passes - candidate_passes)) or "none"
    failed_both = ", ".join(sorted(baseline.cases.keys() - (baseline_passes | candidate_passes)))
    total = len(baseline.cases)
    return "\n".join([
        f"Model: {baseline.model} ({baseline.api})",
        f"Baseline: {len(baseline_passes)}/{total} passed",
        f"Candidate: {len(candidate_passes)}/{total} passed",
        f"Fixed: {fixed}",
        f"Regressed: {regressed}",
        f"Failed in both: {failed_both or 'none'}",
    ])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Baseline JUnit XML report")
    parser.add_argument("candidate", type=Path, help="Candidate JUnit XML report")
    args = parser.parse_args()
    try:
        comparison = summarize(read_report(args.baseline), read_report(args.candidate))
    except (ValueError, OSError, ElementTree.ParseError) as error:
        parser.error(str(error))
    print(comparison)


if __name__ == "__main__":
    main()
