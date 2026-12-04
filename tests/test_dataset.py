import json

from llm_data_quality_evals.grading import grade_response


def test_seed_case_ids_are_unique(seed_cases):
    case_ids = [case["id"] for case in seed_cases]
    assert case_ids
    assert len(case_ids) == len(set(case_ids))


def test_seed_case_label_matches_the_response_contract(alert_case):
    rows = alert_case["alert"]["rows"]
    row_ids = [row["record_id"] for row in rows]
    assert len(row_ids) == len(set(row_ids))

    expected = alert_case["expected"]
    severity = expected["severity"]
    evidence_count = len(expected["evidence_ids"])
    if severity == "high":
        assert evidence_count >= 2
    elif severity == "medium":
        assert evidence_count == 1
    else:
        assert evidence_count == 0

    reference_response = {**expected, "reason": "Reference-label contract check."}
    assert grade_response(json.dumps(reference_response), alert_case) == []
