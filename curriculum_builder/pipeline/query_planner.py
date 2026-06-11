from __future__ import annotations

from curriculum_builder.models import CurriculumRequest
from curriculum_builder.text import important_terms, normalize


def plan_queries(request: CurriculumRequest, max_queries: int = 8) -> list[str]:
    goal = request.goal
    context = request.user_context
    goal_terms = important_terms(goal, limit=6)
    queries: list[str] = []

    def add(query: str) -> None:
        query = " ".join(query.split())
        if query and query.casefold() not in {item.casefold() for item in queries}:
            queries.append(query)

    unknowns = context.unknown or goal_terms[:4]
    for gap in unknowns[:5]:
        add(f"{gap} {goal_terms[0] if goal_terms else ''} tutorial")

    goal_norm = normalize(goal)
    constraints_norm = normalize(context.constraints)
    projectish = any(term in goal_norm for term in ["build", "app", "project", "dashboard", "pipeline", "tracker"])
    if projectish or "project" in constraints_norm or "hands-on" in constraints_norm:
        add(f"{goal} project tutorial")
        add(f"{' '.join(goal_terms[:4])} hands on project")

    if "beginner" not in constraints_norm and context.known:
        add(f"{goal} for experienced developers")
    else:
        add(f"{goal} beginner tutorial")

    add(goal)
    return queries[:max_queries]
