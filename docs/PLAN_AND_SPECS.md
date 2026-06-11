# Learning Curriculum Builder — Detailed Plan & Specifications

**Assessment:** RapidCanvas AI Engineer Take-Home  
**Deadline:** 3 days  
**Scope:** Plan and specs only (no code)

---

## 1. Executive Summary

Build an AI agent that takes a **learning goal**, **time budget (minutes)**, and **user context** and returns a **tailored YouTube curriculum**: a ranked set of videos that fit the budget, with per-video inclusion reasons grounded in actual content.

**Graded on (in order):**

1. **Evaluation depth** — how you measure quality, results, limitations, human vs. automated disagreement
2. **Output quality** — tailored vs. generic; reasons tied to content, not metadata alone
3. **Code** — readable, sensibly structured, not over-engineered
4. **Design decisions** — explainable tradeoffs

**Deliverables:** Public GitHub repo with agent, `/test_set/` (≥5 scenarios), evaluation report, README. Tag final commit `v1-submission`.

---

## 2. Problem Definition

### 2.1 Core Challenge

Curate **specific videos** for **a specific learner** with **a specific goal** and **a fixed time budget**, using signals scattered across YouTube (metadata, transcripts, comments, community picks).

### 2.2 What "Good" Looks Like (Reference: `weekend_react_dev`)

| Dimension | Expectation |
|-----------|-------------|
| **Inputs** | Goal: build a small React habit tracker with local storage; budget: 360 min; Python backend engineer; knows JS/HTTP/REST/Git/npm; unknown React/JSX/Vite/hooks/patterns; prefers project-based, no theory-only or "in 100 seconds" intros |
| **Output size** | ~4–6 videos, ~5 hours total (within budget) |
| **Content fit** | Starts with React/Vite setup; includes a project-build tutorial aligned with habit-tracker goal; skips JS intros and shallow intros |
| **Reasoning** | Per-video reason from actual content; legible agent reasoning: what was considered/dropped, confidence, why similar videos weren't both included |

---

## 3. Functional Specifications

### 3.1 Input Schema (Canonical)

Each run accepts one **curriculum request**:

```json
{
  "persona_id": "string (optional, for test tracking)",
  "goal": "string — concrete learning outcome",
  "time_budget_minutes": "integer — total watch time cap",
  "user_context": {
    "background": "string — role/experience",
    "known": ["string — skills/topics already mastered"],
    "unknown": ["string — gaps to fill"],
    "constraints": "string — format/style/preferences"
  }
}
```

**Validation rules:**

- `goal` non-empty, ≤500 chars recommended
- `time_budget_minutes` ∈ [30, 1440] (or document your bounds)
- `known` / `unknown` arrays may be empty but should not duplicate entries
- Fail fast with clear errors on invalid JSON or missing required fields

### 3.2 Output Schema (Recommended)

Structured JSON + optional human-readable summary (Markdown):

```json
{
  "persona_id": "weekend_react_dev",
  "goal": "...",
  "time_budget_minutes": 360,
  "curriculum": [
    {
      "rank": 1,
      "video_id": "YouTube video ID",
      "title": "string",
      "channel": "string",
      "url": "https://youtube.com/watch?v=...",
      "duration_minutes": 45,
      "confidence": "high | medium | low",
      "inclusion_reason": "Why this video fits THIS learner and goal (content-grounded)",
      "covers": ["React hooks", "Vite setup"],
      "skips_for_learner": ["JS basics — already known"]
    }
  ],
  "total_duration_minutes": 340,
  "reasoning_trace": {
    "search_queries_used": ["..."],
    "candidates_considered": 25,
    "candidates_rejected_summary": [
      {"title": "...", "reason": "Surface intro; constraint violation"}
    ],
    "deduplication_notes": "Why Video A chosen over similar Video B",
    "budget_tradeoffs": "Dropped X to stay under budget"
  },
  "warnings": ["optional — e.g. thin coverage for topic Y"]
}
```

**Functional requirements:**

| ID | Requirement |
|----|-------------|
| FR-1 | Agent runs end-to-end with **one command** after env setup |
| FR-2 | Output video count typically **4–8** (scale with budget; document rule) |
| FR-3 | **Sum of durations ≤ time_budget_minutes** (±5% tolerance if metadata imprecise — document) |
| FR-4 | Each video has **inclusion_reason** referencing content (transcript/summary), not only title/tags |
| FR-5 | **Respect constraints** (e.g. no "in 100 seconds", no pure theory if user forbids) |
| FR-6 | **Skip known topics**; prioritize unknown/gap topics |
| FR-7 | **Order matters** — foundational → applied → project-aligned |
| FR-8 | Emit **reasoning_trace** for evaluation and debugging |

