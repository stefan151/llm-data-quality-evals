# LLM Data Quality Evals

[![Offline tests](https://github.com/stefan151/llm-data-quality-evals/actions/workflows/tests.yml/badge.svg)](https://github.com/stefan151/llm-data-quality-evals/actions/workflows/tests.yml)

Python scans CSVs for data-quality issues and turns the findings into short alerts for a model.

- **Offline** [`tests/`](tests/) checks the scanner, grader, and rule retrieval against known inputs. The suite uses no model and runs in GitHub Actions.
- **Live** [`evals/`](evals/) sends an alert to a real model and checks its JSON, severity, and cited rows. For public-data alerts, it fetches the rule and reply schema from MCP and checks the rule citation. The expected answer stays with pytest.

## Run it

Run the offline suite from the repo root with Python 3.10+.

```powershell
python -m venv .venv
$py = './.venv/Scripts/python.exe'
& $py -m pip install -e ".[test,mcp]"
& $py -m pytest
```

On macOS or Linux, use `python3` to create the environment and `.venv/bin/python` to run the commands.

## Run one live eval locally

Download the 2.50 GB Qwen3 4B Instruct GGUF and extract the Windows x64 Vulkan build of llama.cpp. On an RTX 2060 with 6 GB of VRAM, the settings below passed the PM2.5 eval. [GGUF file](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b12977)

Replace the two paths and keep the server running.

```powershell
& '<path-to-llama-server.exe>' -m '<path-to-model.gguf>' `
  --host 127.0.0.1 --port 1234 --alias qwen3-4b-instruct-2507 `
  --ctx-size 4096 --n-gpu-layers 99 --parallel 1 --api-key local-only --no-ui
```

Set these once in **Edit environment variables for your account** under **User variables**. Restart your terminal or IDE after saving.

| Variable | Local Qwen value |
| --- | --- |
| `AI_BASE_URL` | `http://127.0.0.1:1234/v1` |
| `AI_MODEL` | `qwen3-4b-instruct-2507` |
| `AI_API_KEY` | `local-only`, the token set on your server |

Install the live dependencies and build the public-data cases once.

```powershell
$py = './.venv/Scripts/python.exe'
& $py -m pip install -e ".[test,live,mcp]"
& $py -m llm_data_quality_evals.public_data
```

Run the live suite with `& $py -m pytest -m live`, or click Run next to a test in `evals/` in PyCharm. Add `-k AIR-MISSING-001` for one case. Pytest uses the public scan report if present and the bundled alerts on a fresh checkout. [Provider setup and optional flags](docs/running.md#live-evals)

## Public data

The first run downloads two UCI datasets. The scan checks **61,203 rows** and writes five alerts of up to four rows each.

| UCI dataset | Rows | Findings |
| --- | ---: | --- |
| [Bike Sharing](https://doi.org/10.24432/C5W894), Hadi Fanaee-T | 17,379 | 0 duplicate hours, 0 mismatched rental totals |
| [Beijing PM2.5](https://doi.org/10.24432/C5JS49), Song Chen | 43,824 | 2,067 missing readings, 0 duplicate hours, 0 negative readings |

Both datasets are CC BY 4.0.

You can also fetch one dataset from UCI during the live run. This skips the separate scan command and keeps the retrieved rows in memory.

```powershell
& $py -m pytest -m live --dataset beijing_pm25
& $py -m pytest -m live --dataset bike_hourly
```

## Prompt comparison

On 13 curated alerts, Qwen2.5 1.5B went from **8 to 13 bare JSON replies** and **3 to 4 full passes**. One case regressed. [Read the experiment](docs/prompt-experiment.md)

[Add a test case or a public-data rule](docs/running.md#add-a-case)
