from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from curriculum_builder.agent import build_curriculum
from curriculum_builder.io import read_json, write_json, write_text
from curriculum_builder.models import CurriculumRequest, ValidationError
from curriculum_builder.pipeline.reasoner import to_markdown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a tailored YouTube learning curriculum.")
    parser.add_argument("--input", "-i", required=True, help="Path to curriculum request JSON.")
    parser.add_argument("--output", "-o", help="Path to write JSON output. Defaults to stdout.")
    parser.add_argument(
        "--markdown-output",
        help="Optional path to write a human-readable Markdown curriculum.",
    )
    parser.add_argument(
        "--mode",
        choices=["auto", "live", "fixture"],
        default="auto",
        help="Discovery mode. auto uses YouTube API when YOUTUBE_API_KEY is set, otherwise fixtures.",
    )
    parser.add_argument("--max-candidates", type=int, default=48, help="Candidate cap before filtering.")
    args = parser.parse_args(argv)

    try:
        request = CurriculumRequest.from_dict(read_json(args.input))
        output = build_curriculum(request, mode=args.mode, max_candidates=args.max_candidates)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.output:
        write_json(args.output, output)
    else:
        json.dump(output, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")

    if args.markdown_output:
        write_text(Path(args.markdown_output), to_markdown(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
