from __future__ import annotations

from typing import Any

from curriculum_builder.models import CurriculumRequest, RejectedCandidate, ScoredCandidate, output_video
from curriculum_builder.text import sentence_fragment


def build_output(
    request: CurriculumRequest,
    selected: list[ScoredCandidate],
    rejected: list[RejectedCandidate],
    search_queries: list[str],
    candidates_considered: int,
    budget_note: str,
    source_mode: str,
) -> dict[str, Any]:
    videos = [
        output_video(rank, item, _inclusion_reason(request, item))
        for rank, item in enumerate(selected, start=1)
    ]
    total = sum(video["duration_minutes"] for video in videos)
    warnings: list[str] = []
    if total > request.time_budget_minutes:
        warnings.append("Total duration exceeds budget; check source duration precision.")
    if len(videos) < 3 and request.time_budget_minutes >= 90:
        warnings.append("Few videos selected; discovery may be thin for this request.")
    if any(item.candidate.source == "fixture" for item in selected):
        warnings.append(
            "Used the bundled fixture catalog because live YouTube discovery was not available or not requested."
        )

    dedup_notes = [
        item.reason
        for item in rejected
        if "deduplication" in item.reason.lower()
    ]
    return {
        "persona_id": request.persona_id,
        "goal": request.goal,
        "time_budget_minutes": request.time_budget_minutes,
        "curriculum": videos,
        "total_duration_minutes": total,
        "reasoning_trace": {
            "source_mode": source_mode,
            "search_queries_used": search_queries,
            "candidates_considered": candidates_considered,
            "candidates_rejected_summary": [
                {"title": item.title, "reason": item.reason} for item in rejected[:10]
            ],
            "deduplication_notes": "; ".join(dedup_notes[:4]) or "No near-duplicate selected videos crossed the overlap threshold.",
            "budget_tradeoffs": budget_note,
        },
        "warnings": warnings,
    }


def to_markdown(output: dict[str, Any]) -> str:
    lines = [
        f"# Curriculum: {output['goal']}",
        "",
        f"Budget: {output['time_budget_minutes']} minutes",
        f"Selected duration: {output['total_duration_minutes']} minutes",
        "",
        "## Videos",
    ]
    for video in output["curriculum"]:
        lines.extend(
            [
                "",
                f"{video['rank']}. [{video['title']}]({video['url']})",
                f"   - Channel: {video['channel']} | Duration: {video['duration_minutes']} min | Confidence: {video['confidence']}",
                f"   - Why: {video['inclusion_reason']}",
            ]
        )
    lines.extend(["", "## Trace", ""])
    trace = output["reasoning_trace"]
    lines.append(f"- Queries: {', '.join(trace['search_queries_used'])}")
    lines.append(f"- Candidates considered: {trace['candidates_considered']}")
    lines.append(f"- Budget: {trace['budget_tradeoffs']}")
    if output.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in output["warnings"])
    return "\n".join(lines) + "\n"


def _inclusion_reason(request: CurriculumRequest, item: ScoredCandidate) -> str:
    candidate = item.candidate
    evidence = sentence_fragment(candidate.content_summary or candidate.description or candidate.transcript_excerpt, item.evidence_terms)
    covers = ", ".join(item.covers[:4]) if item.covers else "the requested gap"
    skip = ""
    if item.skips_for_learner:
        skip = f" It avoids spending the main slot on {', '.join(item.skips_for_learner[:3])}, which the learner already knows."
    constraint = ""
    if request.user_context.constraints:
        if candidate.format == "project":
            constraint = " Its project-based format matches the stated learning preference."
        elif "short" in request.user_context.constraints.casefold() and candidate.duration_minutes <= 20:
            constraint = " Its short runtime fits the stated preference for concise demos."
    grounding = f" Evidence: {evidence}" if evidence else ""
    return (
        f"Placed in the {item.phase} stage because it covers {covers} for this goal within "
        f"{candidate.duration_minutes} minutes.{constraint}{skip}{grounding}"
    )
