# Prompt experiment

## What the prompt changes

Both prompts ask the model to apply the named data-quality check to the supplied rows and return JSON with its severity, reason, and citations. The candidate adds an evidence-coverage check. A complete batch can establish that there are zero issues. An excerpt can establish `high` once it shows two affected rows. If it shows just one, more affected rows could exist outside the excerpt.

The experiment sends the same alerts to the same model with both prompts. Expected labels stay with pytest. Each request starts a fresh interaction with the same model weights and severity rubric.

## Measured results

On December 4, 2026, both comparisons used Qwen2.5-1.5B-Instruct Q4_K_M with llama.cpp b12842 on a CPU GitHub Actions runner. The Chat Completions adapter used temperature `0`, an output limit of 256 tokens, and one reply per case per prompt. [Model weights](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b12842)

| Run | Prompt | Bare JSON replies | Cases passing all automated checks |
| --- | --- | ---: | ---: |
| [Initial comparison](https://github.com/stefan151/llm-data-quality-evals/actions/runs/47407626929) | Baseline | 8/13 | 1/13 |
| Initial comparison | Evidence-coverage candidate | 0/13 | 0/13 |
| [Format follow-up](https://github.com/stefan151/llm-data-quality-evals/actions/runs/47415478969) | Baseline | 8/13 | 3/13 |
| Format follow-up | Evidence coverage plus explicit bare JSON | 13/13 | 4/13 |

The initial candidate wrapped every reply in Markdown fences. The baseline did the same on `duplicate_pair`. Inside the fences, the JSON correctly returned `high` with `r101` and `r103`. The [offline regression](../tests/test_grading.py) preserves that exact reply and verifies that the wrapper alone fails the response contract. The follow-up appended a requirement to start with `{`, end with `}`, and omit Markdown.

In the follow-up, `duplicate_in_other_field` and `duplicate_null_values_are_ignored` passed the automated checks after failing under that run's baseline. `duplicate_pair` regressed. The refined candidate produced valid JSON, assigned `low`, and omitted both citations. The three cases labeled `insufficient_evidence` all failed. In `duplicate_partner_absent`, the refined reply described insufficient evidence while returning the severity `low`.

The baseline passed one case in the first run and three in the second. The results describe those individual runs. Repeated runs and a larger dataset would help estimate how stable the change is. Manual review also found a factual error in one automated pass. In `missing_zero_is_present`, the model returned the expected `low` with no citations and described the zero value as missing.

## Worked offline example

In `duplicate_partner_absent`, the upstream note suspects a duplicate, and the excerpt shows just one row with the order reference in question. The expected response is `insufficient_evidence` with an empty evidence list.

The offline regression test uses a handwritten reply that assigns `high` and cites `r301` and `r399`. The grader flags the severity, the invented `r399`, and the incorrect evidence set. A second handwritten reply abstains with no citations and passes. The test verifies grader behavior with controlled inputs.

```powershell
./.venv/Scripts/python.exe -m pytest -q -k duplicate_suspicion_requires_a_visible_partner
```

The paired case `duplicate_pair_in_excerpt` supplies both matching rows. Its offline test checks that a reply that abstains anyway triggers severity and evidence failures. Together the two cases exercise both sides of the decision.

## Record another live comparison

The offline examples use handwritten replies. Live scores should come from completed model calls. Follow the [run commands](../README.md#run-a-prompt-comparison), keep both JUnit reports and their raw replies, and use the comparison command to get pass counts and case IDs. Treat authentication, rate limits, and incomplete API responses as run errors when interpreting the scores.

| Measure | Baseline | Candidate |
| --- | --- | --- |
| Fully passing cases (passed / total) | | |
| Insufficient-evidence cases (passed / total) | | |
| Cases with invented record IDs | | |
| Regressions from baseline | — | |

Record the date, model ID, commit, and one case with an interesting outcome. Include the expected label, both replies, the grader's findings, and what the prompt change did or failed to do. If the baseline passes every case, keep that result and add a newly labeled case to probe the behavior. For an interview, pick a case you can explain from the source rows through the test outcome.

These 13 synthetic cases are a small regression suite. Repeat the experiment and test newly labeled cases before generalizing an observed change to other data or models.
