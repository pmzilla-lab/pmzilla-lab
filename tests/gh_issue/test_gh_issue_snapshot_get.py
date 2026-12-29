"""
Tests of tools/gh_issue.py: Snapshot.get on a key carried by a closed ticket and an open one (R-857 follow-up),
then new-task and Snapshot.features on such a key.
No GitHub call: the snapshot is built from in-memory issues, the commands run on the fake gh of test_gh_issue.py.

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/gh_issue -q -f
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import gh_issue
from test_gh_issue import Base

rm = gh_issue.rm

KEY = "R-1"


def issue(number, state, key=KEY):
    return {"number": number, "state": state, "title": f"{key} · t", "body": f"{rm.marker(key)}\n"}


class SnapshotGet(unittest.TestCase):
    def number(self, *issues):
        return gh_issue.Snapshot(list(issues)).get(KEY)["number"]

    def test_open_ticket_wins_when_the_closed_one_is_listed_first(self):
        self.assertEqual(self.number(issue(1, "closed"), issue(2, "open")), 2)

    def test_open_ticket_wins_when_it_is_listed_first(self):
        self.assertEqual(self.number(issue(2, "open"), issue(1, "closed")), 2)

    def test_single_ticket_is_returned_open_or_closed(self):
        self.assertEqual(self.number(issue(1, "open")), 1)
        self.assertEqual(self.number(issue(1, "closed")), 1)

    def test_all_closed_keeps_the_first_listed(self):
        self.assertEqual(self.number(issue(1, "closed"), issue(2, "closed")), 1)
        self.assertEqual(self.number(issue(2, "closed"), issue(1, "closed")), 2)

    def test_unknown_key_returns_none(self):
        self.assertIsNone(gh_issue.Snapshot([issue(1, "open", "R-2")]).get(KEY))


class FeaturesOnADuplicateKey(unittest.TestCase):
    def feature(self, number, state, rank=None):
        block = {"id": KEY, "theme": "outillage", "estimate": "1h", "method": "openspec", "model": "sonnet",
                 "conditions": ""}
        if rank:
            block["rank"] = rank
        ticket = issue(number, state)
        ticket["body"] += "\n" + rm.render_block(block)
        return ticket

    def test_rank_of_the_open_ticket_is_taken_whatever_the_order(self):
        closed, opened = self.feature(1, "closed"), self.feature(2, "open", rank=10)
        for order in ([closed, opened], [opened, closed]):
            with self.subTest(first=order[0]["state"]):
                snap = gh_issue.Snapshot(order)
                self.assertEqual([(k, i["number"]) for k, i in snap.features()], [(KEY, 2)])
                self.assertEqual(gh_issue.open_ranks(snap), {10: KEY})


class NewTaskOnADuplicateKey(Base):
    def setUp(self):
        super().setUp()
        self.body_file = Path(self.tmp.name) / "task.md"
        self.body_file.write_text("Task body.\n", encoding="utf-8")
        self.add_feature(1)

    def ticket(self, title, state):
        return self.add_issue("R-1/u1", f"R-1 · {title}", ["type:task", "owner:user"], state=state)["number"]

    def new_task(self):
        code, out, err = self.run_cli("new-task", KEY, "--title", "Wanted", "--body-file", str(self.body_file))
        self.assertEqual(code, 0, err)
        return out, self.load().get("sub", {}).get("1", [])

    def test_a_ticket_with_another_title_is_neither_linked_nor_announced(self):
        self.ticket("Wanted", "closed")
        other = self.ticket("Other", "open")
        out, linked = self.new_task()
        self.assertNotIn(other, linked)
        self.assertNotIn(f"(#{other})", out)

    def test_open_ticket_with_the_title_is_linked_when_listed_after_a_closed_one(self):
        self.ticket("Other", "closed")
        wanted = self.ticket("Wanted", "open")
        out, linked = self.new_task()
        self.assertEqual(linked, [wanted])
        self.assertIn(f"linked R-1/u1 (#{wanted})", out)
        self.assertEqual(len(self.load()["issues"]), 3)

    def test_two_tickets_with_the_title_the_open_one_wins(self):
        self.ticket("Wanted", "closed")
        wanted = self.ticket("Wanted", "open")
        out, linked = self.new_task()
        self.assertEqual(linked, [wanted])
        self.assertIn(f"linked R-1/u1 (#{wanted})", out)


if __name__ == "__main__":
    unittest.main()
