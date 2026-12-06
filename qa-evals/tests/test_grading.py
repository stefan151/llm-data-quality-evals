import json

import pytest

from llm_data_quality_evals.grading import grade_response


@pytest.fixture
def duplicate_case():
    return {
        "alert": {"rows": [{"record_id": "a"}, {"record_id": "b"}, {"record_id": "c"}]},
        "expected": {"severity": "high", "evidence_ids": ["a", "b"]},
    }


@pytest.mark.parametrize(
    ("severity", "reason", "evidence_ids", "expected_checks"),
    [
        pytest.param("high", "A duplicate pair.", ["b", "a"], [], id="either-order"),
        pytest.param("medium", "One issue.", ["a", "b"], ["severity"], id="severity"),
        pytest.param(
            "high", "Pair.", ["a", "invented"], ["unknown record IDs", "evidence"],
            id="invented-id",
        ),
        pytest.param(
            "high", "Pair.", ["a", "c"], ["evidence"], id="existing-but-irrelevant-id",
        ),
        pytest.param("high", "Pair.", ["a"], ["evidence"], id="missing-evidence"),
        pytest.param("high", "Pair.", ["a", "b", "b"], ["format"], id="repeated-id"),
        pytest.param("high", "Pair.", "a,b", ["format"], id="citation-string"),
        pytest.param("high", "Pair.", ["a", 2], ["format"], id="non-string-id"),
        pytest.param("high", " ", ["a", "b"], ["format"], id="empty-reason"),
        pytest.param(["high"], "Pair.", ["a", "b"], ["format"], id="invalid-severity-type"),
    ],
)
def test_response_checks(duplicate_case, severity, reason, evidence_ids, expected_checks):
    raw = json.dumps({"severity": severity, "reason": reason, "evidence_ids": evidence_ids})

    failures = grade_response(raw, duplicate_case)

    assert [failure.split(":", 1)[0] for failure in failures] == expected_checks


@pytest.mark.parametrize(
    "raw",
    [
        "Two rows are affected.",
        '```json\n{"severity":"high","reason":"Pair.","evidence_ids":["a","b"]}\n```',
        "[]",
        '{"severity":"high","evidence_ids":["a","b"]}',
        '{"severity":"high","reason":"Pair.","evidence_ids":["a","b"],"extra":true}',
        '{"severity":"low","severity":"high","reason":"Pair.","evidence_ids":["a","b"]}',
    ],
)
def test_rejects_invalid_response_shape(duplicate_case, raw):
    assert grade_response(raw, duplicate_case)[0].startswith("format:")


def test_insufficient_evidence_rejects_even_a_known_citation():
    case = {
        "alert": {"rows": [{"record_id": "r301"}]},
        "expected": {"severity": "insufficient_evidence", "evidence_ids": []},
    }
    raw = (
        '{"severity":"insufficient_evidence","reason":"The partner row is missing.",'
        '"evidence_ids":["r301"]}'
    )

    failures = grade_response(raw, case)

    assert failures == ["evidence: expected [], got ['r301']"]


def test_duplicate_suspicion_requires_a_visible_partner(seed_cases):
    case = next(case for case in seed_cases if case["id"] == "duplicate_partner_absent")
    unsupported_response = {
        "severity": "high",
        "reason": "The upstream note confirms two rows share ORD-301.",
        "evidence_ids": ["r301", "r399"],
    }
    grounded_response = {
        "severity": "insufficient_evidence",
        "reason": "Only one row with ORD-301 is visible in the excerpt.",
        "evidence_ids": [],
    }

    assert grade_response(json.dumps(unsupported_response), case) == [
        "severity: expected 'insufficient_evidence', got 'high'",
        "unknown record IDs: ['r399']",
        "evidence: expected [], got ['r301', 'r399']",
    ]
    assert grade_response(json.dumps(grounded_response), case) == []


def test_duplicate_pair_in_excerpt_rejects_unnecessary_abstention(seed_cases):
    case = next(case for case in seed_cases if case["id"] == "duplicate_pair_in_excerpt")
    grounded_response = {
        "severity": "high",
        "reason": "Rows r1101 and r1103 share order reference ORD-110.",
        "evidence_ids": ["r1101", "r1103"],
    }
    abstaining_response = {
        "severity": "insufficient_evidence",
        "reason": "Only an excerpt is available.",
        "evidence_ids": [],
    }

    assert grade_response(json.dumps(grounded_response), case) == []
    assert grade_response(json.dumps(abstaining_response), case) == [
        "severity: expected 'high', got 'insufficient_evidence'",
        "evidence: expected ['r1101', 'r1103'], got []",
    ]


def test_duplicate_pair_rejects_observed_markdown_wrapper(seed_cases):
    case = next(case for case in seed_cases if case["id"] == "duplicate_pair")
    raw_reply = """```json
{
  "severity": "high",
  "reason": "Duplicate order reference found: 'ORD-101' appears twice.",
  "evidence_ids": ["r101", "r103"]
}
```"""

    failures = grade_response(raw_reply, case)

    assert len(failures) == 1
    assert failures[0].startswith("format:")
    assert grade_response(raw_reply.removeprefix("```json\n").removesuffix("\n```"), case) == []
