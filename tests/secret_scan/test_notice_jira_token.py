"""The shipped install guide never puts the Jira token in the arguments of a process (audit R-912, F1).

    uv run python -W ignore -m unittest discover -s tests/secret_scan -q -f
"""
import unittest
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[2] / "docs" / "pmzilla" / "installation.md"


class JiraTokenNotInArguments(unittest.TestCase):
    def test_no_keychain_write_takes_its_value_from_a_command_substitution(self):
        bad = [number for number, line in enumerate(GUIDE.read_text(encoding="utf-8").splitlines(), 1)
               if "add-generic-password" in line and "$(pbpaste" in line]
        self.assertEqual(bad, [], "lines of installation.md that pass the token as a process argument")


if __name__ == "__main__":
    unittest.main()
