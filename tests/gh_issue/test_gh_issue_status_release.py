"""
A change of Status never changes the release of a ticket that already has one (author's decision of 2026-12-25, backlog mechanics,
slice 1, R-1065). A ticket without a release takes the current one. Changing the release stays a separate command (edit --milestone).

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/gh_issue -p test_gh_issue_status_release.py
"""
import unittest

from test_gh_issue import Base

LEVIATHAN = {"title": "Leviathan", "number": 5}
FAMILY = ("R-1", "R-1/g1", "R-1/g2", "R-1/t2.2", "R-1/g3")


class ReleaseBase(Base):
    def setUp(self):
        super().setUp()
        self.st["milestones"].append({"number": 5, "title": "Leviathan", "state": "open"})
        self.save()
        self.add_feature(1, change="demo", status="To do")
        self.run_cli("sync-tasks", "R-1")
        self.set_release("Namazu")      # the current release is another one than the ticket's

    def put(self, milestone, keys=FAMILY):
        st = self.load()
        numbers = {self.number_of(k) for k in keys}
        for issue in st["issues"]:
            if issue["number"] in numbers:
                issue["milestone"] = dict(milestone) if milestone else None
        self.st = st
        self.save()

    def status(self, value):
        code, out, err = self.run_cli("status", "R-1", value)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.status_of("R-1"), value)
        return out


class StatusKeepsTheRelease(ReleaseBase):
    def test_leviathan_ticket_stays_in_leviathan_through_spec_then_code(self):
        self.put(LEVIATHAN)
        before = len(self.milestone_writes())
        for value in ("Spec", "Code"):
            with self.subTest(status=value):
                out = self.status(value)
                self.assertEqual([self.milestone_of(k) for k in FAMILY], ["Leviathan"] * 5)
                self.assertNotIn("moved", out)
        self.assertEqual(len(self.milestone_writes()), before)

    def test_sub_issue_with_its_own_release_keeps_it(self):
        self.put(LEVIATHAN)
        self.put({"title": "Hydra", "number": 1}, keys=("R-1/g2",))
        self.status("Code")
        self.assertEqual(self.milestone_of("R-1"), "Leviathan")
        self.assertEqual(self.milestone_of("R-1/g2"), "Hydra")

    def test_leviathan_ticket_back_in_backlog_keeps_its_release(self):
        self.put(LEVIATHAN)
        self.status("Code")
        before = len(self.milestone_writes())
        out = self.status("Backlog")
        self.assertEqual([self.milestone_of(k) for k in FAMILY], ["Leviathan"] * 5)
        self.assertEqual(len(self.milestone_writes()), before)
        self.assertNotIn("removed milestone", out)
        self.assertNotIn("\nrank:", self.issue("R-1")["body"])      # Backlog still carries no rank

    def test_reopened_ticket_keeps_its_release(self):
        self.put(LEVIATHAN)
        self.st = self.load()
        number = self.number_of("R-1")
        next(i for i in self.st["issues"] if i["number"] == number).update(state="closed", state_reason="completed")
        self.save()
        before = len(self.milestone_writes())
        code, out, err = self.run_cli("reopen-feature", "R-1", "--reason", "closed by mistake")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.status_of("R-1"), "Backlog")
        self.assertEqual(self.milestone_of("R-1"), "Leviathan")
        self.assertEqual(len(self.milestone_writes()), before)

    def test_sub_issue_without_a_release_takes_the_one_of_its_ticket(self):
        self.put(LEVIATHAN)
        self.put(None, keys=("R-1/g1",))
        self.put({"title": "Hydra", "number": 1}, keys=("R-1/g2",))
        before = len(self.milestone_writes())
        out = self.status("Code")
        self.assertEqual([self.milestone_of(k) for k in ("R-1", "R-1/g1", "R-1/g2")], ["Leviathan", "Leviathan", "Hydra"])
        self.assertEqual(len(self.milestone_writes()), before + 1)
        self.assertIn("moved 1 sub-issue(s) of R-1 to Leviathan", out)

    def test_reopening_run_again_after_a_cut_keeps_the_release(self):
        self.put(LEVIATHAN)
        self.st = self.load()
        number = self.number_of("R-1")
        next(i for i in self.st["issues"] if i["number"] == number).update(state="closed", state_reason="completed")
        self.st["mode"] = {"offline_after_writes": 2}      # comment and state sent, the Status is not
        self.save()
        before = len(self.milestone_writes())
        code, _, _ = self.run_cli("reopen-feature", "R-1", "--reason", "closed too early")
        self.assertNotEqual(code, 0)
        self.st = self.load()
        self.st["mode"] = {}
        self.save()
        code, out, err = self.run_cli("reopen-feature", "R-1", "--reason", "closed too early")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.status_of("R-1"), "Backlog")
        self.assertEqual(self.milestone_of("R-1"), "Leviathan")
        self.assertEqual(len(self.milestone_writes()), before)

    def test_ticket_without_release_takes_the_current_one(self):
        self.put(None)
        out = self.status("Spec")
        self.assertEqual([self.milestone_of(k) for k in FAMILY], ["Namazu"] * 5)
        self.assertIn("moved R-1 and 4 sub-issue(s) to Namazu", out)


if __name__ == "__main__":
    unittest.main()