### 3.3 Non-Functional Requirements

| ID | Requirement |
|----|-------------|
| NFR-1 | Runnable locally; secrets via env vars (never commit API keys) |
| NFR-2 | Single-command run, e.g. `make run`, `python -m agent`, or `uv run curriculum` |
| NFR-3 | Reasonable latency (<5–10 min per curriculum on test set — document actual) |
| NFR-4 | Log enough for evaluation replay (queries, candidate counts, model calls) |
| NFR-5 | API usage within provided cap; cache where sensible |

---

## 4. Technical Architecture

### 4.1 Recommended High-Level Pipeline

```
Input (goal, budget, context)
    → Query planning (LLM: decompose goal + gaps into search queries)
    → Discovery (YouTube search / Data API)
    → Candidate enrichment (metadata + transcript/description snippets)
    → Filtering (hard rules: duration, constraints, known-topic skip)
    → Scoring & ranking (LLM: fit to persona, goal, pedagogical order)
    → Deduplication (similar content → keep best)
    → Budget packing (select subset ≤ budget, ordered path)
    → Reason generation (per-video + trace)
    → Output JSON + optional Markdown
```

Keep it **modular but flat** — avoid heavy agent frameworks unless they clearly help.

### 4.2 Component Specs

#### A. Query Planner

- **Input:** goal, known, unknown, constraints
- **Output:** 3–8 search queries (specific enough for YouTube)
- **Logic:** Map `unknown` to queries; add "project tutorial" queries when goal is project-based

#### B. Discovery Layer

- **Primary:** YouTube Data API v3 (`search.list`, `videos.list` for duration/snippet)
- **Fallback:** If API quota tight, document hybrid (API + limited scraping — respect ToS)
- **Output:** 20–50 raw candidates per run (configurable)

#### C. Enrichment Layer

- Per candidate: title, description, duration, channel, view count, tags (optional)
- **Transcript:** `youtube-transcript-api` or similar where available
- **Content summary:** LLM summarizes transcript/description into: topics covered, format (lecture vs project), depth, prerequisites

#### D. Filter Layer (Deterministic + LLM)

- **Hard filters:** duration bounds, constraint keywords ("100 seconds", "crash course" if excluded), language
- **Soft filters:** LLM scores relevance 0–1 to goal and unknown list; penalize overlap with `known`

#### E. Ranker & Curriculum Builder

- Score: relevance × pedagogical fit × constraint match × quality proxies (optional: recency, channel reputation — document if used)
- **Ordering:** prerequisites before advanced; setup before project build
- **Knapsack:** greedy or LLM-assisted selection to fit budget

#### F. Deduplication

- Cluster by topic overlap (embedding or LLM comparison)
- Keep highest-scoring per cluster; record why others dropped in `reasoning_trace`

#### G. Reason Writer

- Final LLM pass: per-video `inclusion_reason` citing specific segments/topics from enrichment
- Must not hallucinate — tie reasons to transcript/summary evidence

### 4.3 Suggested Repo Structure

```
/
├── README.md
├── pyproject.toml or requirements.txt
├── .env.example
├── Makefile or scripts/run.sh
├── src/
│   ├── main.py              # CLI entry
│   ├── models.py            # Input/output Pydantic models
│   ├── pipeline/
│   │   ├── query_planner.py
│   │   ├── discovery.py
│   │   ├── enrichment.py
│   │   ├── filter.py
│   │   ├── ranker.py
│   │   └── reasoner.py
│   └── llm/                 # Claude client, prompts
├── prompts/
│   ├── query_plan.txt
│   ├── score_video.txt
│   └── write_reasons.txt
├── test_set/
│   ├── weekend_react_dev.json    # provided persona
│   ├── scenario_02_*.json
│   └── ...
├── evaluation/
│   ├── EVALUATION.md        # methodology + results + limitations
│   ├── rubric.yaml
│   ├── run_eval.py          # batch runner
│   └── results/             # outputs per scenario
└── outputs/                 # gitignored sample runs
```

### 4.4 Technology Choices (Recommended)

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Language | Python 3.11+ | Fast iteration, rich YouTube/LLM libs |
| LLM | Claude (provided key) | Assignment default |
| Validation | Pydantic | Clear I/O contracts |
| YouTube | Data API v3 + transcript lib | Reliable metadata + content |
| CLI | `typer` or `argparse` | Simple single-command UX |
| Config | `.env` + optional YAML | No secrets in repo |

