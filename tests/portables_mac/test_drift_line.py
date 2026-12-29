"""Drift check of the workshop, said by the pass above its verdict, never red (author's decision 27/12 05:13, points 1 and 4).

The pass calls `spec_drift.py check` of the version that workshop.version of the main checkout names (lab folder, workshop-versions/), on a tree
that holds openspec/. Journal line before "preuve lourde <verdict>": "écarts : N" or "NON CALCULÉ : <reason>". A checkout with neither openspec/
nor workshop.version is not a tree to check (the other tests of this suite).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import PREFIXE, Laboratoire, sans_horodatage  # noqa: E402
from test_lourde import MAC_VERT, VERT  # noqa: E402

VERSION = "a" * 40
TOOL = '''import pathlib, sys
here = pathlib.Path(__file__).resolve().parent
(here / "called").write_text(" ".join(sys.argv[1:]) + "|" + str(pathlib.Path("openspec").is_dir()))
code, _, text = (here / "answer").read_text(encoding="utf-8").partition("\\n")
print(text)
sys.exit(int(code))
'''


class DriftLine(unittest.TestCase):
    def setUp(self):
        self.lab = Laboratoire(self)
        self.lab.doublure("conteneur", [{"code": 0, "lignes": VERT}])
        self.lab.doublure("mac", [{"code": 0, "lignes": MAC_VERT}])
        (self.lab.espace / "openspec").mkdir()
        (self.lab.espace / "openspec" / "config.yaml").write_text("schema: spec-driven\n", encoding="utf-8")
        (self.lab.espace / "workshop.version").write_text(VERSION + "\n", encoding="utf-8")
        self.commit()
        self.tools = self.lab.lab / "workshop-versions" / VERSION / "tools"

    def commit(self):
        self.lab.git("add", "-A")
        self.lab.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "drift")

    def tool(self, code, text):
        self.tools.mkdir(parents=True, exist_ok=True)
        (self.tools / "spec_drift.py").write_text(TOOL, encoding="utf-8")
        (self.tools / "answer").write_text(f"{code}\n{text}", encoding="utf-8")

    def run_pass(self):
        code, out, err = self.lab.lancer()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.lab.lignes_lourde()[-1][5], "vert", out)   # the check never turns the verdict red
        self.assertNotIn("aucun écart", out)
        lines = sans_horodatage(out).splitlines()
        verdict = [i for i, line in enumerate(lines) if line.startswith(PREFIXE + "preuve lourde ")]
        self.assertTrue(verdict, out)
        drift = {i: line[len(PREFIXE):] for i, line in enumerate(lines) if line.startswith((PREFIXE + "écarts : ", PREFIXE + "NON CALCULÉ : "))}
        for i in drift:
            self.assertLess(i, verdict[0], out)
        return list(drift.values())

    def assert_not_computed(self):
        drift = self.run_pass()
        self.assertEqual(len(drift), 1, drift)
        self.assertRegex(drift[0], r"^NON CALCULÉ : \S")

    def test_drifts_counted_above_the_verdict_after_a_real_call(self):
        self.tool(1, "spec_drift : dérive : c : cap : « x »\nspec_drift : 2 écart(s)")
        self.assertEqual(self.run_pass(), ["écarts : 2"])
        self.assertEqual((self.tools / "called").read_text(), "check|True")

    def test_clean_computation_is_called_and_never_not_computed(self):
        self.tool(0, "spec_drift : aucun écart dans les parties lues")
        drift = self.run_pass()
        self.assertTrue((self.tools / "called").exists(), "the drift tool was not called")
        self.assertLessEqual(set(drift), {"écarts : 0"})

    def test_version_folder_absent(self):
        self.assert_not_computed()

    def test_tool_absent_from_the_version(self):
        self.tools.mkdir(parents=True)
        self.assert_not_computed()

    def test_workshop_version_absent(self):
        (self.lab.espace / "workshop.version").unlink()
        self.commit()
        self.assert_not_computed()

    def test_code_3(self):
        self.tool(3, "spec_drift : calcul impossible (openspec illisible)")
        self.assert_not_computed()

    def test_unreadable_output_with_code_0(self):
        self.tool(0, "xyz")
        self.assert_not_computed()

    def test_unreadable_output_with_code_1(self):
        self.tool(1, "Traceback (most recent call last):")
        self.assert_not_computed()


if __name__ == "__main__":
    unittest.main()
