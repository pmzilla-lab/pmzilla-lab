"""
Unit tests of the release dates on the board (author's decision of 23/12, R-20261223-91).

    uv run --with pyyaml python -W ignore -m unittest tests/gh_issue/test_gh_issue_release_dates.py

Fake gh only, with the two date issue fields of the organisation. No network, no real command, no real token.
"""
import datetime
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_gh_issue as base  # noqa: E402
import test_gh_issue_tickets_project as tickets  # noqa: E402

rm = base.rm
ISSUE_FIELDS = [{"id": 101, "node_id": "IFD_101", "name": "Start date"},
                {"id": 102, "node_id": "IFD_102", "name": "Target date"}]
GOLEM = ("2026-12-20", "2026-12-31")
LEVIATHAN = ("2027-01-04", "2027-01-16")


class CalendarTest(unittest.TestCase):
    def test_two_week_pace_from_a_monday_to_a_sunday_publication(self):
        """Decision of the author of 26/12: publication on Sunday; Golem keeps its last content on Thursday 31/12."""
        self.assertEqual((len(rm.RELEASES), list(rm.RELEASES)[-1]), (14, "Ziz"))
        previous = None
        for name, (start, end, publication) in rm.RELEASES.items():
            start, end, publication = (datetime.date.fromisoformat(d) for d in (start, end, publication))
            with self.subTest(release=name):
                if name == "Golem":
                    self.assertEqual((end, publication), (datetime.date(2026, 12, 31), datetime.date(2027, 1, 3)))
                else:
                    self.assertEqual((end.weekday(), publication.weekday(), (publication - end).days), (5, 6, 1))
                if previous:      # Golem opens on the Sunday of the register, the others the day after the previous publication
                    self.assertEqual((start, start.weekday()), (previous + datetime.timedelta(days=1), 0))
                previous = publication


