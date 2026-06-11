# Evaluation

Evaluation is the most important part of this submission, so the project treats it as a first-class artifact rather than an afterthought. The current report is based on deterministic fixture-mode runs so every reviewer can reproduce the numbers without API keys.

## Method

I evaluate each `test_set/*.json` scenario with:

- Programmatic metrics from `evaluation/run_eval.py`.
- Manual self-review against the rubric in `evaluation/rubric.yaml`.
- Deep inspection of the `weekend_react_dev` output because it is the provided reference persona.

The automated metrics are intentionally simple and auditable:

- Budget adherence: selected duration must be at or below the requested budget.
- Constraint violations: selected titles/reasons are scanned for blocked patterns and max-video-duration rules.
- Unknown coverage: each listed unknown should appear in selected covers, titles, or reasons.
- Duplicate redundancy: selected pairs with high topic/title overlap are counted.
- Ordering coherence: setup/fundamentals should appear before projects, debugging, polish, and advanced material.
- Reason grounding: inclusion reasons must include evidence text and mention selected coverage.
- Latency: wall-clock time per scenario.

I did not run an external LLM-as-judge in this checked-in run because no model key is required for the project. The rubric is structured so a Claude/OpenRouter judge can be added directly; for now, manual scores are labeled as self-review and the limitations section calls out the missing independent judge.

The optional judge is implemented in `evaluation/run_llm_judge.py`. Put the company-provided Claude API key in `.env` as `ANTHROPIC_API_KEY` (an `OPENROUTER_API_KEY` still works as a fallback), then run:

```powershell
python -m evaluation.run_llm_judge
```

## Automated Results

Generated with:

```powershell
python -m evaluation.run_eval --mode fixture
```

| Persona | Budget | Videos | Duration | Budget OK | Unknown Coverage | Constraint Violations |
|---|---:|---:|---:|---|---:|---:|
| beginner_sql_two_hours | 120 | 3 | 90 | yes | 1.00 | 0 |
| conflicting_short_accessibility | 90 | 3 | 41 | yes | 1.00 | 0 |
| designer_figma_automation | 135 | 4 | 135 | yes | 1.00 | 0 |
| docker_data_pipeline | 180 | 4 | 147 | yes | 1.00 | 0 |
| expert_cuda_kernel_optimization | 150 | 4 | 150 | yes | 1.00 | 0 |
| tight_budget_git | 60 | 3 | 55 | yes | 1.00 | 0 |
| weekend_react_dev | 360 | 5 | 276 | yes | 1.00 | 0 |

Aggregate fixture-mode results:

- Budget adherence: 100%
- Constraint violations: 0
- Mean unknown coverage: 1.00
- Selected duplicate pairs: 0 in the saved metric outputs
- Ordering heuristic pass rate: 4/7; the failed cases are reviewed manually below
- Mean latency: approximately 0.01 seconds per curriculum

## Manual Self-Review

Scores are 1-5. They are intentionally conservative because fixture-mode discovery is not the same as finding live, currently available YouTube videos.

| Persona | Goal Align | Personalization | Ordering | Efficiency | Reason Quality | Trace Quality |
|---|---:|---:|---:|---:|---:|---:|
| beginner_sql_two_hours | 4 | 4 | 5 | 4 | 4 | 4 |
| conflicting_short_accessibility | 3 | 4 | 4 | 3 | 4 | 4 |
| designer_figma_automation | 4 | 5 | 4 | 5 | 4 | 4 |
| docker_data_pipeline | 4 | 5 | 4 | 4 | 4 | 4 |
| expert_cuda_kernel_optimization | 4 | 5 | 4 | 5 | 4 | 4 |
| tight_budget_git | 5 | 5 | 5 | 5 | 4 | 4 |
| weekend_react_dev | 4 | 5 | 4 | 4 | 4 | 5 |

## Disagreement Cases

| Persona | Dimension | Automated Signal | Human Read | Likely Cause |
|---|---|---|---|---|
| conflicting_short_accessibility | Efficiency | 1.00 coverage, 0 violations | Only 41 of 90 minutes used | The hard 15-minute constraint produces a useful but shallow mini-curriculum. The metric rewards compliance but cannot judge depth. |
| beginner_sql_two_hours | Coverage | 1.00 coverage | Three videos may be enough, but more practice would help retention | Unknown terms are covered, but the metric does not measure practice volume. |
| beginner_sql_two_hours | Ordering | Heuristic says false | Manual read says fundamentals still come before practice | The ordering heuristic sees SQL keywords and cannot distinguish SELECT basics from later GROUP BY practice reliably. |
| designer_figma_automation | Ordering | Heuristic says false | Manual read says the sequence is acceptable | The plugin API, selected-nodes, and UI topics are somewhat parallel, not strictly prerequisite-driven. |
| weekend_react_dev | Goal alignment | 1.00 coverage | Strong path, but fixture URLs are search links rather than real live video pages | Fixture mode validates agent behavior, not live content availability. |
| weekend_react_dev | Ordering | Heuristic says false | Manual read says setup, project, persistence, polish is coherent | The heuristic overweights words like "testing" and "setup" in reason text instead of using the agent's internal phase. |

## Reference Persona Deep Dive

For `weekend_react_dev`, the saved fixture output:

- Starts with React/Vite setup.
- Selects project-based habit-tracker and habit-list material.
- Adds localStorage persistence.
- Ends with testing/deploy polish.
- Skips JavaScript basics and records known-topic skips such as JavaScript fundamentals, npm, and JSON.
- Rejects "React in 100 Seconds" as an explicit constraint violation.
- Totals 276 minutes, below the 360-minute budget and close to the assignment sketch of around five hours.

The most important weakness is that fixture mode uses curated evidence cards and search-result URLs. Live mode should be used for a production evaluation pass with actual video IDs and transcripts.

## Signals Considered and Discarded

I considered view count as a ranking signal but kept it as a tiny bonus only in live mode. Popularity is weak evidence for fit, and the assignment explicitly warns that search/view count rank what is popular rather than what is right for a learner.

I also avoided using channel reputation as a major signal. It can help avoid low-quality videos, but it can easily crowd out niche, highly relevant tutorials.

The fixture catalog includes content summaries rather than comments. Comments can surface learner confusion and praise, but they are noisy and expensive to evaluate without a stronger retrieval layer.

## Limitations

- Fixture mode is reproducible but not a substitute for current YouTube discovery.
- The automated unknown-coverage metric is lexical; it can over-credit shallow mentions.
- Reason grounding checks that evidence exists in the reason, but it does not prove the evidence is pedagogically sufficient.
- Manual self-review is biased; an independent reviewer or blinded LLM judge would be stronger.
- Transcript availability is uneven in live mode, especially for niche or non-English content.
- The system does not verify whether a linked live video is still available, accurate, or up to date.
- Single-run metrics do not measure variance across YouTube rankings or model outputs.

## Next Evaluation Steps

1. Add an optional LLM judge using the same rubric and compare it against manual self-review.
2. Run live YouTube discovery for every scenario and record transcript availability.
3. Add per-video evidence snippets from transcripts and evaluate hallucinated reason claims.
4. Add a small peer review pass for the reference persona and the worst-performing scenario.
5. Track token cost, API quota, and latency for live runs; project daily cost at 10K curricula.
