# Running the evals

Start with the [project setup](../README.md#run-it) and run these commands from the repo root. The QA project uses the workflow package to make model calls.

## Live evals

Set `AI_API_KEY` and `AI_MODEL` in your environment. Choose a model ID your provider serves. On Windows, [set user variables once](../README.md#run-one-live-eval-locally) and restart your terminal or IDE.

| Provider | `AI_BASE_URL` | API | Key |
| --- | --- | --- | --- |
| OpenAI | Unset | `chat` or `responses` | OpenAI API key |
| [Gemini](https://aistudio.google.com/docs/openai) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `chat` | [Google AI Studio key](https://aistudio.google.com/apikey) |
| [Local, e.g. LM Studio](https://lmstudio.ai/docs/developer/openai-compat) | `http://127.0.0.1:1234/v1` | `chat` | Server token or `local-only` if authentication is off |

Plain `pytest` runs offline tests. Use `-m live` to run the model tests, or run a test under `qa-evals/evals/` directly in your IDE. The default is Chat Completions with the candidate prompt.

```powershell
& $py -m pytest -m live
```

Live evals use `reports/public/rag-cases.json` after you run the public scan. A fresh checkout starts with the 13 cases in `qa-evals/cases/alerts.json`. Cases with a requirement citation retrieve that rule and the schemas automatically.

| Optional flag | What it changes |
| --- | --- |
| `-k AIR-MISSING-001` | Run a single case by its name. |
| `-s` | Show the model's raw reply in the console. |
| `--cases qa-evals/cases/alerts.json` | Use a different case file or scan report. This example selects the curated alerts. |
| `--dataset beijing_pm25` | Fetch one dataset directly from UCI and build its cases in memory. Also accepts `bike_hourly`. |
| `--api responses` | Use the Responses endpoint with a compatible provider. |
| `--prompt baseline` | Use the original instructions for a prompt comparison. |

Use `--dataset` or `--cases` for a given run. The UCI route resolves the CSV through the public API and checks its pinned SHA-256 before scanning. It needs internet access, and the model still receives the same kind of short alert. [UCI API reference implementation](https://github.com/uci-ml-repo/ucimlrepo)

## Compare prompts

Use the same model, API, and cases. Run both commands even if pytest reports failed cases.

```powershell
& $py -m pytest -m live --prompt baseline --junitxml=reports/baseline.xml
& $py -m pytest -m live --junitxml=reports/candidate.xml
& $py -m llm_data_quality_evals.compare reports/baseline.xml reports/candidate.xml
```

The XML holds the raw replies. The comparison lists improvements and regressions and flags missing replies. Treat provider errors separately from failed assertions.

## Add a case

Add an object to [`qa-evals/cases/alerts.json`](../qa-evals/cases/alerts.json) with a unique `id`, the input in `alert`, and the labeled severity and evidence IDs in `expected`. Run `pytest -q -k your_case_id` in the project environment.

For a public-data rule, edit [`requirements.v1.json`](../llm-workflow/src/llm_alert_workflow/knowledge/requirements.v1.json), add a scanner and retrieval test in [`test_rag.py`](../qa-evals/tests/test_rag.py), and regenerate `rag-cases.json`.

## Scan synthetic orders

The generator records the IDs of injected duplicates, missing values, and outliers so tests can check the scanner against known answers.

```powershell
& $py -m llm_data_quality_evals.batch generate reports/batch/orders.csv --rows 10000 --seed 42
& $py -m llm_data_quality_evals.batch scan reports/batch/orders.csv --output reports/batch/scan.json
```

To send those alerts to the model, run `pytest -m live --cases reports/batch/scan.json`.

## Connect an MCP host

Use the virtual environment's Python as the stdio command. Pass `-m llm_alert_workflow.mcp_server --data-dir <absolute-path-to-reports/public>`. The server exposes `search_requirements`, `scan_dataset`, and the schemas at `contracts://quality/alert/v1` and `contracts://quality/triage/v1`.
