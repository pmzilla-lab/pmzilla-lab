"""The shipped install guide never hands a Keychain secret to unpinned packages (audit R-912, F2).

    uv run python -W ignore -m unittest discover -s tests/secret_scan -q -f
"""
import unittest
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[2] / "docs" / "pmzilla" / "installation.md"


class NoSecretForUnpinnedPackages(unittest.TestCase):
    def test_no_command_reads_the_keychain_for_a_uv_run_with_unpinned_packages(self):
        bad = [number for number, line in enumerate(GUIDE.read_text(encoding="utf-8").splitlines(), 1)
               if "find-generic-password" in line and "uv run" in line and "--with" in line]
        self.assertEqual(bad, [], "lines of installation.md that give a Keychain secret to unpinned packages")


if __name__ == "__main__":
    unittest.main()
