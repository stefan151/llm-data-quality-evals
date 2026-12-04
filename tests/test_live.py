import os

import pytest

from llm_data_quality_evals.grading import grade_response
from llm_data_quality_evals.prompts import PROMPTS
from llm_data_quality_evals.provider import assess_alert, assess_chat_alert


@pytest.fixture(scope="session")
def live_client(pytestconfig, record_testsuite_property, dataset_hash):
    if not pytestconfig.getoption("--live"):
        pytest.skip("requires --live")

    record_testsuite_property("eval_model", os.environ["OPENAI_MODEL"])
    record_testsuite_property("eval_api", pytestconfig.getoption("--api"))
    record_testsuite_property("eval_prompt", pytestconfig.getoption("--prompt"))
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

    with OpenAI(timeout=90.0, max_retries=1) as client:
        yield client


@pytest.mark.live
def test_model_triages_alert(alert_case, live_client, pytestconfig):
    model = os.environ["OPENAI_MODEL"]
    prompt_name = pytestconfig.getoption("--prompt")
    api = pytestconfig.getoption("--api")
    assess = assess_chat_alert if api == "chat" else assess_alert
    raw = assess(
        live_client,
        model=model,
        prompt=PROMPTS[prompt_name],
        alert=alert_case["alert"],
    )

    print(f"API: {api}\nModel: {model}\nPrompt: {prompt_name}\nRaw response:\n{raw}")
    failures = grade_response(raw, alert_case)

    assert not failures, "\n".join(failures)
