# QA evals

This project owns the labeled alerts, pytest setup, grader, and report comparison. A live test sends the alert to `llm_alert_workflow` and checks the returned reply against the case's expected answer.

For a new alert, start in `cases/alerts.json`. [conftest.py](conftest.py) picks the case file for the run. [pytest_options.py](src/llm_data_quality_evals/pytest_options.py) defines the optional flags.

From the repository root, install both projects in the same Python environment.

```text
python -m pip install -e ./llm-workflow -e ./qa-evals
python -m pytest
python -m pytest -m live -k AIR-MISSING-001
```

The last command needs a configured model and a prepared public-case report. Run `python -m llm_data_quality_evals.public_data` to build that report or add `--dataset beijing_pm25` to fetch the data on demand. [Run guide](../docs/running.md)
