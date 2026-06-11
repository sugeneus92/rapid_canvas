from __future__ import annotations

from curriculum_builder.models import VideoCandidate
from curriculum_builder.text import important_terms, normalize


def enrich_candidates(candidates: list[VideoCandidate]) -> list[VideoCandidate]:
    for candidate in candidates:
        if candidate.source == "youtube_api" and not candidate.transcript_excerpt:
            candidate.transcript_excerpt = _try_transcript(candidate.video_id)
        if not candidate.topics:
            candidate.topics = important_terms(candidate.evidence_text(), limit=10)
        if not candidate.content_summary:
            candidate.content_summary = candidate.description[:900] or candidate.title
        if candidate.depth == "unknown":
            candidate.depth = _infer_depth(candidate)
    return candidates


def _try_transcript(video_id: str) -> str:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except Exception:
        return ""
    try:
        transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=["en"])
    except Exception:
        return ""
    text = " ".join(row.get("text", "") for row in transcript[:80])
    return " ".join(text.split())[:3000]


def _infer_depth(candidate: VideoCandidate) -> str:
    text = normalize(candidate.evidence_text())
    if any(term in text for term in ["advanced", "optimization", "internals", "production", "architecture"]):
        return "advanced"
    if any(term in text for term in ["beginner", "intro", "basics", "fundamentals", "from scratch"]):
        return "beginner"
    return "intermediate"
