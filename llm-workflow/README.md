# LLM alert workflow

This project takes a data-quality alert, retrieves its rule through MCP when the alert names a dataset, and asks the configured model to triage it. It prints the model's reply so you can inspect it.

From the repository root, install the workflow and try the example with a running model server.

```text
python -m pip install -e ./llm-workflow
python -m llm_alert_workflow llm-workflow/examples/pm25_alert.json
```

Set `AI_MODEL`, `AI_API_KEY`, and the provider's `AI_BASE_URL` in your environment. The command defaults to Chat Completions and the candidate prompt. [Local Qwen setup](../README.md#run-one-live-eval-locally)

The UCI scanner and the MCP rules live here. The expected answers and pass/fail checks live in [qa-evals](../qa-evals/).
