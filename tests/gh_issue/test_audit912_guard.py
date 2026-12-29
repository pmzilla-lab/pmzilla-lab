"""Audit R-912, s-I3 and C-I7: the ticket guard refuses a secret, and a ticket key whose project holds a digit.
Fake token, invented keys, no gh call.

    uv run --with pyyaml python -W ignore -m unittest tests/gh_issue/test_audit912_guard.py
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "secret_scan"))
import gh_issue  # noqa: E402
import valeurs as v  # noqa: E402


class TicketGuard(unittest.TestCase):
    def refused(self, text):
        with self.assertRaises(gh_issue.Stop) as stop:
            gh_issue.Guard([], []).scan({"body": text})
        self.assertEqual(stop.exception.code, 3)

    def test_a_secret_is_refused(self):
        self.refused("token " + v.jeton_github())

    def test_a_key_with_a_digit_in_the_project_is_refused(self):
        self.refused("see AB2-14")


if __name__ == "__main__":
    unittest.main()
