"""
Acceptance tests of the review of the private ticket project tool (blockers 1 and 3 to 6), one defect per class.

    uv run --with pyyaml python -W ignore -m unittest tests/gh_issue/test_gh_issue_tickets_review.py

Every gh call goes to the fake gh of this folder. No network, no real command.
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gh_issue as base  # noqa: E402
import test_gh_issue_tickets_project as tickets  # noqa: E402

g, rm = base.g, base.rm


class CloseWithUncheckedBoxesTest(tickets.TicketsBase):
    """1. An open change with an unchecked box blocks the closing (code 7), without any sub-ticket."""

    def with_change(self, **block_fields):
        block = rm.parse_block(self.st["issues"][0]["body"])
        block.update(method="openspec", change="demo", **block_fields)
        self.st["issues"][0]["body"] = rm.marker("R-1") + "\n" + rm.render_block(block)
        self.save()

    def refused(self):
        code, _, err = self.run_cli("close-feature", "R-1")
        self.assertEqual(code, 7, err)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_unchecked_box_refuses_and_writes_nothing(self):
        self.with_change()
        self.refused()

    def test_unchecked_box_in_the_groups_of_the_block_refuses(self):
        self.with_change(groups="1-2")
        self.refused()

    def test_all_boxes_checked_closes(self):
        self.with_change()
        tasks = self.root / "openspec" / "changes" / "demo" / "tasks.md"
        tasks.write_text(base.TASKS.replace("- [ ]", "- [x]"), encoding="utf-8")
        code, _, err = self.run_cli("close-feature", "R-1")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.load()["issues"]), 1)

    def test_unchecked_boxes_outside_the_groups_of_the_block_do_not_refuse(self):
        self.with_change(groups="1")
        code, _, err = self.run_cli("close-feature", "R-1")
        self.assertEqual(code, 0, err)


class FirstKeyNumberTest(tickets.TicketsBase):
    """3. Without first_key_number nothing is numbered; with it the numbers follow from it."""

    NEW = ("new-feature", "--title", "Readable result", "--theme", "outillage", "--kind", "atelier")

    def refused(self, *argv):
        code, _, err = self.run_cli(*argv)
        self.assertNotEqual(code, 0, "numbered without first_key_number")
        self.assertIn("first_key_number", err)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_new_feature_is_refused_without_the_setting(self):
        self.settings("tickets_repository: owner-x/repo-y")
        self.refused(*self.NEW)

    def test_promote_idea_is_refused_without_the_setting(self):
        self.settings("tickets_repository: owner-x/repo-y")
        idea = self.add_issue("R-9", "An idea", ["type:idea"], body=rm.idea_marker("an-idea") + "\n\ntext")
        self.refused("promote-idea", str(idea["number"]), "--theme", "outillage")

    def test_two_entries_follow_the_setting(self):
        self.settings("tickets_repository: owner-x/repo-y", "first_key_number: 700")
        for expected in ("R-700 ", "R-701 "):
            code, _, err = self.run_cli(*self.NEW)
            self.assertEqual(code, 0, err)
            self.assertTrue(self.load()["issues"][-1]["title"].startswith(expected), self.load()["issues"][-1]["title"])


class ReopenArrivesInBacklogTest(base.Base):
    """4. After a reopening, or its replay after a cut, the entry is in Backlog without rank, its release kept (R-20261225-43)."""

    def assert_in_backlog(self):
        issue = self.issue("R-1")
        self.assertEqual(issue["state"], "open")
        self.assertNotIn("rank", rm.parse_block(issue["body"]))
        self.assertEqual((issue["milestone"] or {}).get("title"), "Hydra")
        self.assertEqual(self.status_of("R-1"), "Backlog")

    def reopen_after_a_cut(self, writes_before_the_cut):
        self.st = self.load()
        self.st["mode"] = {"offline_after_writes": writes_before_the_cut}
        self.save()
        code, _, _ = self.run_cli("reopen-feature", "R-1", "--reason", "x")
        self.assertNotEqual(code, 0)
        self.st = self.load()
        self.st["mode"] = {}
        self.save()
        code, _, err = self.run_cli("reopen-feature", "R-1", "--reason", "x")
        self.assertEqual(code, 0, err)

    def test_replay_after_a_cut_before_the_status(self):
        self.add_feature(1, state="closed", status="Delivered", done_on="2026-10-01")
        self.reopen_after_a_cut(2)      # comment and state/body sent, no status
        self.assert_in_backlog()

    def test_duplicate_closed_in_code_comes_back_to_backlog(self):
        self.add_feature(1, state="closed", status="Code", rank=10)
        code, _, err = self.run_cli("reopen-feature", "R-1", "--reason", "x")
        self.assertEqual(code, 0, err)
        self.assert_in_backlog()

    def test_duplicate_closed_in_to_do_comes_back_to_backlog_after_a_cut(self):
        self.add_feature(1, state="closed", status="To do", rank=10)
        self.reopen_after_a_cut(2)
        self.assert_in_backlog()


class BoardCheckedBeforeTheFirstWriteTest(tickets.TicketsBase):
    """5. Board, asked fields and guard are checked before the first write."""

    def refused(self, *argv):
        code, _, err = self.run_cli(*argv)
        self.assertEqual(code, 6, err)
        self.assertEqual(self.calls(writes_only=True), [])

    def status_without_agent_field(self, status):
        self.set_release_golem()
        with mock.patch.dict(tickets.TEXT_FIELDS, clear=True):
            self.refused("status", "R-1", status, "--agent", "Amelia")

    def set_release_golem(self):
        self.st["issues"][0]["milestone"] = None      # Spec and Code would move the release first
        self.save()

    def test_spec_without_agent_field(self):
        self.status_without_agent_field("Spec")

    def test_code_without_agent_field(self):
        self.status_without_agent_field("Code")

    def test_backlog_without_agent_field(self):
        with mock.patch.dict(tickets.TEXT_FIELDS, clear=True):      # seeded with a rank and a release
            self.refused("status", "R-1", "Backlog", "--agent", "Amelia")

    def test_dropping_on_an_incomplete_board_posts_no_comment(self):
        self.st["project"]["options"] = [o for o in self.st["project"]["options"] if o["name"] != "Dropped"]
        self.save()
        reason = self.root / "reason.txt"
        reason.write_text("No longer needed.\n", encoding="utf-8")
        self.refused("close-feature", "R-1", "--reason", "dropped", "--comment-file", str(reason))


class ExpectedClearedAfterACutTest(tickets.TicketsBase):
    """6. Replaying the command after a cut still empties the expected line."""

    def test_replay_empties_the_expected_line(self):
        self.st["project"]["items"][0].update(status=tickets.WAITING, Agent="Janus", Expected="Run the command")
        self.st["mode"] = {"fail_after_writes": 1}
        self.save()
        code, _, _ = self.run_cli("status", "R-1", "Review")
        self.assertNotEqual(code, 0)
        self.st = self.load()
        self.st["mode"] = {}
        self.save()
        code, _, err = self.run_cli("status", "R-1", "Review")
        self.assertEqual(code, 0, err)
        self.assertEqual((self.item()["status"], self.item()["Expected"]), ("Review", ""))


if __name__ == "__main__":
    unittest.main()
