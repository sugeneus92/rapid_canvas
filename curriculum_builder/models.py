from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


class ValidationError(ValueError):
    """Raised when a curriculum request is invalid."""


def _as_str_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(f"user_context.{field_name} must be a list of strings")
    normalized: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise ValidationError(f"user_context.{field_name} must contain only strings")
        cleaned = item.strip()
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key not in seen:
            normalized.append(cleaned)
            seen.add(key)
    return normalized


@dataclass(frozen=True)
class UserContext:
    background: str = ""
    known: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    constraints: str = ""

    @classmethod
    def from_dict(cls, raw: Any) -> "UserContext":
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            raise ValidationError("user_context must be an object")
        return cls(
            background=str(raw.get("background", "")).strip(),
            known=_as_str_list(raw.get("known", []), "known"),
            unknown=_as_str_list(raw.get("unknown", []), "unknown"),
            constraints=str(raw.get("constraints", "")).strip(),
        )


@dataclass(frozen=True)
class CurriculumRequest:
    goal: str
    time_budget_minutes: int
    user_context: UserContext
    persona_id: str | None = None
    notes: str | None = None

    @classmethod
    def from_dict(cls, raw: Any) -> "CurriculumRequest":
        if not isinstance(raw, dict):
            raise ValidationError("request must be a JSON object")
        goal = str(raw.get("goal", "")).strip()
        if not goal:
            raise ValidationError("goal is required and must be non-empty")
        if len(goal) > 500:
            raise ValidationError("goal should be 500 characters or fewer")
        try:
            budget = int(raw.get("time_budget_minutes"))
        except (TypeError, ValueError):
            raise ValidationError("time_budget_minutes must be an integer") from None
        if budget < 30 or budget > 1440:
            raise ValidationError("time_budget_minutes must be between 30 and 1440")

        return cls(
            persona_id=str(raw["persona_id"]).strip() if raw.get("persona_id") else None,
            goal=goal,
            time_budget_minutes=budget,
            user_context=UserContext.from_dict(raw.get("user_context", {})),
            notes=str(raw["notes"]).strip() if raw.get("notes") else None,
        )


@dataclass
class VideoCandidate:
    video_id: str
    title: str
    channel: str
    url: str
    duration_minutes: int
    description: str = ""
    content_summary: str = ""
    transcript_excerpt: str = ""
    topics: list[str] = field(default_factory=list)
    format: str = "unknown"
    depth: str = "unknown"
    prerequisites: list[str] = field(default_factory=list)
    source: str = "fixture"
    query: str | None = None
    view_count: int | None = None

    def evidence_text(self) -> str:
        parts = [
            self.title,
            self.description,
            self.content_summary,
            self.transcript_excerpt,
            " ".join(self.topics),
            self.format,
            self.depth,
        ]
        return " ".join(part for part in parts if part).strip()


@dataclass
class ScoredCandidate:
    candidate: VideoCandidate
    score: float
    phase: str
    confidence: Literal["high", "medium", "low"]
    covers: list[str]
    skips_for_learner: list[str]
    evidence_terms: list[str]
    penalties: list[str] = field(default_factory=list)


@dataclass
class RejectedCandidate:
    title: str
    reason: str


def output_video(rank: int, scored: ScoredCandidate, reason: str) -> dict[str, Any]:
    video = scored.candidate
    return {
        "rank": rank,
        "video_id": video.video_id,
        "title": video.title,
        "channel": video.channel,
        "url": video.url,
        "duration_minutes": video.duration_minutes,
        "confidence": scored.confidence,
        "inclusion_reason": reason,
        "covers": scored.covers,
        "skips_for_learner": scored.skips_for_learner,
    }
