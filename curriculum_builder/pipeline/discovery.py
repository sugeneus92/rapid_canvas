from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from curriculum_builder.models import CurriculumRequest, VideoCandidate
from curriculum_builder.pipeline.query_planner import plan_queries
from curriculum_builder.text import normalize, tokens

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "catalog.json"


def discover_candidates(
    request: CurriculumRequest,
    mode: str = "auto",
    max_candidates: int = 48,
) -> tuple[list[VideoCandidate], list[str]]:
    queries = plan_queries(request)
    use_live = mode == "live" or (mode == "auto" and os.getenv("YOUTUBE_API_KEY"))
    if use_live:
        live = _youtube_api_search(queries, max_candidates=max_candidates)
        if live:
            return live, queries
    return _fixture_search(request, queries, max_candidates=max_candidates), queries


def _fixture_search(
    request: CurriculumRequest,
    queries: list[str],
    max_candidates: int,
) -> list[VideoCandidate]:
    raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    query_text = " ".join(queries + [request.goal] + request.user_context.unknown)
    wanted = set(tokens(query_text))
    scored: list[tuple[float, VideoCandidate]] = []

    for item in raw:
        candidate = VideoCandidate(**item)
        haystack = candidate.evidence_text()
        hay_tokens = set(tokens(haystack))
        overlap = len(wanted & hay_tokens)
        topic_bonus = sum(1 for topic in candidate.topics if normalize(topic) in normalize(query_text))
        score = overlap + (topic_bonus * 2)
        if score > 0:
            scored.append((score, candidate))

    if not scored:
        for item in raw:
            scored.append((0.0, VideoCandidate(**item)))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [candidate for _, candidate in scored[:max_candidates]]


def _youtube_api_search(queries: list[str], max_candidates: int) -> list[VideoCandidate]:
    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        return []
    seen: set[str] = set()
    ids: list[tuple[str, str]] = []
    per_query = max(3, min(10, max_candidates // max(len(queries), 1)))

    for query in queries:
        params = {
            "part": "snippet",
            "type": "video",
            "maxResults": str(per_query),
            "q": query,
            "key": api_key,
            "safeSearch": "moderate",
            "videoEmbeddable": "true",
            "relevanceLanguage": "en",
        }
        url = "https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(params)
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            continue
        for item in payload.get("items", []):
            video_id = item.get("id", {}).get("videoId")
            if video_id and video_id not in seen:
                seen.add(video_id)
                ids.append((video_id, query))
    if not ids:
        return []

    candidates: list[VideoCandidate] = []
    for start in range(0, len(ids), 50):
        batch = ids[start : start + 50]
        params = {
            "part": "snippet,contentDetails,statistics",
            "id": ",".join(video_id for video_id, _ in batch),
            "key": api_key,
        }
        url = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(params)
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            continue
        query_by_id = dict(batch)
        for item in payload.get("items", []):
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            video_id = item["id"]
            candidates.append(
                VideoCandidate(
                    video_id=video_id,
                    title=snippet.get("title", ""),
                    channel=snippet.get("channelTitle", ""),
                    url=f"https://www.youtube.com/watch?v={video_id}",
                    duration_minutes=_parse_iso8601_duration(
                        item.get("contentDetails", {}).get("duration", "PT0M")
                    ),
                    description=snippet.get("description", ""),
                    content_summary=snippet.get("description", "")[:900],
                    topics=snippet.get("tags", [])[:12],
                    format=_infer_format(snippet.get("title", ""), snippet.get("description", "")),
                    depth="unknown",
                    source="youtube_api",
                    query=query_by_id.get(video_id),
                    view_count=int(stats["viewCount"]) if stats.get("viewCount", "").isdigit() else None,
                )
            )
    return candidates[:max_candidates]


def _parse_iso8601_duration(value: str) -> int:
    match = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match:
        return 0
    days, hours, minutes, seconds = [int(part or 0) for part in match.groups()]
    total = days * 1440 + hours * 60 + minutes + (1 if seconds >= 30 else 0)
    return max(total, 1)


def _infer_format(title: str, description: str) -> str:
    text = normalize(f"{title} {description}")
    if any(term in text for term in ["project", "build", "clone", "app", "hands-on"]):
        return "project"
    if any(term in text for term in ["crash course", "full course"]):
        return "course"
    if any(term in text for term in ["explained", "concept", "deep dive"]):
        return "conceptual"
    return "tutorial"
