# LLM Data Quality Evals

[![Offline eval checks](https://github.com/stefan151/llm-data-quality-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/stefan151/llm-data-quality-evals/actions/workflows/tests.yml)

A Python and pytest evaluation harness for LLM data-quality triage. It tests whether a model can read synthetic order records, judge the severity of a data-quality alert, and cite the rows that support its decision.

The project exercises two SDET skills together. The offline suite tests the response contract, API adapters, and report comparison. The opt-in suite measures how a model responds to the same cases under two prompts.

In a live Qwen run, the refined candidate returned bare JSON for all 13 alerts. It passed all automated checks on 4 cases, compared with 3 for the paired baseline. The [experiment notes](docs/prompt-experiment.md#measured-results) show the formatting failure, the case that regressed, and the errors still present in valid JSON.

## Run the offline suite

Use Python 3.10 or later. If you already have pytest 8 or 9, run `python -m pytest -q -m "not live"` from the repository root.

For a fresh environment on Windows PowerShell:

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -e ".[test]"
./.venv/Scripts/python.exe -m pytest -q -m "not live"
```

On macOS or Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m pytest -q -m 'not live'
```

[GitHub Actions](.github/workflows/tests.yml) runs the offline suite with Python 3.12 on pushes and pull requests.

## Dataset and checks

The [13 labeled alerts](cases/alerts.json) contain synthetic order records. Each case has an `alert` sent to the model and an `expected` label used locally by pytest. The alert identifies the rule, field, visible rows, and whether those rows are complete or an excerpt.

| Alert | Cases cover |
| --- | --- |
| Duplicate | Confirmed pairs in complete data and excerpts, an irrelevant field, repeated nulls, and a missing duplicate partner |
| Missing value | A null, an omitted field, whitespace, a valid zero, and one affected row in an excerpt |
| Outlier | A value just beyond a bound, values on both sides of a range, inclusive boundaries, and missing bounds |

The severity rubric uses `high` for two or more affected rows, `medium` for exactly one, `low` for an established zero, and `insufficient_evidence` when the alert cannot establish severity. In `duplicate_pair_in_excerpt`, two visible rows share the same order reference, so their IDs establish `high` even though the rest of the batch is unavailable.

The [grader](src/llm_data_quality_evals/grading.py) checks the JSON contract, exact severity, whether cited IDs exist in the alert, and whether they match the labeled evidence set. Citation order is ignored. Reasons must be non-empty strings. Review the factual accuracy of the reasoning manually.

To add an eval, give the case a unique `id`, write the input under `alert`, and label the result under `expected`. Pytest uses the ID to name the case in the offline label checks and live evals. For a worked example, run `python -m pytest -q -m "not live" -k duplicate_pair_in_excerpt`.

## Run a prompt comparison

The [baseline and candidate prompts](src/llm_data_quality_evals/prompts.py) share the same rubric. The candidate spells out when to abstain, including excerpts that fall short of proving `high`, suspected duplicates without a visible partner, and outlier checks with a missing bound. It also explicitly requires bare JSON. These are instructions given at inference time. Both runs should use the same model, API endpoint, and settings.

For OpenAI Responses, use PowerShell 7 and choose a model available to your API account. Each run makes one request per case before any transient retries.

```powershell
./.venv/Scripts/python.exe -m pip install -e ".[test,live]"
$env:OPENAI_API_KEY = Read-Host 'OpenAI API key' -MaskInput
$env:OPENAI_MODEL = Read-Host 'OpenAI model ID'
./.venv/Scripts/python.exe -m pytest -q -m live --live --prompt baseline --junitxml=reports/baseline.xml
./.venv/Scripts/python.exe -m pytest -q -m live --live --prompt candidate --junitxml=reports/candidate.xml
./.venv/Scripts/python.exe -m llm_data_quality_evals.compare reports/baseline.xml reports/candidate.xml
```

On macOS or Linux, set `OPENAI_API_KEY` and `OPENAI_MODEL` in your shell environment and use `.venv/bin/python` in the same commands. [OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart)

For a running local OpenAI-compatible Chat Completions server, set the following variables, then add `--api chat` to both pytest commands. Use the server's own API token if it requires authentication. [LM Studio OpenAI-compatible API](https://lmstudio.ai/docs/developer/openai-compat)

```powershell
$env:OPENAI_BASE_URL = "http://127.0.0.1:1234/v1"
$env:OPENAI_API_KEY = "local-only"
$env:OPENAI_MODEL = Read-Host 'Model ID served by your local endpoint'
```

A failing case gives a nonzero pytest exit code and shows the failed checks and raw reply. Run both prompts even if the baseline fails. The XML reports include every case ID and raw reply. The comparison command reports pass counts, newly passing cases, regressions, and cases that failed under both prompts. It checks that the model, API, dataset, and selected cases match and flags runs with missing replies.

## Repository map

| File | Purpose |
| --- | --- |
| [`cases/alerts.json`](cases/alerts.json) | Synthetic input and tester-labeled answers |
| [`prompts.py`](src/llm_data_quality_evals/prompts.py) | Instructions given to the model |
| [`grading.py`](src/llm_data_quality_evals/grading.py) | Deterministic checks applied to each reply |
| [`test_live.py`](tests/test_live.py) | One API eval per labeled case |
| [`compare.py`](src/llm_data_quality_evals/compare.py) | Paired outcome summary from pytest reports |