**Avoid:** LangGraph/CrewAI unless you can justify simplicity vs. value.

### 4.5 External Dependencies & Setup

- `ANTHROPIC_API_KEY` (from email — store in `.env`, rotate if exposed)
- `YOUTUBE_API_KEY` (your own Google Cloud key — document free-tier quota)
- Document: quota limits, expected cost per curriculum (~N LLM calls × tokens)

---

## 5. Prompt & Agent Design Specs

### 5.1 Prompt Inventory

| Prompt | Purpose | Key Instructions |
|--------|---------|------------------|
| Query plan | Generate searches | Honor unknown/constraints; project vs theory |
| Video assess | Score one candidate | Score gaps filled, constraint violations, depth |
| Compare pair | Dedup | Same topic coverage? Which is better for THIS user? |
| Curriculum assemble | Select + order | Budget, learning path, no redundancy |
| Reason write | Final copy | Cite transcript evidence; no generic praise |

### 5.2 Context Packaging for LLM

Per candidate, send a **compact card** (~500–1500 tokens):

- Title, channel, duration, first 500 chars description
- Transcript excerpt or LLM summary (topics, format, prerequisites)
- User: known/unknown/constraints/goal snippet

Batch scoring where possible to reduce calls.

### 5.3 Failure Modes & Handling

| Failure | Behavior |
|---------|----------|
| No transcript | Use description + title; lower confidence; note in output |
| Too few candidates | Broaden queries once; warn in output |
| Budget too tight | Return best partial curriculum + warning |
| API rate limit | Retry with backoff; cache responses |
| LLM invalid JSON | Retry with repair prompt; max 2 retries |

---

## 6. Test Set Specification (`/test_set/`)

Minimum **5 scenarios** you author, plus include **`weekend_react_dev`** from the assignment.

### 6.1 Coverage Matrix (Design 5+ to Hit These)

| # | Scenario Theme | What It Exercises |
|---|----------------|-------------------|
| 1 | `weekend_react_dev` (given) | Project goal, skip known JS, constraint on format |
| 2 | **Complete beginner** | e.g. "Learn SQL from zero in 2 hours" — no known skills, needs fundamentals first |
| 3 | **Expert narrowing** | e.g. Senior ML engineer learning "CUDA kernel optimization" — skip intro ML, need advanced only |
| 4 | **Tight budget** | e.g. 45 minutes — forces aggressive filtering and tradeoffs |
| 5 | **Conflicting constraints** | e.g. "No video longer than 15 min" + ambitious goal — tests budget/packing |
| 6 | **Non-English or niche** | e.g. "Docker for data pipelines" with preference for hands-on labs |
| 7 (optional) | **Career pivot** | Different background than goal domain (e.g. designer → Figma automation) |

Each file: same input schema as §3.1; add optional `notes` field (for your eval, not consumed by agent).

### 6.2 Example Additional Persona (Spec Only)

**`tight_budget_git.json`**

- Goal: "Fix messy Git history and understand rebase vs merge for team workflows"
- Budget: 60 minutes
- Known: basic commit/push
- Unknown: rebase, interactive rebase, merge conflicts
- Constraints: "Prefer short practical demos; no 3-hour full courses"

Expected behavior: 3–5 short videos, ordered basics → rebase → conflict resolution; reasoning mentions length constraint explicitly.

---

## 7. Evaluation Framework (Most Important Deliverable)

Produce `evaluation/EVALUATION.md` (and supporting scripts/artifacts) covering all assignment bullets.

### 7.1 Evaluation Philosophy

Combine **automated metrics** (scalable, reproducible) with **human rubric scoring** (gold standard for tailoring). Report where they disagree.

### 7.2 Metric Taxonomy

#### A. Automated / Programmatic Metrics

| Metric | Definition | How to Measure |
|--------|------------|----------------|
| **Budget adherence** | Σ duration ≤ budget | Parse API duration |
| **Constraint violation rate** | Videos matching blocked patterns | Regex + LLM judge on title/description |
| **Known-topic leakage** | Videos primarily teaching `known` items | LLM classifier on summary vs known list |
| **Unknown coverage** | % of `unknown` topics addressed by ≥1 video | Topic extraction + set overlap |
| **Duplicate redundancy** | Pairs with >X% topic overlap | Embeddings or LLM pairwise |
| **Ordering coherence** | Prerequisite before advanced | LLM judge or heuristic tags |
| **Reason grounding** | Reason cites topics present in transcript/summary | NLI-style or keyword overlap + LLM judge |
| **Hallucination rate** | Reasons claim content not in transcript | LLM judge with evidence |
| **Latency** | Wall clock per curriculum | Logs |
| **Cost** | $ per curriculum | Token × price |

