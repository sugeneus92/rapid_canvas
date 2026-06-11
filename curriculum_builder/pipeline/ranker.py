from __future__ import annotations

from curriculum_builder.models import CurriculumRequest, RejectedCandidate, ScoredCandidate, VideoCandidate
from curriculum_builder.text import jaccard, normalize, overlap_score, tokens


PHASE_ORDER = {
    "setup": 0,
    "fundamentals": 1,
    "applied": 2,
    "project": 3,
    "debugging": 4,
    "production": 5,
    "advanced": 6,
}


def score_candidates(request: CurriculumRequest, candidates: list[VideoCandidate]) -> list[ScoredCandidate]:
    scored: list[ScoredCandidate] = []
    goal_terms = tokens(request.goal)
    constraints = normalize(request.user_context.constraints)
    project_preferred = any(term in normalize(request.goal + " " + request.user_context.constraints) for term in ["build", "project", "hands-on", "app"])

    for candidate in candidates:
        evidence = candidate.evidence_text()
        goal_score, goal_matches = overlap_score(goal_terms, evidence)
        unknown_score, unknown_matches = overlap_score(request.user_context.unknown, evidence)
        known_score, known_matches = overlap_score(request.user_context.known, evidence)
        topic_matches = sorted(set(goal_matches + unknown_matches), key=str.casefold)

        format_bonus = 0.0
        if project_preferred and candidate.format == "project":
            format_bonus += 0.18
        if "beginner" in normalize(candidate.depth) and request.user_context.known:
            format_bonus -= 0.08
        if "advanced" in normalize(candidate.depth) and not request.user_context.known:
            format_bonus -= 0.10
        if "prefer short" in constraints and candidate.duration_minutes <= 20:
            format_bonus += 0.08

        duration_fit = min(candidate.duration_minutes / max(request.time_budget_minutes, 1), 1.0)
        duration_penalty = 0.10 * duration_fit
        known_penalty = 0.18 * known_score if known_matches and not unknown_matches else 0.05 * known_score
        source_bonus = 0.05 if candidate.source == "youtube_api" else 0.0
        score = (0.35 * goal_score) + (0.45 * unknown_score) + format_bonus + source_bonus - duration_penalty - known_penalty

        if candidate.content_summary or candidate.transcript_excerpt:
            score += 0.08
        if candidate.view_count and candidate.view_count > 100_000:
            score += 0.03

        confidence = "high" if score >= 0.52 else "medium" if score >= 0.30 else "low"
        scored.append(
            ScoredCandidate(
                candidate=candidate,
                score=round(score, 4),
                phase=_phase(candidate),
                confidence=confidence,
                covers=topic_matches[:6] or candidate.topics[:5],
                skips_for_learner=known_matches[:4],
                evidence_terms=topic_matches[:8],
                penalties=[],
            )
        )
    scored.sort(key=lambda item: item.score, reverse=True)
    return scored


def select_curriculum(
    request: CurriculumRequest,
    scored: list[ScoredCandidate],
) -> tuple[list[ScoredCandidate], list[RejectedCandidate], str]:
    target_min, target_max = _video_count_bounds(request.time_budget_minutes)
    selected: list[ScoredCandidate] = []
    rejected: list[RejectedCandidate] = []
    used_minutes = 0
    eligible = [item for item in scored if _is_substantive_match(request, item)]
    for item in scored:
        if item not in eligible:
            rejected.append(
                RejectedCandidate(
                    item.candidate.title,
                    "Low relevance: matched only generic goal wording, not the learner's gaps",
                )
            )

    for item in eligible:
        if len(selected) >= target_max:
            rejected.append(RejectedCandidate(item.candidate.title, "Not selected: target video count already reached"))
            continue
        if len(selected) >= target_min and item.confidence == "low":
            rejected.append(
                RejectedCandidate(
                    item.candidate.title,
                    "Not selected: enough stronger candidates were already selected",
                )
            )
            continue
        if used_minutes + item.candidate.duration_minutes > request.time_budget_minutes:
            rejected.append(RejectedCandidate(item.candidate.title, "Budget tradeoff: would exceed time budget"))
            continue
        duplicate_of = _duplicate_of(item, selected)
        if duplicate_of:
            rejected.append(
                RejectedCandidate(
                    item.candidate.title,
                    f"Content-level deduplication: overlaps heavily with '{duplicate_of.candidate.title}'",
                )
            )
            continue
        selected.append(item)
        used_minutes += item.candidate.duration_minutes

    if len(selected) < target_min:
        for item in eligible:
            if item in selected:
                continue
            if used_minutes + item.candidate.duration_minutes <= request.time_budget_minutes and not _duplicate_of(item, selected, threshold=0.72):
                selected.append(item)
                used_minutes += item.candidate.duration_minutes
            if len(selected) >= target_min:
                break

    selected.sort(key=lambda item: (PHASE_ORDER.get(item.phase, 9), -item.score))
    note = (
        f"Greedy budget packing chose {len(selected)} videos totaling {used_minutes} minutes "
        f"from {len(eligible)} eligible candidates ({len(scored)} scored), targeting "
        f"{target_min}-{target_max} videos for this budget."
    )
    return selected, rejected[:12], note


def _video_count_bounds(budget: int) -> tuple[int, int]:
    if budget <= 60:
        return 2, 4
    if budget <= 150:
        return 3, 5
    if budget <= 420:
        return 4, 6
    return 5, 8


def _phase(candidate: VideoCandidate) -> str:
    text = normalize(candidate.evidence_text())
    if any(term in text for term in ["deploy", "production", "security", "testing", "polish"]):
        return "production"
    if any(term in text for term in ["install", "setup", "vite", "environment", "getting started"]):
        return "setup"
    if any(term in text for term in ["fundamental", "basics", "syntax", "first steps", "beginner"]):
        return "fundamentals"
    if any(term in text for term in ["project", "build", "clone", "app", "hands-on"]):
        return "project"
    if any(term in text for term in ["debug", "error", "conflict", "troubleshoot"]):
        return "debugging"
    if any(term in text for term in ["advanced", "optimize", "optimization", "internals"]):
        return "advanced"
    return "applied"


def _duplicate_of(
    item: ScoredCandidate,
    selected: list[ScoredCandidate],
    threshold: float = 0.58,
) -> ScoredCandidate | None:
    current_terms = item.candidate.topics + item.covers + [item.candidate.title]
    for existing in selected:
        other_terms = existing.candidate.topics + existing.covers + [existing.candidate.title]
        if jaccard(current_terms, other_terms) >= threshold:
            return existing
    return None


def _is_substantive_match(request: CurriculumRequest, item: ScoredCandidate) -> bool:
    candidate_text = normalize(item.candidate.evidence_text())
    if any(normalize(gap) in candidate_text for gap in request.user_context.unknown):
        return item.score >= 0.12

    generic_goal_terms = {
        "app",
        "build",
        "custom",
        "learn",
        "small",
        "something",
        "weekend",
        "well",
        "with",
    }
    domain_terms = [
        term
        for term in tokens(request.goal)
        if len(term) >= 4 and term not in generic_goal_terms
    ]
    domain_hits = sum(1 for term in domain_terms if term in candidate_text)
    return domain_hits >= 2 and item.score >= 0.22
