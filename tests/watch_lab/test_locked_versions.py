"""The locks of the watch tools hold no version with a known advisory (audit R-912, C5).

    uv run python -W ignore -m unittest discover -s tests/watch_lab -q -f
"""
import tomllib
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
# First fixed version of every advisory recorded for the package.
FLOORS = {"lxml-html-clean": (0, 4, 7), "soupsieve": (4, 0, 0)}


class LockedVersions(unittest.TestCase):
    def test_watch_locks_hold_fixed_versions(self):
        old = []
        for script in ("watch_lab.py", "watch_triage.py"):
            lock = tomllib.loads((TOOLS / (script + ".lock")).read_text(encoding="utf-8"))
            for package in lock["package"]:
                floor = FLOORS.get(package["name"])
                if floor and tuple(int(part) for part in package["version"].split(".")) < floor:
                    old.append(f"{script}: {package['name']} {package['version']}")
        self.assertEqual(old, [])


if __name__ == "__main__":
    unittest.main()
