"""Run labeled alert cases against a configured model."""

import asyncio
import json
from hashlib import sha256

import pytest

from llm_alert_workflow.provider import open_model_client, triage_alert
from llm_alert_workflow.rag import retrieve_grounding
from llm_alert_workflow.settings import load_model_settings

from llm_data_quality_evals.grading import grade_response


@pytest.fixture(scope="session")
def model_settings():
    try:
        return load_model_settings()
    except ValueError as error:
        pytest.exit(str(error), returncode=pytest.ExitCode.USAGE_ERROR)


@pytest.fixture(scope="session")
def live_grounding(selected_cases):
    grounded_cases = [case for case in selected_cases if "requirement_id" in case["expected"]]
    if not grounded_cases:
        return {}
    alerts = {case["id"]: case["alert"] for case in grounded_cases}
    contexts = asyncio.run(retrieve_grounding(alerts))
    for case in grounded_cases:
        expected = case["expected"]["requirement_id"]
        found = contexts[case["id"]]["requirement"]["id"]
        if found != expected:
            raise ValueError(f"Retrieval for {case['id']} expected {expected!r}, got {found!r}.")
    return contexts


@pytest.fixture(scope="session")
def live_client(model_settings, pytestconfig, record_testsuite_property, dataset_hash, live_grounding):
    record_testsuite_property("eval_model", model_settings.model)
    record_testsuite_property("eval_api", pytestconfig.getoption("--api"))
    record_testsuite_property("eval_prompt", pytestconfig.getoption("--prompt"))
    if live_grounding:
        context_json = json.dumps(live_grounding, sort_keys=True)
        dataset_hash = sha256((dataset_hash + context_json).encode("utf-8")).hexdigest()
    record_testsuite_property("eval_dataset", dataset_hash)

    with open_model_client(model_settings) as client:
        yield client


@pytest.mark.live
def test_model_triages_alert(live_case, live_client, pytestconfig, live_grounding, model_settings):
    model = model_settings.model
    prompt_name = pytestconfig.getoption("--prompt")
    api = pytestconfig.getoption("--api")
    context = live_grounding.get(live_case["id"])
    raw = triage_alert(
        live_client,
        model=model,
        alert=live_case["alert"],
        api=api,
        prompt_name=prompt_name,
        context=context,
    )

    if context:
        print(f"Retrieved requirement: {context['requirement']['id']}")
    print(f"API: {api}\nModel: {model}\nPrompt: {prompt_name}\nRaw response:\n{raw}")
    schema = context["response_schema"] if context else None
    failures = grade_response(raw, live_case, schema=schema)

    assert not failures, "\n".join(failures)
