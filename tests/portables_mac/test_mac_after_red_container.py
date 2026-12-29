"""R-901: a red container no longer cancels the Mac phase of the heavy proof, and the line lists the red names of both phases.
The real script, fake container, Mac, mechanical proof and Colima launchers, a throwaway repository, no real data.

    python3 -m unittest test_mac_after_red_container   (in tests/portables_mac)
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE  # noqa: E402
from test_lourde import MAC_VERT, AvecLourde  # noqa: E402

MAC_RED = ["TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : mac_only · durée totale 3,0 s"]


class MacPhaseAfterRedContainer(AvecLourde):
    def check_both_reds_are_listed(self, container_line, container_name):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": [container_line]}, {"code": 1, "lignes": [container_line]}])
        lab.doublure("mac", [{"code": 1, "lignes": MAC_RED}, {"code": 1, "lignes": MAC_RED}])
        code, output, _ = self.lancer()
        self.assertEqual(code, 0, output)
        self.assertGreaterEqual(lab.appels("mac"), 1, "the Mac phase did not run after the red container")
        row = lab.lignes_lourde()[-1]
        self.assertEqual((row[5], row[6], row[7]), ("rouge", "conteneur", container_name + ",mac_only"), row)

    def test_red_portable_phase_then_red_mac_phase(self):
        self.check_both_reds_are_listed("ci_passage : phase portable : rouge · 12 s : alpha", "alpha")

    def test_red_base_phase_then_red_mac_phase(self):
        self.check_both_reds_are_listed("ci_passage : phase base : rouge · 9 s : flow_store", "base")


class MacStepWithoutResult(AvecLourde):
    """A Mac step without a usable result never hides a red container."""

    def check_the_container_red_is_kept(self, mac_call, code_in_phrase):
        lab = self.lab
        red = ["ci_passage : phase portable : rouge · 12 s : alpha"]
        lab.doublure("conteneur", [{"code": 1, "lignes": red}, {"code": 1, "lignes": red}])
        lab.doublure("mac", [mac_call])
        code, output, _ = self.lancer()
        self.assertEqual(code, 0, output)
        self.assertEqual(lab.appels("mac"), 1)
        row = lab.lignes_lourde()[-1]
        self.assertEqual((row[5], row[6], row[7], row[8]), ("rouge", "conteneur", "alpha", ""), row)
        self.assertIn(PREFIXE + f"partie Mac non établie après un conteneur rouge (code {code_in_phrase})", output)

    def test_mac_step_refused(self):
        self.check_the_container_red_is_kept({"code": 7}, 7)

    def test_mac_step_without_its_total_line(self):
        self.check_the_container_red_is_kept({"code": 0, "lignes": ["no total here"]}, 0)

    def test_mac_step_red_with_no_readable_name(self):
        self.check_the_container_red_is_kept({"code": 1, "lignes": ["no readable name"]}, 1)


class SameSuiteAndTrain(AvecLourde):
    def test_same_suite_red_in_both_steps_is_listed_once_and_not_unstable(self):
        lab = self.lab
        lab.doublure("conteneur", [{"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : range_scan"]},
                                   {"code": 0, "lignes": ["ci_passage : phase portable : verte · 7 s"]}])
        mac_red = ["TOTAL : 6 tests dans 2 suites · 1 suite(s) en échec : range_scan · durée totale 3,0 s"]
        lab.doublure("mac", [{"code": 1, "lignes": mac_red}, {"code": 1, "lignes": mac_red}])
        code, output, _ = self.lancer()
        self.assertEqual(code, 0, output)
        row = lab.lignes_lourde()[-1]
        self.assertEqual((row[5], row[6], row[7], row[8]), ("rouge", "conteneur", "range_scan", ""), row)

    def test_train_during_the_mac_step_after_a_red_container(self):
        lab = self.lab
        red = {"code": 1, "lignes": ["ci_passage : phase portable : rouge · 12 s : alpha"]}
        lab.doublure("conteneur", [red, red, red, red])
        lab._ecrire_script("lecteur", 'd="$(dirname "$0")"\nif [ -f "$d/train.on" ]; then rm -f "$d/train.on"; exit 4; fi\nexit 0\n')
        lab._ecrire_script("mac", f'''d="$(dirname "$0")"
n=$(cat "$d/mac.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/mac.n"
if [ "$n" -eq 1 ]; then
  : > "$d/train.on"
  trap ': > "$d/mac.stopped"; kill $(jobs -p) 2>/dev/null; exit 143' TERM
  sleep 30 &
  wait
fi
printf '%s\\n' '{MAC_VERT[0]}'
exit 0
''')
        code, output, _ = self.lancer()
        self.assertEqual(code, 0, output)
        self.assertTrue((lab.faux / "mac.stopped").exists(), "the Mac command was not stopped by the train")
        self.assertEqual(lab.appels("mac"), 2, "the attempt did not restart")
        self.assertEqual(lab.appels("conteneur"), 4)
        rows = lab.lignes_lourde()
        self.assertEqual(len(rows), 1, rows)
        self.assertEqual((rows[0][5], rows[0][6], rows[0][7]), ("rouge", "conteneur", "alpha"), rows)


if __name__ == "__main__":
    unittest.main()
