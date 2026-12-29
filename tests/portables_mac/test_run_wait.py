"""The pass waits for a `run_all` or a `dbtest` of the lab to end before it starts (R-20261222-181): unit tests of pm_run_busy through the real script."""
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, Laboratoire, sans_horodatage  # noqa: E402

WAIT_LINE = PREFIXE + "attente : run_all ou dbtest en cours"


class RunWait(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)

    def start_run(self, folder, script, seconds, absolute=False):
        """A fake launcher alive for `seconds`, started like a real one (`bash <script>` from the root of its tree)."""
        path = folder / script
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"sleep {seconds}\ntrue\n", encoding="utf-8")
        process = subprocess.Popen(["bash", str(path) if absolute else script], cwd=folder)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        threading.Thread(target=process.wait, daemon=True).start()
        return process

    def assert_waits_then_passes(self, folder, script, absolute=False):
        start = time.time()
        self.start_run(folder, script, 4, absolute)
        code, output, _ = self.lab.rejouer()
        self.assertEqual(code, 0, output)
        self.assertEqual(sans_horodatage(output).splitlines().count(WAIT_LINE), 1, output)
        self.assertGreaterEqual((self.lab.faux / "lanceur.n").stat().st_mtime - start, 3.0, "the pass started before the run ended")
        self.assertEqual(self.lab.lignes_resultats()[-1][4], "vert")

    def test_waits_for_a_run_of_the_workspace_then_passes(self):
        self.assert_waits_then_passes(self.lab.espace, "tests/run_all.sh")

    def test_waits_for_a_dbtest_of_a_worktree_then_passes(self):
        self.assert_waits_then_passes(self.lab.lab / "worktrees" / "wt-a", "tools/dbtest.sh")

    def test_waits_for_a_run_named_by_its_absolute_path(self):
        self.assert_waits_then_passes(self.lab.espace, "tools/dbtest.sh", absolute=True)

    def test_ceiling_gives_an_impossible_line_at_the_wait_step(self):
        self.start_run(self.lab.espace, "tests/run_all.sh", 60)
        code, output, _ = self.lab.rejouer(PORTABLES_MAC_PLAFOND="2")
        self.assertEqual(code, 0, output)
        self.assertEqual(self.lab.appels("lanceur"), 0)
        line = self.lab.lignes_resultats()[-1]
        self.assertEqual((line[4], line[5]), ("impossible", "attente"))

    def test_a_run_outside_the_lab_does_not_block(self):
        self.start_run(self.lab.base / "elsewhere", "tests/run_all.sh", 30)
        code, output, _ = self.lab.rejouer()
        self.assertEqual(code, 0, output)
        self.assertNotIn(WAIT_LINE, sans_horodatage(output))
        self.assertEqual(self.lab.lignes_resultats()[-1][4], "vert")

    def test_an_unreadable_process_table_is_a_doubt(self):
        self.lab._ecrire_script("bin/ps", "exit 1\n")
        code, output, _ = self.lab.rejouer(PORTABLES_MAC_PLAFOND="2")
        self.assertEqual(code, 0, output)
        self.assertEqual(self.lab.appels("lanceur"), 0)


if __name__ == "__main__":
    unittest.main()
