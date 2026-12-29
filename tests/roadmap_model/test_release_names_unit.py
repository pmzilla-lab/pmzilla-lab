"""
Unit tests of the display number of the release milestones (author's decision of 23/12): found with or without it, never published.

    uv run --with pyyaml python -W ignore -m unittest tests/roadmap_model/test_release_names_unit.py

No network, no gh.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import roadmap_model as rm  # noqa: E402


class ReleaseNameTest(unittest.TestCase):
    def test_number_is_not_part_of_the_name(self):
        self.assertEqual([rm.release_name(t) for t in ("01 Golem", "Golem", "14 Ziz", None)], ["Golem", "Golem", "Ziz", None])
        self.assertFalse(rm.same_release(None, ""))

    def test_lookup_with_or_without_number(self):
        titles = rm.ByRelease({"01 Golem": 1, "02 Leviathan": 2})
        self.assertEqual((titles["Golem"], titles.get("02 Leviathan"), "Basilisk" in titles), (1, 2, False))
        self.assertIn("01 Golem", rm.ByRelease({"Golem": 1}))


class PublicTextTest(unittest.TestCase):
    def test_release_notes_of_a_numbered_milestone_hold_no_number(self):
        issue = {"number": 1, "title": "R-1 · A public thing", "body": "<!-- roadmap-id: R-1 -->", "state": "closed",
                 "reason": "completed", "labels": ["type:feature", "theme:tooling", "edition:public"], "parent": None,
                 "blocked_by": [], "status": None, "milestone": {"title": "01 Golem", "state": "open"}}
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "issues.json"
            source.write_text(json.dumps({"date": "2026-12-23", "issues": [issue], "milestones": {"01 Golem": "open"}}), encoding="utf-8")
            names = Path(folder) / "names.txt"
            names.write_text("Fictive Name\n", encoding="utf-8")
            done = subprocess.run([sys.executable, str(ROOT / "tools" / "roadmap.py"), "release-notes", "--milestone", "Golem",
                                   "--public", "--issues-json", str(source)], capture_output=True, text=True,
                                  env={**os.environ, "PMZILLA_LAB_SENSITIVE_NAMES": str(names)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("A public thing", done.stdout)
        self.assertNotIn("01", done.stdout)


if __name__ == "__main__":
    unittest.main()
