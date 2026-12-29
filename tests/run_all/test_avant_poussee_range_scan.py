"""Unit tests of the range scan in the run before a push (tests/run_all.sh): a stand-in for tools/range_scan.py in the fake root."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_avant_poussee import DepotFaux, LIGNE_RELEVE_ROUGE, LIGNE_RELEVE_VERT  # noqa: E402


class RangeScan(DepotFaux):
    def install_scan(self, code):
        self.ecrire("tools/range_scan.py", f"import sys\nprint('range_scan : ' + ' '.join(sys.argv[1:2]))\nsys.exit({code})\n")
        self.valider("scan")

    def test_clean_range_keeps_the_run_green(self):
        self.install_scan(0)
        done = self.lancer("--avant-poussee")
        self.assertIn("range_scan : HEAD", done.stdout)
        self.assertRegex(done.stdout, LIGNE_RELEVE_VERT)

    def test_a_finding_makes_the_run_red(self):
        self.install_scan(1)
        done = self.lancer("--avant-poussee")
        self.assertRegex(done.stdout, LIGNE_RELEVE_ROUGE)
        self.assertNotEqual(done.returncode, 0)

    def test_a_scan_over_the_limit_is_stopped_without_red_and_left_to_the_pass(self):
        launcher = self.racine / "tests" / "run_all.sh"
        text = launcher.read_text(encoding="utf-8")
        self.assertIn("SCAN_LIMIT_S=10\n", text)
        launcher.write_text(text.replace("SCAN_LIMIT_S=10\n", "SCAN_LIMIT_S=1\n"), encoding="utf-8")
        self.ecrire("tools/range_scan.py", "import time\ntime.sleep(60)\nraise SystemExit(1)\n")
        self.valider("slow scan")
        done = self.lancer("--avant-poussee")
        self.assertIn("range_scan arrêté au-delà de 1 s : sans rouge, la passe le joue", done.stdout)
        self.assertRegex(done.stdout, LIGNE_RELEVE_VERT)
        pending = (self.donnees / "ci" / "range_scan-pending.tsv").read_text(encoding="utf-8").split()
        self.assertEqual(pending, [self.git("rev-parse", "origin/main"), self.git("rev-parse", "HEAD"), "feat/x"])

    def test_a_range_that_cannot_be_noted_for_the_pass_makes_the_run_red(self):
        launcher = self.racine / "tests" / "run_all.sh"
        launcher.write_text(launcher.read_text(encoding="utf-8").replace("SCAN_LIMIT_S=10\n", "SCAN_LIMIT_S=1\n"), encoding="utf-8")
        self.ecrire("tools/range_scan.py", "import time\ntime.sleep(60)\n")
        self.valider("slow scan")
        (self.donnees / "ci" / "range_scan-pending.tsv").mkdir(parents=True)   # the note alone cannot be written
        done = self.lancer("--avant-poussee")
        self.assertIn("range_scan arrêté au-delà de 1 s et plage impossible à noter pour la passe", done.stdout)
        self.assertRegex(done.stdout, LIGNE_RELEVE_ROUGE)
        self.assertNotEqual(done.returncode, 0)


if __name__ == "__main__":
    unittest.main()
