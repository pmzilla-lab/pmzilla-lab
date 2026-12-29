"""
Acceptance tests of the private ticket project (author's decision of 22/12, step 1), written before the code.

    uv run --with pyyaml python -W ignore -m unittest tests/gh_issue/test_gh_issue_tickets_project.py

Every gh call goes to the fake gh of this folder, extended here with the two text fields of the board. No network, no real
command, no real token: the token below is fake.

Interface assumed where the decision is silent (to be confirmed by the coordinator before coding):
  status <key> <status> [--agent <name>] [--expected <one line>] ;
  new-feature --title <t> --theme <th> --kind produit|atelier (no --milestone) ;
  settings keys tickets_repository and first_key_number in tools/roadmap_settings.yaml.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fake_gh_core  # noqa: E402
import test_gh_issue as base  # noqa: E402

g, rm = base.g, base.rm
AUTHOR = "testperson-zz"      # synthetic: the real name comes from a local untracked setting
WAITING = "Waiting for " + AUTHOR
STATUSES = ("Backlog", "To do", "Spec", "Code", "Review", WAITING, "Delivered", "Dropped")
FAKE_TOKEN = "ghp_FAKEfakeFAKEfake0123456789abcdefgh"
TEXT_FIELDS = {"F_AGENT": "Agent", "F_EXPECTED": "Expected"}
REPO_ROOT = HERE.parents[1]


def with_text_fields(handle):
    """The existing fake, plus the text fields Agent and Expected (listed with the fields, set and cleared per item)."""

    def extended(args, stdin, environ, stdin_devnull=False):
        body = json.loads(stdin) if stdin and "graphql" in args else {}
        query, v = body.get("query", ""), body.get("variables", {})
        is_value = "ProjectV2ItemFieldValue" in query and v.get("field") in TEXT_FIELDS
        state_path = Path(environ["FAKE_GH_STATE"])
        if is_value:
            state = json.loads(state_path.read_text(encoding="utf-8"))
            mode = state.get("mode", {})
            limit = mode.get("fail_after_writes")
            refused = mode.get("reject_writes") or (limit is not None and mode.get("writes", 0) >= limit)
            if refused:
                return handle(args, stdin, environ, stdin_devnull)      # the common fake logs and refuses it
            with open(environ["FAKE_GH_LOG"], "a", encoding="utf-8") as f:
                f.write(json.dumps({"args": args, "stdin": stdin, "write": True}) + "\n")
            item = next(x for x in state["project"]["items"] if x["id"] == v["item"])
            rest = [x for k, x in v.items() if k not in ("project", "item", "field")]
            cleared = "clearProjectV2ItemFieldValue" in query or not rest or not rest[0]
            item[TEXT_FIELDS[v["field"]]] = "" if cleared else rest[0]
            state.setdefault("mode", {})["writes"] = mode.get("writes", 0) + 1
            state_path.write_text(json.dumps(state), encoding="utf-8")
            return 0, "HTTP/2.0 200 OK\r\n\r\n" + json.dumps({"data": {}}) + "\n", ""
        code, out, err = handle(args, stdin, environ, stdin_devnull)
        if code == 0 and "projectsV2" in query:
            head, sep, payload = out.partition("\r\n\r\n")
            data = json.loads(payload if sep else out)
            for node in data["data"]["repositoryOwner"]["projectsV2"]["nodes"]:
                node["fields"]["nodes"] += [{"id": i, "name": n} for i, n in TEXT_FIELDS.items()]
            out = (head + sep if sep else "") + json.dumps(data) + "\n"
        return code, out, err

    return extended


def synthetic_statuses():
    """The status constants of the model with the waiting status of the synthetic author."""
    def swap(names):
        return tuple(WAITING if n == rm.WAITING else n for n in names)
    return {"WAITING": WAITING, "STATUSES": swap(rm.STATUSES), "RANKED_STATUSES": swap(rm.RANKED_STATUSES),
            "STARTED_STATUSES": swap(rm.STARTED_STATUSES)}


class TicketsBase(base.Base):
    def setUp(self):
        q = mock.patch.object(fake_gh_core, "handle", with_text_fields(fake_gh_core.handle))
        q.start()
        self.addCleanup(q.stop)
        for name, value in synthetic_statuses().items():
            p = mock.patch.object(rm, name, value)
            p.start()
            self.addCleanup(p.stop)
        super().setUp()
        (self.root / ".pmzilla" / "identifiants.txt").write_text(base.IDENT + "\n" + AUTHOR + "\n", encoding="utf-8")
        self.settings("tickets_repository: owner-x/repo-y", "first_key_number: 1")
        self.st["milestones"].append({"number": 4, "title": "Golem", "state": "open"})
        self.st["project"]["options"] = [{"id": "s%d" % i, "name": n} for i, n in enumerate(STATUSES)]
        self.seed(1, "Spec")
        self.save()

    def settings(self, *lines):
        (self.root / "tools").mkdir(exist_ok=True)
        (self.root / "tools" / "roadmap_settings.yaml").write_text("\n".join(("current_release: Golem",) + lines) + "\n",
                                                                   encoding="utf-8")

    def seed(self, n, status, **item):
        key = "R-%d" % n
        block = {"id": key, "theme": "outillage", "estimate": "tbd", "method": "direct-prompt", "model": "tbd",
                 "conditions": "", "rank": n * 10}
        self.st["issues"].append({"number": n, "id": 9000 + n, "node_id": "I_%d" % n, "title": rm.feature_title(n, "Result %d" % n),
                                  "body": rm.marker(key) + "\n" + rm.render_block(block), "state": "open", "state_reason": None,
                                  "labels": [{"name": rm.LABEL_FEATURE}, {"name": "theme:outillage"}],
                                  "milestone": {"title": "Golem", "number": 4}})
        self.st["project"]["items"].append({"id": "PVTI_%d" % n, "number": n, "status": status, **item})

    def item(self, n=1):
        return next(x for x in self.load()["project"]["items"] if x["number"] == n)


class StatusesTest(TicketsBase):
    def test_statuses_are_the_eight_of_the_decision_in_order(self):
        self.assertEqual(tuple(rm.STATUSES), STATUSES)

    def test_each_new_status_can_be_set(self):
        for status in ("Backlog", "To do", "Code", "Review"):
            with self.subTest(status=status):
                code, _, err = self.run_cli("status", "R-1", status)
                self.assertEqual(code, 0, err)
                self.assertEqual(self.item()["status"], status)

    def test_old_status_is_refused_and_nothing_is_sent(self):
        code, _, _ = self.run_cli("status", "R-1", "Todo")
        self.assertEqual(code, 2)
        self.assertEqual(self.calls(writes_only=True), [])


class WaitingNameTest(unittest.TestCase):
    def test_the_waiting_status_is_named_from_the_local_author_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".pmzilla").mkdir()
            (Path(tmp) / ".pmzilla" / "tickets-author.txt").write_text(AUTHOR + "\n", encoding="utf-8")
            code = "import sys; sys.path.insert(0, sys.argv[1]); import roadmap_model as m; print(m.WAITING); print(m.STATUSES[5])"
            done = subprocess.run([sys.executable, "-c", code, str(REPO_ROOT / "tools")], capture_output=True, text=True,
                                  timeout=60, env={**os.environ, "PMZILLA_LAB_WORKSPACE": tmp})
        self.assertEqual(done.stdout.splitlines(), [WAITING, WAITING], done.stderr)


class AgentAndExpectedTest(TicketsBase):
    def test_agent_changes_with_the_status(self):
        code, _, err = self.run_cli("status", "R-1", "Code", "--agent", "Amelia")
        self.assertEqual(code, 0, err)
        self.assertEqual((self.item()["status"], self.item()["Agent"]), ("Code", "Amelia"))

    def test_waiting_status_records_the_expected_line(self):
        code, _, err = self.run_cli("status", "R-1", WAITING, "--agent", "Janus", "--expected", "Plug in the backup disk")
        self.assertEqual(code, 0, err)
        self.assertEqual((self.item()["status"], self.item()["Agent"], self.item()["Expected"]),
                         (WAITING, "Janus", "Plug in the backup disk"))

    def test_waiting_status_without_expected_line_is_refused(self):
        code, _, err = self.run_cli("status", "R-1", WAITING, "--agent", "Janus")
        self.assertEqual(code, 2, err)
        self.assertIn("--expected", err)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_expected_line_outside_the_waiting_status_is_refused(self):
        code, _, err = self.run_cli("status", "R-1", "Code", "--expected", "Answer the question")
        self.assertEqual(code, 2, err)
        self.assertNotIn("unrecognized arguments", err)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_leaving_the_waiting_status_clears_the_expected_line(self):
        self.st["project"]["items"][0].update(status=WAITING, Agent="Janus", Expected="Run the command")
        self.save()
        code, _, err = self.run_cli("status", "R-1", "Code", "--agent", "Amelia")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.item()["Expected"], "")

    def test_expected_of_two_lines_is_refused(self):
        code, _, err = self.run_cli("status", "R-1", WAITING, "--agent", "Janus", "--expected", "first\nsecond")
        self.assertEqual(code, 2, err)
        self.assertNotIn("unrecognized arguments", err)
        self.assertEqual(self.calls(writes_only=True), [])


class NameGuardAndRolesTest(TicketsBase):
    def refused(self, *argv):
        code, out, err = self.run_cli(*argv)
        self.assertEqual(code, 3, err)
        self.assertEqual(self.calls(writes_only=True), [])
        return out + err

    def test_sensitive_name_in_expected_is_refused_without_being_quoted(self):
        said = self.refused("status", "R-1", WAITING, "--agent", "Janus", "--expected", "Ask " + base.NAME)
        self.assertNotIn(base.NAME, said)

    def test_personal_identifier_in_expected_is_refused(self):
        said = self.refused("status", "R-1", WAITING, "--agent", "Janus", "--expected", "Ask " + base.IDENT)
        self.assertNotIn(base.IDENT, said)

    def test_waiting_status_name_is_the_only_allowed_mention_of_the_author(self):
        code, _, err = self.run_cli("status", "R-1", WAITING, "--agent", "Janus", "--expected", "Answer yes or no")
        self.assertEqual(code, 0, err)

    def test_agent_is_a_known_role_only(self):
        code, _, err = self.run_cli("status", "R-1", "Code", "--agent", "Jane Doe")
        self.assertEqual(code, 2, err)
        self.assertNotIn("unrecognized arguments", err)
        self.assertEqual(self.calls(writes_only=True), [])


class TokenNeverShownTest(TicketsBase):
    def test_token_echoed_by_a_refusal_never_reaches_the_output(self):
        self.st["mode"] = {"reject_writes": True, "reject_message": "gh: token %s lacks rights (HTTP 403)" % FAKE_TOKEN}
        self.save()
        with mock.patch.dict(os.environ, {"GH_TOKEN": FAKE_TOKEN}):
            code, out, err = self.run_cli("status", "R-1", "Code")
        self.assertEqual(code, 1, err)
        self.assertNotIn(FAKE_TOKEN, out + err)

    def test_token_is_never_passed_as_an_argument_or_input_of_gh(self):
        with mock.patch.dict(os.environ, {"GH_TOKEN": FAKE_TOKEN}):
            code, out, err = self.run_cli("status", "R-1", "Code", "--agent", "Amelia")
        self.assertEqual(code, 0, err)
        self.assertNotIn(FAKE_TOKEN, out + err + self.log_path.read_text(encoding="utf-8"))


class FirstRefusalTest(TicketsBase):
    ARGV = ("status", "R-1", WAITING, "--agent", "Janus", "--expected", "Run the command")

    def test_first_refused_write_stops_the_command(self):
        self.st["mode"] = {"reject_writes": True}
        self.save()
        code, _, err = self.run_cli(*self.ARGV)
        self.assertEqual(code, 1, err)
        self.assertEqual(len(self.calls(writes_only=True)), 1)
        self.assertIn("GitHub refused", err)

    def test_refusal_after_one_write_sends_nothing_more(self):
        self.st["mode"] = {"fail_after_writes": 1}
        self.save()
        code, _, err = self.run_cli(*self.ARGV)
        self.assertEqual(code, 1, err)
        self.assertEqual(len(self.calls(writes_only=True)), 2)
        self.assertIn("1 write(s) were confirmed", err)


class TicketsRepositoryTest(TicketsBase):
    def test_repository_comes_from_the_settings_not_from_origin(self):
        self.settings("tickets_repository: owner-x/tickets")
        self.st["repo"] = "owner-x/tickets"
        self.save()
        code, _, err = self.run_cli("status", "R-1", "Code")
        self.assertEqual(code, 0, err)
        paths = [a for c in self.calls() for a in c["args"] if a.startswith("repos/")]
        self.assertTrue(paths)
        self.assertEqual([p for p in paths if not p.startswith("repos/owner-x/tickets/")], [])

    def test_tracked_settings_name_the_private_repository_and_the_current_release(self):
        text = (REPO_ROOT / "tools" / "roadmap_settings.yaml").read_text(encoding="utf-8")
        settings = rm.parse_settings(text)
        # The name of the private repository is read here, never written: this file is shipped (audit R-912, I5).
        self.assertTrue(settings["tickets_repository"].endswith("-tickets"))
        # The release is read the same way, never named here: the settings of the public edition leave it empty.
        declared = [line.partition(":")[2].strip() for line in text.splitlines() if line.startswith("current_release:")]
        self.assertEqual([settings["current_release"]], declared)
        if not settings["tickets_repository"].startswith("example-owner/"):
            self.assertTrue(settings["current_release"])


class NewEntryTest(TicketsBase):
    def new(self, *extra):
        return self.run_cli("new-feature", "--title", "Readable result", "--theme", "outillage", *extra)

    def created(self):
        return self.load()["issues"][-1]

    def test_new_entry_arrives_in_backlog_without_release_or_rank(self):
        code, _, err = self.new("--kind", "atelier")
        self.assertEqual(code, 0, err)
        issue = self.created()
        self.assertEqual(self.item(issue["number"])["status"], "Backlog")
        self.assertIsNone(issue["milestone"])
        self.assertNotIn("rank", rm.parse_block(issue["body"]))

    def test_entry_carries_one_kind_label(self):
        for kind in ("produit", "atelier"):
            with self.subTest(kind=kind):
                code, _, err = self.new("--kind", kind)
                self.assertEqual(code, 0, err)
                labels = {l["name"] for l in self.created()["labels"]}
                self.assertEqual(labels & {"produit", "atelier"}, {kind})

    def test_entry_without_kind_is_refused(self):
        code, _, err = self.new()
        self.assertEqual(code, 2, err)
        self.assertIn("--kind", err)
        self.assertEqual(self.calls(writes_only=True), [])

    def test_new_numbers_start_after_the_highest_old_number(self):
        self.settings("tickets_repository: owner-x/repo-y", "first_key_number: 700")
        code, _, err = self.new("--kind", "atelier")
        self.assertEqual(code, 0, err)
        self.assertTrue(self.created()["title"].startswith("R-700 "), self.created()["title"])


class ClosingTest(TicketsBase):
    def test_closing_delivers_and_creates_no_sub_ticket(self):
        before = len(self.load()["issues"])
        code, _, err = self.run_cli("close-feature", "R-1")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.item()["status"], "Delivered")
        self.assertEqual(self.load()["issues"][0]["state"], "closed")
        self.assertEqual(len(self.load()["issues"]), before)

    def test_closing_a_feature_with_a_change_creates_no_sub_ticket(self):
        block = rm.parse_block(self.st["issues"][0]["body"])
        block.update(method="openspec", change="demo")
        self.st["issues"][0]["body"] = rm.marker("R-1") + "\n" + rm.render_block(block)
        self.save()
        tasks = self.root / "openspec" / "changes" / "demo" / "tasks.md"
        tasks.write_text(base.TASKS.replace("- [ ]", "- [x]"), encoding="utf-8")
        code, _, err = self.run_cli("close-feature", "R-1")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.load()["issues"]), 1)

    def test_dropped_ticket_is_abandoned_and_closed_as_not_planned(self):
        reason = self.root / "reason.txt"
        reason.write_text("No longer needed.\n", encoding="utf-8")
        code, _, err = self.run_cli("close-feature", "R-1", "--reason", "dropped", "--comment-file", str(reason))
        self.assertEqual(code, 0, err)
        self.assertEqual(self.item()["status"], "Dropped")
        self.assertEqual(self.load()["issues"][0]["state_reason"], "not_planned")


if __name__ == "__main__":
    unittest.main()
