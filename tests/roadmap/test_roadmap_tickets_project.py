"""
Acceptance tests of the private ticket project, reader side (author's decision of 22/12, step 1), written before the code.

    uv run --with pyyaml python -W ignore -m unittest tests/roadmap/test_roadmap_tickets_project.py

The gh used here is a throwaway script written by the test. No network, no real command, no real token.
"""
import contextlib
import datetime
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import roadmap  # noqa: E402

FAKE_TOKEN = "ghp_FAKEfakeFAKEfake0123456789abcdefgh"
DAY = datetime.date(2026, 12, 23)


def feature(status):
    return {"open": True, "blockers": [], "block": {"method": "direct-prompt"}, "status": status}


class ProposableTest(unittest.TestCase):
    def test_only_the_to_do_status_is_proposed_by_next_and_batch(self):
        self.assertIsNotNone(roadmap.proposable(feature("To do"), DAY, {}))
        for status in ("Backlog", "Spec", "Code", "Review", roadmap.rm.WAITING, "Delivered", "Dropped", "Todo", "Ready"):
            with self.subTest(status=status):
                self.assertIsNone(roadmap.proposable(feature(status), DAY, {}))


class ReaderCallsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.log = self.tmp / "calls.log"
        self.gh = self.tmp / "gh"
        self.gh.write_text('#!/bin/sh\nfor a in "$@"; do printf "%%s\\n" "$a" >> "%s"; done\n'
                           'echo "GraphQL: token %s was refused" >&2\nexit 1\n' % (self.log, FAKE_TOKEN), encoding="utf-8")
        self.gh.chmod(0o755)
        p = mock.patch.dict(os.environ, {"PMZILLA_GH": str(self.gh), "GH_TOKEN": FAKE_TOKEN})
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.object(roadmap, "dossier_donnees", lambda: self.tmp)
        q.start()
        self.addCleanup(q.stop)

    def batch(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = roadmap.main(["batch", "--milestone", "Golem"])
        return code, out.getvalue() + err.getvalue()

    def test_reader_asks_the_private_ticket_repository(self):
        self.batch()
        asked = self.log.read_text(encoding="utf-8").splitlines()
        # Read from the settings, never written here: this file is shipped (audit R-912, I5).
        text = (HERE.parents[1] / "tools" / "roadmap_settings.yaml").read_text(encoding="utf-8")
        owner, name = roadmap.rm.parse_settings(text)["tickets_repository"].split("/")
        self.assertIn("owner=" + owner, asked)
        self.assertIn("name=" + name, asked)

    def test_reader_stops_at_the_first_refusal_and_never_shows_the_token(self):
        code, said = self.batch()
        self.assertNotEqual(code, 0)
        self.assertEqual(self.log.read_text(encoding="utf-8").splitlines().count("graphql"), 1)
        self.assertNotIn(FAKE_TOKEN, said)


if __name__ == "__main__":
    unittest.main()
