"""
Acceptance tests of the review of the private ticket project tool, reader side (blockers 2 and 7).

    uv run --with pyyaml python -W ignore -m unittest tests/roadmap/test_roadmap_tickets_review.py

No network, no real command, no real token.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_roadmap_github as base  # noqa: E402
import test_roadmap_tickets_project as tickets  # noqa: E402

roadmap = base.roadmap


class BlockedToDoIsNotReadyTest(base.Base):
    """2. A ticket to do with an open or abandoned blocker is not counted ready; status says what it waits for."""

    def assert_one_ready(self, blocker):
        free = base.feature(2)
        blocked = base.feature(3, blocked_by=[101])
        self.depot(blocker, free, blocked)
        code, out, err = self.lance("status")
        self.assertEqual(code, 0, out + err)
        ready_count = [l for l in out.splitlines() if "par état" in l][0]
        self.assertRegex(ready_count, r"\bready %d\b" % self.expected_ready)
        self.assertIn("R-3 | Travail | attend R-1", out)
        code, out, _ = self.lance("reminder")
        self.assertTrue(out.startswith("roadmap: %d ready," % self.expected_ready), out)

    def test_open_blocker(self):
        self.expected_ready = 1      # R-2 only; the blocker is in Backlog
        self.assert_one_ready(base.feature(1, status="Backlog"))

    def test_abandoned_blocker(self):
        self.expected_ready = 1
        blocker = base.feature(1, state="CLOSED", status=roadmap.rm.DROPPED)
        blocker["stateReason"] = "NOT_PLANNED"
        self.assert_one_ready(blocker)


class TokenMaskedBeforeTheCutTest(unittest.TestCase):
    """7. The GraphQL message is masked before it is cut."""

    setUp = tickets.ReaderCallsTest.setUp      # setup and helper only: the tests of that class run from their own file
    batch = tickets.ReaderCallsTest.batch

    def answer(self, token):
        pad = "x" * (190 - len("GraphQL: "))      # the token starts ten characters before the cut at 200
        self.gh.write_text("#!/bin/sh\necho 'GraphQL: %s%s' >&2\nexit 1\n" % (pad, token), encoding="utf-8")
        p = mock.patch.object(roadmap.identifiants_personnels, "identifiants", lambda racine: ())      # never the real list
        p.start()
        self.addCleanup(p.stop)
        with mock.patch.dict(os.environ, {"GH_TOKEN": token}):
            code, said = self.batch()
        self.assertNotEqual(code, 0)
        self.assertIn("GitHub refused", said)
        return said

    def test_no_fragment_of_a_known_token_shape(self):
        self.assertNotIn("ghp_", self.answer(tickets.FAKE_TOKEN))

    def test_no_fragment_of_another_token_value(self):
        self.assertNotIn("zzCustom", self.answer("zzCustomSecretValue0123456789abcdef"))


if __name__ == "__main__":
    unittest.main()