class ReleaseDatesTest(tickets.TicketsBase):
    def setUp(self):
        super().setUp()
        self.st["issue_fields"] = ISSUE_FIELDS
        self.st["milestones"].append({"number": 5, "title": "Leviathan", "state": "open"})
        self.st["milestones"].append({"number": 6, "title": "Hydra", "state": "closed"})
        self.save()

    def dates(self, n=1):
        values = self.load().get("field_values", {}).get(str(n), {})
        return values.get("101"), values.get("102")

    def give_dates(self, n, dates):
        self.st.setdefault("field_values", {})[str(n)] = {"101": dates[0], "102": dates[1]}

    def ok(self, *args):
        code, out, err = self.run_cli(*args)
        self.assertEqual(code, 0, err)
        return out

    def test_edit_milestone_sets_both_dates(self):
        self.ok("edit", "R-1", "--milestone", "Leviathan")
        self.assertEqual(self.dates(), LEVIATHAN)

    def test_same_milestone_still_ensures_the_dates(self):
        self.ok("edit", "R-1", "--milestone", "Golem")
        self.assertEqual(self.dates(), GOLEM)

    def test_no_milestone_removes_the_dates(self):
        self.ok("edit", "R-1", "--milestone", "Golem")
        self.ok("edit", "R-1", "--no-milestone")
        self.assertEqual(self.dates(), (None, None))

    def test_backlog_keeps_the_dates(self):
        """R-20261225-43: a change of Status, Backlog included, never changes the release, so its dates stay."""
        self.ok("edit", "R-1", "--milestone", "Golem")
        self.ok("status", "R-1", "Backlog")
        self.assertEqual(self.dates(), GOLEM)

    def test_sync_sets_every_ticket_and_reports_one_line(self):
        self.seed(2, "Backlog")
        self.give_dates(2, GOLEM)
        self.st["issues"][-1]["milestone"] = None
        self.save()
        out = self.ok("sync-release-dates")
        self.assertEqual((self.dates(1), self.dates(2)), (GOLEM, (None, None)))
        self.assertIn("1 ticket(s) in a dated release, 1 set, 1 cleared, 0 without dates, 0 different, "
                      "0 in a release without calendar", out)

    def test_sync_dry_run_writes_nothing(self):
        out = self.ok("sync-release-dates", "--dry-run")
        self.assertIn("1 without dates", out)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_sync_only_writes_one_ticket_and_reads_it_back(self):
        self.seed(2, "Backlog")
        self.give_dates(2, GOLEM)
        self.st["issues"][-1]["milestone"] = None
        self.save()
        out = self.ok("sync-release-dates", "--only", "1")
        self.assertEqual((self.dates(1), self.dates(2)), (GOLEM, GOLEM))
        self.assertIn("1 ticket(s) in a dated release, 1 set, 0 cleared, 0 without dates, 0 different", out)

    def test_sync_only_refuses_an_issue_without_dates_to_keep(self):
        code, _, err = self.run_cli("sync-release-dates", "--only", "999")
        self.assertEqual(code, 7, err)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_sync_only_removes_the_dates_of_a_ticket_without_release(self):
        self.seed(2, "Backlog")
        self.st["field_values"] = {"2": {"101": GOLEM[0], "102": GOLEM[1], "200": "kept"}}
        self.st["issues"][-1]["milestone"] = None
        self.save()
        out = self.ok("sync-release-dates", "--only", "2")
        self.assertEqual(self.load()["field_values"]["2"], {"200": "kept"})
        self.assertIn("0 set, 1 cleared, 0 without dates, 0 different", out)

    def test_forbidden_removal_is_named_and_changes_nothing(self):
        self.seed(2, "Backlog")
        self.give_dates(2, GOLEM)
        self.st["issues"][-1]["milestone"] = None
        self.st["mode"] = {**self.st.get("mode", {}), "issue_field_mutations_forbidden": True}
        self.save()
        code, _, err = self.run_cli("sync-release-dates", "--only", "2")
        self.assertEqual(code, 6, err)
        self.assertIn("no right on issue fields (HTTP 403)", err)
        self.assertEqual(self.dates(2), GOLEM)

    def test_dates_are_posted_as_issue_fields_and_other_fields_are_kept(self):
        self.st["field_values"] = {"1": {"200": "kept"}}
        self.save()
        self.ok("edit", "R-1", "--milestone", "Leviathan")
        self.assertEqual(self.load()["field_values"]["1"]["200"], "kept")
        methods = [c["args"][c["args"].index("-X") + 1] for c in self.calls(writes_only=True)
                   if any("issue-field-values" in a for a in c["args"])]
        self.assertEqual(methods, ["POST"])

    def test_forbidden_token_is_named_and_changes_nothing(self):
        self.st["mode"] = {**self.st.get("mode", {}), "issue_fields_forbidden": True}
        self.save()
        code, _, err = self.run_cli("sync-release-dates")
        self.assertEqual(code, 6, err)
        self.assertIn("no right on issue fields (HTTP 403)", err)
        self.assertEqual(self.calls(writes_only=True), [])


class NumberedMilestoneTest(ReleaseDatesTest):
    """The milestones carry their display number on GitHub; commands and settings may name the release with or without it."""

    NUMBERS = {"Golem": "01 Golem", "Leviathan": "02 Leviathan"}

    def setUp(self):
        super().setUp()
        for milestone in self.st["milestones"]:
            milestone["title"] = self.NUMBERS.get(milestone["title"], milestone["title"])
        self.save()

    def test_ensure_milestone_with_the_bare_name_creates_no_duplicate(self):
        out = self.ok("ensure-milestone", "Golem")
        self.assertIn("nothing to do", out)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_move_to_the_current_release_named_without_number(self):
        self.ok("edit", "R-1", "--no-milestone")
        self.ok("status", "R-1", "Code")
        self.assertEqual(self.dates(), GOLEM)


if __name__ == "__main__":
    unittest.main()