#### B. LLM-as-Judge (Structured Rubric)

Use a **separate** model call (or same model, different prompt) with blinded candidate output.

Rubric dimensions (1–5 each):

1. **Goal alignment** — Does path achieve stated goal?
2. **Personalization** — Uses background, known, unknown, constraints?
3. **Pedagogical ordering** — Sensible learning sequence?
4. **Efficiency** — Good use of time budget?
5. **Reason quality** — Specific, content-grounded, honest about tradeoffs?
6. **Reasoning trace quality** — Explains drops, confidence, dedup?

Output: scores + short justification per dimension.

#### C. Human Evaluation (Minimum Viable)

For each test scenario, you (or a peer) manually score the same rubric on 1–5 scale. **5–10 minutes per scenario** is enough if structured.

### 7.3 Evaluation Procedure (Step-by-Step)

1. **Freeze** prompts/model version (`claude-sonnet-4-...` — document exact model).
2. **Run batch:** `run_eval.py` → all `/test_set/*.json` → save outputs to `evaluation/results/`.
3. **Compute automated metrics** → table in EVALUATION.md.
4. **Run LLM judge** on each output → aggregate mean/std per dimension.
5. **Human score** same outputs → compare to LLM judge (correlation, disagreement cases).
6. **Deep dive** on `weekend_react_dev`: expected vs actual checklist from assignment.
7. **Failure analysis:** 2–3 worst metrics scenarios; root cause (discovery? prompt? no transcript?).
8. **Limitations section:** what eval cannot capture (entertainment quality, outdated content, instructor skill).
9. **Discarded signals:** e.g. view count, likes — why not used (popularity ≠ fit).

### 7.4 Results Presentation (Required Tables)

**Table 1 — Scenario Summary**

| Persona | Budget | Videos | Duration | Budget OK | Unknown Coverage | Constraint Violations |
|---------|--------|--------|----------|-----------|------------------|----------------------|

**Table 2 — Rubric Scores (Human vs LLM Judge)**

| Persona | Goal Align (H/L) | Personalization (H/L) | Ordering (H/L) | … |
|---------|------------------|----------------------|----------------|-----|

**Table 3 — Disagreement Cases**

| Persona | Dimension | Human | LLM | Likely Cause |

**Table 4 — Cost/Latency (Optional Bonus)**

| Persona | LLM Calls | Tokens | Est. $ | Latency (s) |

### 7.5 Known Limitations to Document Honestly

- Transcript availability bias (English, auto-captions)
- LLM judge bias toward fluent prose over true pedagogical quality
- YouTube search ranking may miss best niche videos
- Duration metadata can be wrong (ads, chapters)
- No verification that videos are still available or up-to-date
- Single-run variance — note if you rerun with different results

### 7.6 Success Criteria (Self-Imposed Targets)

| Metric | Target |
|--------|--------|
| Budget adherence | 100% of test scenarios |
| Constraint violations | 0 on scenarios with explicit constraints |
| Unknown coverage | ≥80% of listed unknowns covered |
| `weekend_react_dev` human rubric | ≥4/5 avg on personalization + goal alignment |
| Reason grounding (LLM judge) | ≥4/5 avg |

Adjust after first dry run; document targets in EVALUATION.md.

---

## 8. README Specification

Required sections:

1. **Overview** — One paragraph problem + approach
2. **Quick start** — Clone, env vars, one command run
3. **Example** — Sample input JSON + truncated output
4. **Architecture** — Pipeline diagram (ASCII or mermaid) + module map
5. **Design decisions** (each 2–4 sentences):
   - Why this discovery/enrichment approach
   - How you handle budget packing
   - Dedup strategy
   - Prompt vs fine-tuning (if applicable)
   - Evaluation strategy choice
6. **Test set** — List scenarios and intent
7. **Evaluation** — Link to EVALUATION.md; headline results
8. **What I'd do with more time** — Prioritized list (see §9)
9. **API keys & quotas** — What keys needed, rough usage

---

## 9. "What I'd Do With More Time" (Pre-Draft for README)

Prioritized extensions:

