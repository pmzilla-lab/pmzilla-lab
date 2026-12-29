"""
Acceptance test of the private ticket project: the morning summary counts the tickets to do (author's decision of 22/12, step 1).

    uv run --with pyyaml python -W ignore -m unittest tests/morning_summary/test_tickets_statuses.py
"""
import datetime
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aide  # noqa: E402


class ToDoCountTest(unittest.TestCase):
    def test_queue_line_counts_the_to_do_status(self):
        issues = [aide.noeud_feature(1, "To do"), aide.noeud_feature(2, "To do"), aide.noeud_feature(3, "Backlog")]
        day = datetime.date.fromisoformat(aide.JOUR)
        with mock.patch.object(aide.roadmap, "lit_cache", lambda: (issues, day)):
            self.assertEqual(aide.ms.partie_file(day), {"state": "ok", "ready": 2, "cache_date": None})

    def test_queue_line_leaves_out_a_blocked_ticket(self):
        abandoned = aide.noeud_feature(4, aide.rm.DROPPED, state="CLOSED")
        abandoned["reason"] = "not_planned"
        waiting_open = aide.noeud_feature(2, "To do")
        waiting_open["blocked_by"] = [103]      # R-3, open in Backlog
        waiting_dropped = aide.noeud_feature(5, "To do")
        waiting_dropped["blocked_by"] = [104]      # R-4, abandoned
        issues = [aide.noeud_feature(1, "To do"), waiting_open, aide.noeud_feature(3, "Backlog"), abandoned, waiting_dropped]
        day = datetime.date.fromisoformat(aide.JOUR)
        with mock.patch.object(aide.roadmap, "lit_cache", lambda: (issues, day)):
            self.assertEqual(aide.ms.partie_file(day)["ready"], 1)


if __name__ == "__main__":
    unittest.main()
