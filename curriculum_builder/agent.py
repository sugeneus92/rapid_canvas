from __future__ import annotations

from curriculum_builder.models import CurriculumRequest
from curriculum_builder.pipeline.discovery import discover_candidates
from curriculum_builder.pipeline.enrichment import enrich_candidates
from curriculum_builder.pipeline.filtering import filter_candidates
from curriculum_builder.pipeline.ranker import score_candidates, select_curriculum
from curriculum_builder.pipeline.reasoner import build_output


def build_curriculum(request: CurriculumRequest, mode: str = "auto", max_candidates: int = 48) -> dict:
    discovered, queries = discover_candidates(request, mode=mode, max_candidates=max_candidates)
    enriched = enrich_candidates(discovered)
    filtered, hard_rejections = filter_candidates(request, enriched)
    scored = score_candidates(request, filtered)
    selected, soft_rejections, budget_note = select_curriculum(request, scored)
    return build_output(
        request=request,
        selected=selected,
        rejected=hard_rejections + soft_rejections,
        search_queries=queries,
        candidates_considered=len(discovered),
        budget_note=budget_note,
        source_mode=mode,
    )
