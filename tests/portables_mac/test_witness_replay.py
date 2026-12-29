"""tools/portables_mac.sh (unit tests): the short witnesses write one line for the morning report, keep their duration and never touch the verdict."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import SCRIPT  # noqa: E402

PROOF = '''PM_JOB=$1; PM_DONNEES=$1/data; PM_INTERVALLE=1; PM_SOMMET_LU=abc; PM_L_VERDICT=vert
pm_variable_de_test() { return 1; }; pm_surveille() { local out=$1; shift; "$@" > "$out"; }; pm_etape_colima() { :; }
pm_etape_mecanique() { echo "preuve_mecanique : W1 : refusé : x"; echo "preuve_mecanique : W2 : tenu"; return 85; }
pm_witness_proof 2026-01-01T18:00:00; echo "rc=$? verdict=$PM_L_VERDICT duration=$PM_T_mecanique"'''


class WitnessProof(unittest.TestCase):
    def test_one_line_for_the_morning_report_and_the_verdict_unchanged(self):
        with tempfile.TemporaryDirectory() as job:
            result = subprocess.run(["bash", "-c", 'script=$1; shift; . "$script"; ' + PROOF, "bash", str(SCRIPT), job], capture_output=True, text=True, timeout=30)
            lines = (Path(job) / "witness-proof.tsv").read_text(encoding="utf-8").splitlines()
        self.assertRegex(result.stdout, r"(?m)^rc=0 verdict=vert duration=\d+$", result.stderr)
        self.assertEqual(lines[1].split("\t"), ["2026-01-01T18:00:00", "abc", "85", "W1 : refusé : x | W2 : tenu"])


class MaximumDuration(unittest.TestCase):
    def test_the_witnesses_have_a_maximum_duration_of_twice_the_measured_time(self):
        # R-20261224-38 point 2: twice the measured time; first measure of the short proof 70 s (preuve-lourde.tsv, pair mecanique, 2026-12-24T12:43:41)
        result = subprocess.run(["bash", "-c", '. "$1"; printf %s "$PM_PROOF_MAX_SECONDS"', "bash", str(SCRIPT)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.stdout, "140", result.stderr)


class VerdictFirstAndCap(unittest.TestCase):
    def bash(self, script, folder):
        return subprocess.run(["bash", "-c", 'script=$1; dir=$2; . "$script"; ' + script, "bash", str(SCRIPT), folder], capture_output=True, text=True, timeout=30)

    def test_completing_the_line_keeps_the_verdict_and_the_other_lines(self):
        old = "\t".join(["d0", "f0", "1", "s", "", "vert", "", "", "", "", "", "a=1"])
        new = "\t".join(["d1", "f1", "2", "s", "", "vert", "", "", "", "", "", "a=2"])
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "p.tsv").write_text(old + "\n" + new + "\n", encoding="utf-8")
            result = self.bash('pm_completer_lourde "$dir/p.tsv" d1 f9 9 a=2,mecanique=7', folder)
            lines = (Path(folder) / "p.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(lines[0], old)
        self.assertEqual(lines[1].split("\t")[1:6] + [lines[1].split("\t")[11]], ["f9", "9", "s", "", "vert", "a=2,mecanique=7"])

    def test_a_step_past_its_deadline_is_stopped_with_124(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.bash('PM_PROCHAINE=$(( $(date +%s) + 600 )); PM_ETAPE_ECHEANCE=$(( $(date +%s) + 1 )); pm_surveille "$dir/out" sleep 20; echo "rc=$?"', folder)
        self.assertIn("rc=124", result.stdout, result.stderr)


if __name__ == "__main__":
    unittest.main()
