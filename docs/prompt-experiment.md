# Prompt experiment

## What the prompt changes

Both prompts ask the model to apply the named data-quality check to the supplied rows and return JSON with its severity, reason, and citations. The candidate adds an evidence-coverage check. A complete batch can establish that there are zero issues. An excerpt can establish `high` once it shows two affected rows. If it shows just one, more affected rows could exist outside the excerpt.

The experiment sends the same alerts to the same model with both prompts, without including the expected labels in the requests. Each request starts a fresh interaction. The model weights, examples, severity thresholds, and grading rules stay fixed across the two runs.

## Worked offline example

In `duplicate_partner_absent`, the upstream note suspects a duplicate, and the excerpt shows just one row with the order reference in question. The expected response is `insufficient_evidence` with an empty evidence list.

The offline regression test uses a handwritten reply that assigns `high` and cites `r301` and `r399`. The grader flags the severity, the invented `r399`, and the incorrect evidence set. A second handwritten reply abstains with no citations and passes. The test verifies grader behavior with controlled inputs.

```powershell
./.venv/Scripts/python.exe -m pytest -q -k duplicate_suspicion_requires_a_visible_partner
```

The paired case `duplicate_pair_in_excerpt` supplies both matching rows. Its offline test checks that a reply that abstains anyway triggers severity and evidence failures. Together the two cases exercise both sides of the decision.

## Record the live comparison

The offline examples use handwritten replies. Live scores should come from completed model calls. Follow the [run commands](../README.md#run-a-prompt-comparison), keep both JUnit reports and their raw replies, and use the comparison command to get pass counts and case IDs. Treat authentication, rate limits, and incomplete API responses as run errors when interpreting the scores.

| Measure | Baseline | Candidate |
| --- | --- | --- |
| Fully passing cases (passed / total) | | |
| Insufficient-evidence cases (passed / total) | | |
| Cases with invented record IDs | | |
| Regressions from baseline | — | |

Record the date, model ID, commit, and one case with an interesting outcome. Include the expected label, both replies, the grader's findings, and what the prompt change did or failed to do. If the baseline passes every case, keep that result and add a newly labeled case to probe the behavior. For an interview, pick a case you can explain from the source rows through the test outcome.

These 13 synthetic cases are a small regression suite. Repeat the experiment and test newly labeled cases before generalizing an observed change to other data or models.
