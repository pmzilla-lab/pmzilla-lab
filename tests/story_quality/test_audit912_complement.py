"""Audit R-912, second pass, K2-2: at a raised threshold, the report leaves no verdict count that its masked sum gives away.

Audited 47, met 20, three other verdicts at 9, threshold 10: the three masked cells would add up to 27, their highest possible sum.
Invented team.

    bash tests/run_all.sh story_quality </dev/null
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import story_quality_data as data  # noqa: E402
from aide_story_quality import SOCLE  # noqa: E402

ROW = {"team": "Equipe Zzalpha", "item_kind": "story", "criterion_code": "story-un", "origin": "core", "link": "ticket_template",
       "audited": 47, "met": 20, "not_met": 9, "not_applicable": 9, "undetermined": 9}


class MaskedSumAtItsBound(unittest.TestCase):
    def test_no_verdict_is_visible(self):
        report = data.report_data([ROW], [], [], data.effective_grid(SOCLE, None, "en"), threshold=None, min_cell=10)
        line = report["teams"][0]["criteria"]["story"][0]
        for name in ("met", "not_met", "not_applicable", "undetermined"):
            with self.subTest(name=name):
                self.assertEqual(line["counts"][name], {"state": "masked", "threshold": 10})
        self.assertEqual(line["share_met"]["state"], "masked")


if __name__ == "__main__":
    unittest.main()