| Priority | Extension | Why |
|----------|-----------|-----|
| P0 | **Transcript-first retrieval** | Better content grounding than titles |
| P1 | **Follow-up Q&A agent** | Defend/explain choices (bonus) |
| P1 | **Caching + incremental eval** | Cost control at 10k users/day |
| P2 | **Model/prompt A/B** | Quantify prompt changes (bonus) |
| P2 | **Reddit/HN discovery** | Surface community-validated picks (bonus) |
| P3 | **Embedding dedup at scale** | Cheaper than pairwise LLM |
| P3 | **User feedback loop** | Thumbs down → regenerate |

---

## 10. Optional Bonus Features (If Time Permits)

Only after core + evaluation are solid:

1. **Follow-up Q&A** — CLI chat with curriculum context in system prompt
2. **Model/prompt comparison** — Same test set, two configs, table in EVALUATION.md
3. **Extra discovery** — Reddit search → YouTube URL extraction
4. **Content dedup** — Embedding cluster + representative pick
5. **Cost/latency** — Instrument every LLM call; extrapolate 10k/day

---

## 11. Three-Day Implementation Schedule

### Day 1 — Core Path + Reference Persona

- [ ] Repo scaffold, models, CLI, env setup
- [ ] YouTube discovery + duration metadata
- [ ] Minimal LLM pipeline: query → search → pick top N → basic reasons
- [ ] Run **`weekend_react_dev`** manually; inspect quality
- [ ] Draft prompts v1

### Day 2 — Quality + Test Set

- [ ] Transcript enrichment + constraint filtering
- [ ] Ranking, ordering, budget packing
- [ ] Dedup (even simple LLM pairwise on top candidates)
- [ ] `reasoning_trace` in output
- [ ] Author **5+ test scenarios** in `/test_set/`
- [ ] Batch runner for all scenarios

### Day 3 — Evaluation + Polish + Submit

- [ ] Implement automated metrics + LLM judge
- [ ] Human scoring pass on all scenarios
- [ ] Write **EVALUATION.md** (results, limitations, disagreements, discarded signals)
- [ ] README (design decisions, quick start verified on clean machine)
- [ ] End-to-end single-command test
- [ ] Tag `v1-submission`; push public repo; send link

**Time buffer:** Reserve ~4 hours on Day 3 for evaluation writing — it carries the most weight.

---

## 12. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| YouTube API quota | Empty discovery | Cache searches; reduce candidates; document quota |
| Anthropic API cap | Incomplete runs | Batch smarter; smaller prompts; email for extension |
| Generic outputs | Low score | Strong personalization in prompts; penalize known topics |
| Hallucinated reasons | Fails grounding metric | Require evidence quotes from summary/transcript |
| Over-engineering | Review penalty | Max ~8–12 source files in pipeline; no microservices |
| Eval too shallow | Primary failure mode | Spend Day 3 on EVALUATION.md, not new features |

---

## 13. Submission Checklist

- [ ] Public GitHub repository
- [ ] Agent runs with **one command** after documented setup
- [ ] `/test_set/` with ≥5 custom scenarios + `weekend_react_dev`
- [ ] `evaluation/EVALUATION.md` with methodology, metrics, results, limitations, human vs auto disagreement, discarded signals
- [ ] README with setup, design decisions, "more time"
- [ ] No secrets in repo (use `.env.example`)
- [ ] Final commit tagged **`v1-submission`**
- [ ] Email repo link to RapidCanvas

---

## 14. Open Decisions (Resolve Before Coding)

1. **YouTube API key** — You will need your own Google Cloud key; confirm quota plan.
2. **Output format** — JSON-only vs JSON + Markdown report (recommend both).
3. **Video count rule** — Fixed 4–6 vs dynamic by budget (recommend dynamic with soft bounds).
4. **LLM model tier** — Balance cost vs quality (Sonnet for scoring, Haiku for bulk filtering?).
5. **Human eval** — Solo self-review is acceptable if labeled as such; peer review is stronger.

---

## 15. Definition of Done

The assessment is complete when:

1. A stranger can clone the repo, set env vars, run one command, and get curriculum JSON for any `/test_set/` input.
2. `weekend_react_dev` output matches the assignment sketch (React/Vite setup, project tutorial, no JS intros, content-grounded reasons, visible tradeoffs).
3. Evaluation report demonstrates **how** quality is measured, shows **numbers** on all test scenarios, and critically analyzes **what the evaluation misses**.
4. Code is readable enough to review in a 30-minute screen share.

---

## Security Note

The API key in `requiements.txt` should go in `.env` only and must not be committed. If it was shared in email/chat, treat it as sensitive.
