# LLM Data Quality Evals

[![Offline tests](https://github.com/stefan151/llm-data-quality-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/stefan151/llm-data-quality-evals/actions/workflows/tests.yml)

Python scans CSVs for data-quality issues. The model gets a short alert and the applicable rule.

- [`tests/`](tests/) checks the scanner, grader, and local MCP integration without calling a model.
- [`evals/`](evals/) calls a model and uses pytest to grade its JSON, severity, and citations.

For the public datasets, the eval fetches the rule and JSON schemas from a local MCP server. Each alert shows up to four rows. The expected answer stays with pytest.

## Run it

Python 3.10+ and PowerShell. No model key needed.

```powershell
python -m venv .venv
$py = './.venv/Scripts/python.exe'
& $py -m pip install -e ".[test,mcp]"
& $py -m pytest -q tests/
& $py -m llm_data_quality_evals.public_data
```

On macOS or Linux, use `python3` to create the environment and `.venv/bin/python` to run the remaining commands.

The last command scans **61,203 rows** and writes five eval cases to `reports/public/rag-cases.json`.

| UCI dataset | Rows | Findings |
| --- | ---: | --- |
| [Bike Sharing](https://doi.org/10.24432/C5W894), Hadi Fanaee-T | 17,379 | 0 duplicate hours, 0 mismatched rental totals |
| [Beijing PM2.5](https://doi.org/10.24432/C5JS49), Song Chen | 43,824 | 2,067 missing readings, 0 duplicate hours, 0 negative readings |

Both datasets are CC BY 4.0.

## Prompt comparison

On 13 curated alerts, Qwen went from **8 to 13 bare JSON replies** and **3 to 4 full passes**. One case regressed. [Read the experiment and see the failure.](docs/prompt-experiment.md)

- [Run a live eval with Gemini, OpenAI, or a local model](docs/running.md#live-evals)
- [Add a test case or a public-data rule](docs/running.md#add-a-case)
