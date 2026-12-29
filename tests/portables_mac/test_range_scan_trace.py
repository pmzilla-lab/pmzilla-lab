"""Unit tests of what the pass keeps of a replayed range scan (range-scan.tsv), and of the green-suites column with a combined red."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import appeler  # noqa: E402

REPLAY = 'LAB_DATA_FOLDER=$1; PM_CODE=$1; PM_ESPACE=$2; PM_JOB=$1/job; LAB_CONTENT_ROOT=$2; pm_range_scan; pm_range_scan'
STAND_IN = "import sys\nprint('range_scan : finding in file 1')\nsys.exit(1)\n"


class RangeScanTrace(unittest.TestCase):
    def replay(self, tip=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        (base / "tools").mkdir()
        (base / "tools" / "range_scan.py").write_text(STAND_IN, encoding="utf-8")
        repo = base / "repo"
        repo.mkdir()

        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo, check=True,
                                  capture_output=True, text=True).stdout.strip()

        git("init", "-q", "-b", "main")
        git("commit", "-q", "--allow-empty", "-m", "one")
        first = git("rev-parse", "HEAD")
        tip = tip or first
        pending = base / "ci" / "range_scan-pending.tsv"
        pending.parent.mkdir()
        pending.write_text(f"{first}\t{tip}\tfeat/x\n", encoding="utf-8")
        done = appeler(REPLAY, base, repo)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(pending.exists())
        return tip, (base / "job" / "range-scan.tsv").read_text(encoding="utf-8").splitlines()

    def test_a_finding_is_kept_after_a_second_pass(self):
        tip, lines = self.replay()
        self.assertEqual([line.split("\t")[1:] for line in lines[1:]], [[tip, "1", "range_scan : finding in file 1"]])

    def test_a_missing_tip_is_recorded_once_and_dropped(self):
        tip, lines = self.replay("0" * 40)
        self.assertEqual([line.split("\t")[1:3] for line in lines[1:]], [[tip, "introuvable"]])


class GreenSuitesColumn(unittest.TestCase):
    def test_a_red_base_or_e2e_phase_empties_the_column_even_with_other_reds(self):
        for reds in ("base,e2e", "alpha,base"):
            done = appeler('PM_DONNEES=$1; PM_L_VERDICT=rouge; PM_L_ETAPE=conteneur; PM_L_INSTABLES=; PM_L_ROUGES=$2; '
                           'echo "suites vertes : gamma" > "$1/sortie-conteneur.txt"; echo "suites vertes : delta" > "$1/sortie-mac.txt"; pm_vertes_poser; echo "[$PM_L_VERTES]"',
                           self.folder(), reds)
            self.assertEqual(done.stdout.strip(), "[]", reds)

    def folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)


if __name__ == "__main__":
    unittest.main()
