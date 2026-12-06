import asyncio
import json
import sys
from hashlib import sha256
from io import BytesIO

import pytest

from llm_alert_workflow import public_data
from llm_alert_workflow.knowledge import ALERT_CONTRACT, TRIAGE_CONTRACT, search_requirements
from llm_alert_workflow.rag import grounded_prompt, retrieve_grounding

from llm_data_quality_evals.grading import grade_response
from llm_data_quality_evals.public_data import scan_dataset


@pytest.fixture
def public_air_scan(tmp_path):
    path = tmp_path / "beijing_pm25.csv"
    path.write_text(
        "No,year,month,day,hour,pm2.5\n"
        "1,2010,1,1,0,NA\n"
        "2,2010,1,1,1,0\n"
        "3,2010,1,1,2,-1\n",
        encoding="utf-8",
    )
    return scan_dataset(tmp_path, "beijing_pm25")


@pytest.mark.parametrize(
    ("dataset", "query", "rule"),
    [
        ("bike_hourly", "duplicate timestamp", "BIKE-HOUR-001"),
        ("beijing_pm25", "duplicate timestamp", "AIR-HOUR-001"),
        ("bike_hourly", "reconcile total rentals", "BIKE-TOTAL-001"),
        ("beijing_pm25", "missing pm25", "AIR-MISSING-001"),
        ("beijing_pm25", "range pm25", "AIR-RANGE-001"),
    ],
)
def test_retrieval_prioritizes_the_rule_for_the_selected_dataset(dataset, query, rule):
    hits = search_requirements(dataset, query)

    assert hits[0]["id"] == rule
    assert all(hit["dataset"] == dataset for hit in hits)


def test_unrelated_query_returns_no_requirements():
    assert search_requirements("bike_hourly", "invoices") == []


def test_public_scan_separates_missing_values_and_invalid_numbers(public_air_scan):
    findings = public_air_scan["findings"]

    assert findings["AIR-HOUR-001"]["record_ids"] == []
    assert findings["AIR-MISSING-001"]["record_ids"] == ["r000001"]
    assert findings["AIR-RANGE-001"]["record_ids"] == ["r000003"]


def test_uci_api_scan_checks_the_csv_and_normalizes_missing_values(monkeypatch):
    metadata_url = "https://archive.ics.uci.edu/api/dataset?id=381"
    csv_url = "https://archive.ics.uci.edu/static/public/381/data.csv"
    contents = b"year,month,day,hour,pm2.5\n2010,1,1,0,NaN\n2010,1,1,1,0\n"
    responses = {
        metadata_url: json.dumps({"data": {"data_url": csv_url}}).encode(),
        csv_url: contents,
    }
    requested = []

    def fetch(url, *, timeout):
        requested.append(url)
        return BytesIO(responses[url])

    source = {**public_data.SOURCES["beijing_pm25"], "api_sha256": sha256(contents).hexdigest()}
    monkeypatch.setitem(public_data.SOURCES, "beijing_pm25", source)
    monkeypatch.setattr(public_data, "urlopen", fetch)

    scan = public_data.scan_api_dataset("beijing_pm25")

    assert requested == [metadata_url, csv_url]
    assert scan["rows_scanned"] == 2
    assert scan["findings"]["AIR-MISSING-001"]["record_ids"] == ["r000001"]

    source["api_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="checksum changed"):
        public_data.scan_api_dataset("beijing_pm25")


def test_bike_scan_checks_unique_hours_and_reconciles_rentals(tmp_path):
    path = tmp_path / "bike_hourly.csv"
    path.write_text(
        "dteday,hr,casual,registered,cnt\n"
        "2011-01-01,0,3,13,16\n"
        "2011-01-01,0,4,14,17\n"
        "2011-01-01,1,0,0,0\n",
        encoding="utf-8",
    )

    findings = scan_dataset(tmp_path, "bike_hourly")["findings"]

    assert findings["BIKE-HOUR-001"]["record_ids"] == ["r000001", "r000002"]
    assert findings["BIKE-TOTAL-001"]["record_ids"] == ["r000002"]


def test_grounded_case_rejects_a_rule_citation_from_another_dataset(public_air_scan):
    case = next(case for case in public_air_scan["cases"] if case["id"] == "AIR-MISSING-001")
    reply = {**case["expected"], "reason": "One row has a null measurement."}
    assert grade_response(json.dumps(reply), case) == []

    reply["requirement_id"] = "BIKE-TOTAL-001"
    assert grade_response(json.dumps(reply), case) == [
        "requirement citation: expected 'AIR-MISSING-001', got 'BIKE-TOTAL-001'"
    ]


def test_mcp_exposes_contracts_and_scans_only_configured_datasets(tmp_path, public_air_scan):
    mcp = pytest.importorskip("mcp")
    server = mcp.StdioServerParameters(
        command=sys.executable,
        args=["-m", "llm_alert_workflow.mcp_server", "--data-dir", str(tmp_path)],
    )

    async def inspect():
        transport = mcp.stdio_client(server, errlog=sys.stderr)
        async with mcp.Client(transport, read_timeout_seconds=20.0) as client:
            tools = await client.list_tools()
            resources = await client.list_resources()
            report = await client.call_tool("scan_dataset", {"dataset": "beijing_pm25"})
            unknown = await client.call_tool("scan_dataset", {"dataset": "../outside"})

        assert {tool.name for tool in tools.tools} == {"scan_dataset", "search_requirements"}
        assert {str(resource.uri) for resource in resources.resources} == {
            ALERT_CONTRACT, TRIAGE_CONTRACT
        }
        assert report.structured_content["rows_scanned"] == public_air_scan["rows_scanned"]
        assert report.structured_content["affected_rows_by_requirement"]["AIR-MISSING-001"] == 1
        assert "expected" not in json.dumps(report.structured_content)
        assert unknown.is_error

    asyncio.run(inspect())


def test_live_prompt_context_retrieves_a_rule_and_contract_over_mcp(public_air_scan):
    pytest.importorskip("mcp")
    case = next(case for case in public_air_scan["cases"] if case["id"] == "AIR-MISSING-001")

    context = asyncio.run(retrieve_grounding({case["id"]: case["alert"]}))[case["id"]]
    prompt = grounded_prompt(context, "candidate")

    assert context["alert_schema"]["$id"] == ALERT_CONTRACT
    assert context["response_schema"]["$id"] == TRIAGE_CONTRACT
    assert context["requirement"]["id"] == "AIR-MISSING-001"
    assert "AIR-MISSING-001" in prompt
    assert "r000001" not in prompt
    reply = {**case["expected"], "reason": "One row has a null measurement."}
    assert grade_response(json.dumps(reply), case, schema=context["response_schema"]) == []
