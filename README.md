# Learning Curriculum Builder

An AI-style curriculum agent for the RapidCanvas take-home. It takes a learning goal, a time budget, and learner context, then returns a ranked YouTube curriculum with durations, fit reasons, skipped-known-topic notes, and a reasoning trace.

The implementation is intentionally small and reviewable. It can use the YouTube Data API when `YOUTUBE_API_KEY` is set, and it also ships with a transparent fixture catalog so the project runs end-to-end without secrets or quota.

## Quick Start

```powershell
python -m curriculum_builder --input test_set/weekend_react_dev.json --output outputs/weekend_react_dev.json --markdown-output outputs/weekend_react_dev.md --mode fixture
```

Run the full evaluation set:

```powershell
python -m evaluation.run_eval --mode fixture
```

Run the optional LLM-as-judge pass after evaluation:

```powershell
# Put the provided Claude API key in .env first as ANTHROPIC_API_KEY=...
python -m evaluation.run_llm_judge
```

For live YouTube metadata discovery:

```powershell
$env:YOUTUBE_API_KEY="your-key"
python -m curriculum_builder --input test_set/weekend_react_dev.json --mode live
```

## Example Input

```json
{
  "persona_id": "weekend_react_dev",
  "goal": "Build a small React app this weekend, something like a habit tracker with local storage",
  "time_budget_minutes": 360,
  "user_context": {
    "background": "Python backend engineer, 5 years experience",
    "known": ["JavaScript fundamentals", "HTTP", "REST", "JSON", "Git", "npm"],
    "unknown": ["React", "JSX", "Vite tooling", "React hooks", "Component patterns"],
    "constraints": "I prefer project-based content. Avoid pure-theory lectures and 'in 100 seconds' surface intros."
  }
}
```

The fixture run selects five React-focused videos totaling 276 minutes: Vite setup, habit tracker project, hooks/state practice, localStorage persistence, and final testing/deploy polish. It explicitly rejects the "React in 100 Seconds" fixture because that violates the persona constraint.

## Architecture

```text
request JSON
  -> validation
  -> query planning
  -> discovery (YouTube API or fixture catalog)
  -> enrichment (metadata, summaries, optional transcripts)
  -> hard filtering (duration, constraint phrases)
  -> scoring (goal fit, unknown coverage, known-topic penalty)
  -> deduplication + budget packing
  -> reason writing + trace
  -> JSON / Markdown output
```

Module map:

- `curriculum_builder/models.py`: request, candidate, and output data contracts.
- `curriculum_builder/pipeline/query_planner.py`: deterministic search query generation from goals and gaps.
- `curriculum_builder/pipeline/discovery.py`: YouTube Data API integration plus fixture fallback.
- `curriculum_builder/pipeline/enrichment.py`: optional transcript loading and evidence-card completion.
- `curriculum_builder/pipeline/filtering.py`: hard constraints such as duration and blocked phrases.
- `curriculum_builder/pipeline/ranker.py`: scoring, phase ordering, deduplication, and budget packing.
- `curriculum_builder/pipeline/reasoner.py`: structured output and human-readable Markdown.
- `evaluation/run_eval.py`: batch runner and automated metrics.

## Design Decisions

Discovery uses a two-path strategy: live YouTube API when a key exists, fixtures otherwise. This makes the submission runnable for reviewers without secrets, while keeping the production path pointed at real metadata and optional transcripts.

The scorer is deterministic rather than framework-heavy. It rewards unknown-topic coverage, project format when requested, transcript or summary evidence, and domain-specific goal matches; it penalizes known-topic leakage and broad generic matches like "app" when they are not tied to the learner's gaps.

Budget packing is greedy after scoring and deduplication. For this take-home, readability mattered more than an opaque optimizer; the trace records rejected candidates and budget tradeoffs so a reviewer can inspect failures.

Deduplication uses topic/title Jaccard overlap on selected candidates. It is cheap, explainable, and good enough for a small candidate pool; at scale I would move this to embeddings plus a stricter content-overlap judge.

Prompting/fine-tuning: this version avoids a required LLM dependency so the core can run anywhere. The natural next step is to use Claude for candidate assessment and final reason writing, with the deterministic scorer as a guardrail and fallback.

Evaluation combines programmatic checks with manual self-review. The automated metrics catch budget, constraints, coverage, ordering, redundancy, and reason-grounding regressions; the manual pass catches usefulness issues that string metrics miss.

## Test Set

- `weekend_react_dev`: project-based React/Vite/habit-tracker reference persona.
- `beginner_sql_two_hours`: complete beginner who needs fundamentals first.
- `expert_cuda_kernel_optimization`: expert narrowing with intro-content avoidance.
- `tight_budget_git`: 60-minute practical Git/rebase curriculum.
- `conflicting_short_accessibility`: ambitious React accessibility goal with max 15-minute videos.
- `docker_data_pipeline`: hands-on Docker for data pipelines.
- `designer_figma_automation`: designer-to-plugin-automation career-pivot context.

## Evaluation

See [evaluation/EVALUATION.md](evaluation/EVALUATION.md). Fixture-mode headline results across seven scenarios:

- Budget adherence: 7/7
- Constraint violations: 0
- Mean unknown coverage: 1.00
- Duplicate pairs flagged in selected curricula: 0
- Mean latency: about 0.01 seconds per scenario in fixture mode

## API Keys and Quotas

No key is needed for fixture mode. Live mode uses `YOUTUBE_API_KEY` for `search.list` and `videos.list`. Optional transcript enrichment uses `youtube-transcript-api` if installed; transcript failures lower evidence quality but do not fail the run.

The company provided a Claude API key; store it in `.env` as `ANTHROPIC_API_KEY=...` (never in code). The default Anthropic model is `claude-sonnet-4-6`, overridable via `ANTHROPIC_MODEL`.

## What I Would Do With More Time

1. Transcript-first retrieval: fetch captions before scoring so inclusion reasons can quote stronger evidence.
2. Claude scoring and judge passes: keep deterministic filters, but use an LLM for nuanced personalization and content-grounding evaluation.
3. Cache live discovery and transcript calls: reduce cost, latency, and quota use at evaluation time.
4. Embedding deduplication: replace token overlap with semantic clusters for large candidate pools.
5. Follow-up Q&A: load the output trace and let the agent defend exclusions like "why not video X?"
6. Extra discovery sources: mine Reddit/HN/course lists for community-vetted candidates, then verify against YouTube metadata.
