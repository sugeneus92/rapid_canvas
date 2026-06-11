from __future__ import annotations

import unittest
from pathlib import Path

from curriculum_builder.agent import build_curriculum
from curriculum_builder.io import read_json
from curriculum_builder.models import CurriculumRequest, ValidationError


ROOT = Path(__file__).resolve().parents[1]


class AgentTests(unittest.TestCase):
    def test_reference_persona_respects_budget_and_constraints(self) -> None:
        request = CurriculumRequest.from_dict(read_json(ROOT / "test_set" / "weekend_react_dev.json"))
        output = build_curriculum(request, mode="fixture")
        titles = " ".join(video["title"] for video in output["curriculum"])

        self.assertLessEqual(output["total_duration_minutes"], request.time_budget_minutes)
        self.assertNotIn("100 Seconds", titles)
        self.assertTrue(any("Vite" in video["title"] for video in output["curriculum"]))
        self.assertTrue(any("Habit" in video["title"] for video in output["curriculum"]))

    def test_validation_rejects_bad_budget(self) -> None:
        with self.assertRaises(ValidationError):
            CurriculumRequest.from_dict(
                {
                    "goal": "Learn SQL",
                    "time_budget_minutes": 5,
                    "user_context": {"known": [], "unknown": ["SQL"]},
                }
            )


if __name__ == "__main__":
    unittest.main()
