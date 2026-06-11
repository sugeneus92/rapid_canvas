from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from curriculum_builder.agent import build_curriculum
from curriculum_builder.io import read_json, write_json
from curriculum_builder.models import CurriculumRequest
from curriculum_builder.text import jaccard, normalize, overlap_score


def main() -> int:
    parser = argparse.ArgumentParser(description="Run curriculum builder evaluation over test_set/*.json.")
    parser.add_argument("--test-dir", default=str(ROOT / "test_set"))
    parser.add_argument("--results-dir", default=str(ROOT / "evaluation" / "results"))
    parser.add_argument("--mode", choices=["auto", "live", "fixture"], default="fixture")
    args = parser.parse_args()

    test_dir = Path(args.test_dir)
    results_dir = Path(args.results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    for input_path in sorted(test_dir.glob("*.json")):
        request = CurriculumRequest.from_dict(read_json(input_path))
        started = time.perf_counter()
        output = build_curriculum(request, mode=args.mode)
        latency = time.perf_counter() - started
        write_json(results_dir / f"{request.persona_id or input_path.stem}.output.json", output)
        row = evaluate_output(request, output, latency)
        rows.append(row)

    summary = {
        "mode": args.mode,
        "scenario_count": len(rows),
        "mean_latency_seconds": round(statistics.mean(row["latency_seconds"] for row in rows), 3) if rows else 0,
        "mean_unknown_coverage": round(statistics.mean(row["unknown_coverage"] for row in rows), 3) if rows else 0,
        "budget_adherence_rate": round(
            sum(1 for row in rows if row["budget_ok"]) / max(len(rows), 1),
            3,
        ),
        "constraint_violation_total": sum(row["constraint_violations"] for row in rows),
        "rows": rows,
    }
    write_json(results_dir / "metrics.json", summary)
    print_table(rows)
    print(f"\nWrote outputs and metrics to {results_dir}")
    return 0


def evaluate_output(request: CurriculumRequest, output: dict[str, Any], latency: float) -> dict[str, Any]:
    videos = output.get("curriculum", [])
    total_duration = int(output.get("total_duration_minutes", 0))
    unknown_coverage, covered_unknown = _unknown_coverage(request, output)
    duplicate_pairs = _duplicate_pairs(videos)
    ordering_ok = _ordering_ok(videos)
    reason_grounding = _reason_grounding(videos)
    constraint_violations = _constraint_violations(request, videos)
    return {
        "persona_id": request.persona_id,
        "budget_minutes": request.time_budget_minutes,
        "video_count": len(videos),
        "total_duration_minutes": total_duration,
        "budget_ok": total_duration <= request.time_budget_minutes,
        "unknown_coverage": unknown_coverage,
        "covered_unknown": covered_unknown,
        "constraint_violations": constraint_violations,
        "duplicate_pairs": duplicate_pairs,
        "ordering_ok": ordering_ok,
        "reason_grounding": reason_grounding,
        "latency_seconds": round(latency, 3),
    }


def _unknown_coverage(request: CurriculumRequest, output: dict[str, Any]) -> tuple[float, list[str]]:
    fields: list[str] = []
    for video in output.get("curriculum", []):
        fields.extend(
            [
                video.get("title", ""),
                video.get("inclusion_reason", ""),
                " ".join(video.get("covers", [])),
            ]
        )
    evidence = " ".join(fields)
    score, matched = overlap_score(request.user_context.unknown, evidence)
    return round(score, 3), matched


def _constraint_violations(request: CurriculumRequest, videos: list[dict[str, Any]]) -> int:
    constraints = normalize(request.user_context.constraints)
    violations = 0
    max_duration = None
    for phrase in ["no video longer than", "under"]:
        if phrase in constraints:
            words = constraints.split()
            for index, word in enumerate(words):
                if word.isdigit():
                    max_duration = int(word)
                    break
    for video in videos:
        text = normalize(video.get("title", "") + " " + video.get("inclusion_reason", ""))
        if "100 seconds" in constraints and "100 seconds" in text:
            violations += 1
        if "no 3-hour" in constraints and ("3-hour" in text or "full course" in text):
            violations += 1
        if max_duration and int(video.get("duration_minutes", 0)) > max_duration:
            violations += 1
    return violations


def _duplicate_pairs(videos: list[dict[str, Any]]) -> int:
    duplicates = 0
    for index, left in enumerate(videos):
        left_terms = left.get("covers", []) + [left.get("title", "")]
        for right in videos[index + 1 :]:
            right_terms = right.get("covers", []) + [right.get("title", "")]
            if jaccard(left_terms, right_terms) >= 0.62:
                duplicates += 1
    return duplicates


def _ordering_ok(videos: list[dict[str, Any]]) -> bool:
    order = [_phase(video) for video in videos]
    return order == sorted(order)


def _phase(video: dict[str, Any]) -> int:
    text = normalize(video.get("title", "") + " " + video.get("inclusion_reason", ""))
    if any(term in text for term in ["setup", "vite", "install", "absolute beginners", "first"]):
        return 0
    if any(term in text for term in ["basics", "select", "where", "explained"]):
        return 1
    if any(term in text for term in ["project", "build", "hands-on", "lab"]):
        return 2
    if any(term in text for term in ["conflict", "debug", "polish", "deploy", "testing"]):
        return 3
    if any(term in text for term in ["advanced", "optimization", "production"]):
        return 4
    return 2


def _reason_grounding(videos: list[dict[str, Any]]) -> float:
    if not videos:
        return 0.0
    grounded = 0
    for video in videos:
        reason = video.get("inclusion_reason", "")
        covers = video.get("covers", [])
        if "Evidence:" in reason and (not covers or any(normalize(cover) in normalize(reason) for cover in covers)):
            grounded += 1
    return round(grounded / len(videos), 3)


def print_table(rows: list[dict[str, Any]]) -> None:
    headers = ["Persona", "Budget", "Videos", "Duration", "Budget OK", "Unknown", "Violations", "Latency"]
    widths = [28, 8, 6, 8, 9, 8, 10, 8]
    print(" ".join(header.ljust(width) for header, width in zip(headers, widths)))
    print(" ".join("-" * width for width in widths))
    for row in rows:
        values = [
            str(row["persona_id"])[:27],
            str(row["budget_minutes"]),
            str(row["video_count"]),
            str(row["total_duration_minutes"]),
            "yes" if row["budget_ok"] else "no",
            f"{row['unknown_coverage']:.2f}",
            str(row["constraint_violations"]),
            f"{row['latency_seconds']:.2f}s",
        ]
        print(" ".join(value.ljust(width) for value, width in zip(values, widths)))


if __name__ == "__main__":
    raise SystemExit(main())
