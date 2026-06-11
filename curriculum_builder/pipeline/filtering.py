from __future__ import annotations

import re

from curriculum_builder.models import CurriculumRequest, RejectedCandidate, VideoCandidate
from curriculum_builder.text import normalize


def filter_candidates(
    request: CurriculumRequest,
    candidates: list[VideoCandidate],
) -> tuple[list[VideoCandidate], list[RejectedCandidate]]:
    accepted: list[VideoCandidate] = []
    rejected: list[RejectedCandidate] = []
    constraints = normalize(request.user_context.constraints)
    max_video_duration = _constraint_max_video_duration(constraints)
    blocked_patterns = _blocked_patterns(constraints)

    for candidate in candidates:
        evidence = normalize(candidate.evidence_text())
        if candidate.duration_minutes <= 0:
            rejected.append(RejectedCandidate(candidate.title, "Missing or invalid duration metadata"))
            continue
        if candidate.duration_minutes > request.time_budget_minutes:
            rejected.append(RejectedCandidate(candidate.title, "Longer than the full learner time budget"))
            continue
        if max_video_duration and candidate.duration_minutes > max_video_duration:
            rejected.append(
                RejectedCandidate(
                    candidate.title,
                    f"Violates explicit max-video-length constraint ({max_video_duration} minutes)",
                )
            )
            continue
        blocked = next((pattern for pattern in blocked_patterns if pattern in evidence), None)
        if blocked:
            rejected.append(RejectedCandidate(candidate.title, f"Constraint violation: contains '{blocked}'"))
            continue
        if "pure theory" in constraints and candidate.format == "conceptual":
            rejected.append(RejectedCandidate(candidate.title, "Constraint violation: theory-first format"))
            continue
        accepted.append(candidate)
    return accepted, rejected


def _constraint_max_video_duration(constraints: str) -> int | None:
    patterns = [
        r"no video longer than (\d+)",
        r"under (\d+) min",
        r"under (\d+) minutes",
        r"shorter than (\d+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, constraints)
        if match:
            return int(match.group(1))
    return None


def _blocked_patterns(constraints: str) -> list[str]:
    blocked: list[str] = []
    if "100 seconds" in constraints:
        blocked.extend(["100 seconds", "in 100 seconds"])
    if "no 3-hour" in constraints or "no 3 hour" in constraints:
        blocked.extend(["3 hour", "3-hour", "full course"])
    if "avoid crash course" in constraints:
        blocked.append("crash course")
    return blocked
