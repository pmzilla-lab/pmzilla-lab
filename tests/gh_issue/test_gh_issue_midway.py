"""
A write command stopped midway reads the ticket again, names what is missing and completes it when run again
(change workflow-backlog-morning-check, capability workflow-github-issues, R-1065).

    uv run --with pyyaml python -W ignore -m unittest discover -s tests/gh_issue -p test_gh_issue_midway.py
"""
import json
import unittest
from unittest import mock

import test_gh_issue as base          # first: it puts tools/ on the module path
import test_gh_issue_tickets_project as tickets
import roadmap_model as rm

AGENT_LINE = "R-1 incomplete: missing agent; run the same command again"
ARGS = ("status", "R-1", "Code", "--agent", "amelia")


class MidwayTest(tickets.TicketsBase):
    def setUp(self):
        super().setUp()
        issue = self.st["issues"][0]      # already started: status Code writes the Status, then the agent field, nothing else
        block = rm.parse_block(issue["body"])
        block["started_on"] = "2026-10-01"
        issue["body"] = rm.marker("R-1") + "\n" + rm.render_block(block)
        self.save()

    def mode(self, **mode):
        self.st = self.load()
        self.st["mode"] = mode
        self.save()

    def github(self, change):
        """change(args, stdin) returns (answer, stdin): an answer replaces GitHub's, else the request goes on with this stdin."""
        real = base.fake_gh_core.handle

        def handle(args, stdin, env, devnull):
            answer, stdin = change(args, stdin)
            return answer if answer is not None else real(args, stdin, env, devnull)

        patch = mock.patch.object(base.fake_gh_core, "handle", handle)
        patch.start()
        self.addCleanup(patch.stop)

    def test_stopped_after_the_first_write_names_what_is_missing(self):
        self.mode(fail_after_writes=1)      # the Status is written, the agent field is refused
        code, out, err = self.run_cli(*ARGS)
        self.assertEqual(code, 1, out + err)
        self.assertEqual(self.item()["status"], "Code")
        self.assertIn(AGENT_LINE, out + err)

    def test_the_same_command_run_again_sends_only_what_is_missing(self):
        self.mode(fail_after_writes=1)
        self.run_cli(*ARGS)
        self.mode()
        before = self.issue("R-1")
        sent = len(self.calls(writes_only=True))
        code, out, err = self.run_cli(*ARGS)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.calls(writes_only=True)), sent + 1)
        self.assertEqual(self.item()["status"], "Code")
        after = self.issue("R-1")
        self.assertEqual((after["body"], after["milestone"]), (before["body"], before["milestone"]))
        self.assertNotIn("incomplete", out + err)

    def test_everything_in_place_is_read_again_and_says_nothing_more(self):
        code, out, err = self.run_cli(*ARGS)
        self.assertEqual(code, 0, err)
        self.assertNotIn("incomplete", out + err)
        calls = self.calls()
        last_write = max(k for k, c in enumerate(calls) if c["write"])
        self.assertTrue(calls[last_write + 1:], "no final read after the last write")

    def test_value_not_kept_by_github_gives_code_8(self):
        self.st = self.load()
        self.st["issues"][0]["milestone"] = None
        self.save()

        def drop_the_milestone(args, stdin):
            if "PATCH" in args and "milestone" in (stdin or ""):
                payload = json.loads(stdin)
                payload.pop("milestone")
                stdin = json.dumps(payload)
            return None, stdin

        self.github(drop_the_milestone)
        code, out, err = self.run_cli("edit", "R-1", "--milestone", "Golem")
        self.assertEqual(code, 8, out + err)
        self.assertIn("R-1 incomplete: missing milestone; run the same command again", out + err)

    def test_final_read_impossible_gives_code_8_and_says_so(self):
        written = []

        def stop_answering_after_the_first_write(args, stdin):
            if written:
                return (1, "", "error connecting to api.github.com"), stdin
            if "updateProjectV2ItemFieldValue" in (stdin or ""):
                written.append(True)
            return None, stdin

        self.github(stop_answering_after_the_first_write)
        code, out, err = self.run_cli(*ARGS)
        self.assertEqual(code, 8, out + err)
        self.assertIn("state unknown", out + err)
        self.assertIn("R-1 not read back; run the same command again, it completes what is missing", out + err)

    def test_new_ticket_stopped_before_its_status_is_not_to_be_run_again(self):
        def refuse_the_status(args, stdin):
            if "updateProjectV2ItemFieldValue" in (stdin or ""):
                return (1, "", "gh: Server Error (HTTP 502)"), stdin
            return None, stdin

        self.github(refuse_the_status)
        code, out, err = self.run_cli("new-feature", "--title", "T", "--theme", "outillage", "--kind", "produit")
        self.assertNotEqual(code, 0, out + err)
        self.assertIn("R-2 incomplete: missing status; complete it with status or edit, do not run new-feature again", out + err)


if __name__ == "__main__":
    unittest.main()
