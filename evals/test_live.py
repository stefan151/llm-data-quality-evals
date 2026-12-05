"""Run labeled alert cases against a configured model."""

import asyncio
import json
from hashlib import sha256

import pytest

from llm_data_quality_evals.grading import grade_response
from llm_data_quality_evals.prompts import PROMPTS
from llm_data_quality_evals.provider import assess_alert, assess_chat_alert
from llm_data_quality_evals.rag import grounded_prompt, retrieve_grounding
from llm_data_quality_evals.settings import load_model_settings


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
    try:
        return asyncio.run(retrieve_grounding(grounded_cases))
    except ModuleNotFoundError as error:
        if error.name not in {"mcp", "jsonschema"}:
            raise
        pytest.exit(
            'Install the MCP extra with python -m pip install -e ".[test,live,mcp]".',
            returncode=pytest.ExitCode.USAGE_ERROR,
        )


@pytest.fixture(scope="session")
def live_client(model_settings, pytestconfig, record_testsuite_property, dataset_hash, live_grounding):
    record_testsuite_property("eval_model", model_settings.model)
    record_testsuite_property("eval_api", pytestconfig.getoption("--api"))
    record_testsuite_property("eval_prompt", pytestconfig.getoption("--prompt"))
    if live_grounding:
        context_json = json.dumps(live_grounding, sort_keys=True)
        dataset_hash = sha256((dataset_hash + context_json).encode("utf-8")).hexdigest()
    record_testsuite_property("eval_dataset", dataset_hash)

    try:
        from openai import OpenAI
    except ModuleNotFoundError as error:
        if error.name != "openai":
            raise
        pytest.exit(
            'Install the live extra with python -m pip install -e ".[test,live]".',
            returncode=pytest.ExitCode.USAGE_ERROR,
        )

    with OpenAI(
        api_key=model_settings.api_key,
        base_url=model_settings.base_url,
        timeout=90.0,
        max_retries=1,
    ) as client:
        yield client


@pytest.mark.live
def test_model_triages_alert(live_case, live_client, pytestconfig, live_grounding, model_settings):
    model = model_settings.model
    prompt_name = pytestconfig.getoption("--prompt")
    api = pytestconfig.getoption("--api")
    assess = assess_chat_alert if api == "chat" else assess_alert
    context = live_grounding.get(live_case["id"])
    prompt = grounded_prompt(context, prompt_name) if context else PROMPTS[prompt_name]
    raw = assess(
        live_client,
        model=model,
        prompt=prompt,
        alert=live_case["alert"],
    )

    if context:
        print(f"Retrieved requirement: {context['requirement']['id']}")
    print(f"API: {api}\nModel: {model}\nPrompt: {prompt_name}\nRaw response:\n{raw}")
    schema = context["response_schema"] if context else None
    failures = grade_response(raw, live_case, schema=schema)

    assert not failures, "\n".join(failures)
