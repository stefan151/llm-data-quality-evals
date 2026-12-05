# Running the evals

Start with the [offline setup](../README.md#run-it). These examples use its PowerShell variable `$py`. Install the model client before a live run.

```powershell
& $py -m pip install -e ".[test,live,mcp]"
```

## Live evals

Set `AI_API_KEY` and `AI_MODEL` in your environment. Choose a model ID your provider serves. On Windows, [set user variables once](../README.md#run-one-live-eval-locally) and restart your terminal or IDE.

| Provider | `AI_BASE_URL` | `--api` | Key |
| --- | --- | --- | --- |
| OpenAI | Unset | `responses` | OpenAI API key |
| [Gemini](https://aistudio.google.com/docs/openai) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `chat` | [Google AI Studio key](https://aistudio.google.com/apikey) |
| [Local, e.g. LM Studio](https://lmstudio.ai/docs/developer/openai-compat) | `http://127.0.0.1:1234/v1` | `chat` | Server token or `local-only` if authentication is off |

Set `$api` for your provider. Run one public case before spending requests on the full set.

```powershell
$api = 'chat'
$cases = 'reports/public/rag-cases.json'
& $py -m pytest -q evals/ --live --api $api --rag --cases $cases -k AIR-MISSING-001
```

To run the 13 curated alerts, drop `--rag`, `--cases`, and `-k`.

## Compare prompts

Use the same model, API, and cases. Run both commands even if pytest reports failed cases.

```powershell
& $py -m pytest -q evals/ --live --api $api --rag --cases $cases --prompt baseline --junitxml=reports/baseline.xml
& $py -m pytest -q evals/ --live --api $api --rag --cases $cases --prompt candidate --junitxml=reports/candidate.xml
& $py -m llm_data_quality_evals.compare reports/baseline.xml reports/candidate.xml
```

The XML holds the raw replies. The comparison lists improvements and regressions and flags missing replies. Treat provider errors separately from failed assertions.

## Add a case

Add an object to [`cases/alerts.json`](../cases/alerts.json) with a unique `id`, the input in `alert`, and the labeled severity and evidence IDs in `expected`. Run `pytest -q tests/ -k your_case_id` in the project environment.

For a public-data rule, edit [`requirements.v1.json`](../src/llm_data_quality_evals/knowledge/requirements.v1.json), add a scanner and retrieval test in [`test_rag.py`](../tests/test_rag.py), and regenerate `rag-cases.json`.

## Scan synthetic orders

The generator records the IDs of injected duplicates, missing values, and outliers so tests can check the scanner against known answers.

```powershell
& $py -m llm_data_quality_evals.batch generate reports/batch/orders.csv --rows 10000 --seed 42
& $py -m llm_data_quality_evals.batch scan reports/batch/orders.csv --output reports/batch/scan.json
```

Pass the scan report to pytest with `--cases reports/batch/scan.json`. Leave out `--rag` for order alerts.

## Connect an MCP host

Use the virtual environment's Python as the stdio command. Pass `-m llm_data_quality_evals.mcp_server --data-dir <absolute-path-to-reports/public>`. The server exposes `search_requirements`, `scan_dataset`, and the schemas at `contracts://quality/alert/v1` and `contracts://quality/triage/v1`.
