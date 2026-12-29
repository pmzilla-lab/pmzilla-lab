"""Unit tests of the replay, in the pass, of the ranges the run before a push stopped (tools/portables_mac.sh): a stand-in for tools/range_scan.py."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import appeler  # noqa: E402

REPLAY = 'LAB_DATA_FOLDER=$1; PM_CODE=$1; PM_ESPACE=$2; PM_JOB=$1/job; LAB_CONTENT_ROOT=$2; pm_range_scan'
STAND_IN = """import subprocess, sys
repo = sys.argv[sys.argv.index('--repo') + 1]
start = subprocess.run(['git', '-C', repo, 'rev-parse', 'origin/main'], capture_output=True, text=True).stdout.strip()
print('start=' + start, *sys.argv[1:4])
sys.exit(%d)
"""


class RangeScanReplay(unittest.TestCase):
    def replay(self, code):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        (base / "tools").mkdir()
        (base / "tools" / "range_scan.py").write_text(STAND_IN % code, encoding="utf-8")
        repo = base / "repo"
        repo.mkdir()

        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo, check=True,
                                  capture_output=True, text=True).stdout.strip()

        git("init", "-q", "-b", "main")
        git("commit", "-q", "--allow-empty", "-m", "one")
        first = git("rev-parse", "HEAD")
        git("commit", "-q", "--allow-empty", "-m", "two")
        tip = git("rev-parse", "HEAD")
        pending = base / "ci" / "range_scan-pending.tsv"
        pending.parent.mkdir()
        line = f"{first}\t{tip}\tfeat/x\n"
        pending.write_text(line, encoding="utf-8")
        done = appeler(REPLAY, base, repo)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(f"start={first} {tip} --branch feat/x", done.stdout)
        return done.stdout, line, pending.read_text(encoding="utf-8") if pending.exists() else ""

    def test_a_played_range_leaves_the_list(self):
        for code, said in ((0, "rien trouvé"), (1, "TROUVAILLE")):
            output, _, left = self.replay(code)
            self.assertIn(said, output)
            self.assertEqual(left, "")

    def test_a_failed_scan_is_kept_for_the_next_pass(self):
        output, line, left = self.replay(3)
        self.assertIn("gardé pour la passe suivante", output)
        self.assertEqual(left, line)


if __name__ == "__main__":
    unittest.main()
