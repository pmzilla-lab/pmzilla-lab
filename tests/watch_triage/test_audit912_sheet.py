"""Audit R-912, I-5: a title of an article is never a formula in the calibration sheet. Invented data, fake storage.

    bash tests/run_all.sh watch_triage
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "watch_triage"))
import test_watch_triage as base  # noqa: E402


class Sheet(base.Base):
    def test_no_cell_starts_a_formula(self):
        for number, start in enumerate("=+-@"):
            self.ajouter(f"f{number}.md", 4, titre=start + "1+1")
        self.exporter()
        with base.tri.CALIBRATION_FILE.open(encoding="utf-8-sig", newline="") as handle:
            cells = [cell for row in list(csv.reader(handle, delimiter=";"))[1:] for cell in row]
        self.assertTrue(cells)
        self.assertEqual([c for c in cells if c[:1] in ("=", "+", "-", "@")], [])


if __name__ == "__main__":
    unittest.main()
