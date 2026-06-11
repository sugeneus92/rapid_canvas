from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from curriculum_builder.io import read_json, write_json
from curriculum_builder.llm_client import LLMError, chat_completion, extract_json


RUBRIC = [
    "goal_alignment",
    "personalization",
    "ordering",
    "efficiency",
    "reason_quality",
    "trace_quality",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run an optional LLM-as-judge pass over saved evaluation outputs.")
    parser.add_argument("--test-dir", default=str(ROOT / "test_set"))
    parser.add_argument("--results-dir", default=str(ROOT / "evaluation" / "results"))
    parser.add_argument("--model", help="Override OPENROUTER_MODEL or ANTHROPIC_MODEL.")
    args = parser.parse_args()

    test_dir = Path(args.test_dir)
    results_dir = Path(args.results_dir)
    judgments: list[dict[str, Any]] = []

    for input_path in sorted(test_dir.glob("*.json")):
        request = read_json(input_path)
        persona_id = request.get("persona_id") or input_path.stem
        output_path = results_dir / f"{persona_id}.output.json"
        if not output_path.exists():
            print(f"skipping {persona_id}: missing {output_path}", file=sys.stderr)
            continue
        output = read_json(output_path)
        try:
            judgment = judge_one(request, output, args.model)
        except LLMError as exc:
            print(f"error judging {persona_id}: {exc}", file=sys.stderr)
            return 2
        judgment["persona_id"] = persona_id
        judgments.append(judgment)
        print(f"judged {persona_id}")

    summary = summarize(judgments)
    write_json(results_dir / "llm_judgments.json", {"summary": summary, "judgments": judgments})
    print(f"Wrote {results_dir / 'llm_judgments.json'}")
    return 0


def judge_one(request: dict[str, Any], output: dict[str, Any], model: str | None) -> dict[str, Any]:
    prompt = {
        "request": request,
        "curriculum_output": output,
        "rubric": {
            name: "Score 1-5 and justify in one short sentence." for name in RUBRIC
        },
    }
    messages = [
        {
            "role": "system",
            "content": (
                "You are a strict evaluator for a YouTube learning curriculum agent. "
                "Judge tailoring, evidence grounding, budget use, and trace quality. "
                "Return only JSON with keys: scores, justifications, overall_notes. "
                "scores must contain goal_alignment, personalization, ordering, efficiency, "
                "reason_quality, trace_quality as integers 1-5."
            ),
        },
        {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
    ]
    raw = chat_completion(messages, model=model, temperature=0.0)
    parsed = extract_json(raw)
    scores = parsed.get("scores", {})
    for name in RUBRIC:
        value = scores.get(name)
        if not isinstance(value, int) or not 1 <= value <= 5:
            raise LLMError(f"Judge returned invalid score for {name}: {value!r}")
    return parsed


def summarize(judgments: list[dict[str, Any]]) -> dict[str, float]:
    if not judgments:
        return {}
    summary: dict[str, float] = {}
    for name in RUBRIC:
        values = [judgment["scores"][name] for judgment in judgments]
        summary[name] = round(sum(values) / len(values), 2)
    return summary


if __name__ == "__main__":
    raise SystemExit(main())
