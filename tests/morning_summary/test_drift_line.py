"""Drift line of the pass, read back at the head of the morning report, never red (author's decision 27/12 05:13, points 1 and 4).

The report launches no tool (test_secret_et_racines admits osascript and git only): it reads the journal of the pass, HOME/Library/Logs/pmzilla-portables-mac.log
(StandardOutPath of the launchd job), where the line "écarts : N" or "NON CALCULÉ : <reason>" stands just above "preuve lourde <verdict>". Line or verdict
absent, unreadable or of another night: "NON CALCULÉ : <reason>". A content root with neither openspec/ nor workshop.version is not a tree to check.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Labo, JOUR, HIER  # noqa: E402

VERSION = "a" * 40
TOOL = '''import pathlib
(pathlib.Path(__file__).resolve().parent / "called").write_text("x")
print("spec_drift : aucun écart dans les parties lues")
'''


def said(day, text, hour="01:40:00"):
    return f"{day}T{hour} portables_mac : {text}"


def verdict(day, hour="01:40:00"):
    return said(day, "preuve lourde vert : aucune · aucune", hour)


class DriftLine(Labo):
    def setUp(self):
        super().setUp()
        (self.racine / "openspec").mkdir()
        (self.racine / "workshop.version").write_text(VERSION + "\n", encoding="utf-8")
        # an installed tool that would answer "clean": the report must not launch it
        self.tools = self.tmp / "workshop-versions" / VERSION / "tools"
        self.tools.mkdir(parents=True)
        (self.tools / "spec_drift.py").write_text(TOOL, encoding="utf-8")
        self.home = self.tmp / "home"
        self.log = self.home / "Library" / "Logs" / "pmzilla-portables-mac.log"
        self.log.parent.mkdir(parents=True)

    def journal(self, *lines):
        self.log.write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    def lines(self):
        code, out, _ = self.lancer(HOME=str(self.home))
        self.assertEqual(code, 0, out)   # never red
        self.assertNotIn("aucun écart", out)
        self.assertFalse((self.tools / "called").exists(), "the report launched the drift tool")
        return out.splitlines()

    def assert_not_computed(self):
        lines = self.lines()
        self.assertRegex(lines[1], r"^NON CALCULÉ : \S")
        self.assertFalse([line for line in lines if line.startswith("écarts :")], lines)

    def test_count_of_the_night_pass_at_the_head(self):
        self.journal(said(HIER, "écarts : 7"), verdict(HIER), said(JOUR, "écarts : 2"), verdict(JOUR))
        self.assertEqual(self.lines()[1], "écarts : 2")

    def test_zero_computed_by_the_night_pass_is_not_said_not_computed(self):
        self.journal(said(JOUR, "écarts : 0"), verdict(JOUR))
        lines = self.lines()
        self.assertFalse([line for line in lines if line.startswith("NON CALCULÉ")], lines)
        self.assertLessEqual({line for line in lines if line.startswith("écarts :")}, {"écarts : 0"})

    def test_reason_of_the_night_pass_at_the_head(self):
        reason = "NON CALCULÉ : contrôle sans résultat lisible (code 3)"
        self.journal(said(JOUR, reason), verdict(JOUR))
        self.assertEqual(self.lines()[1], reason)

    def test_journal_absent(self):
        self.assert_not_computed()

    def test_journal_unreadable(self):
        self.log.mkdir()
        self.assert_not_computed()

    def test_verdict_absent(self):
        self.journal(said(JOUR, "écarts : 0"))
        self.assert_not_computed()

    def test_line_absent_above_the_night_verdict(self):
        self.journal(said(HIER, "écarts : 0"), verdict(HIER), verdict(JOUR))
        self.assert_not_computed()

    def test_line_and_verdict_of_another_night(self):
        self.journal(said(HIER, "écarts : 0"), verdict(HIER))
        self.assert_not_computed()

    def test_line_unreadable(self):
        self.journal(said(JOUR, "écarts : beaucoup"), verdict(JOUR))
        self.assert_not_computed()


if __name__ == "__main__":
    unittest.main()
