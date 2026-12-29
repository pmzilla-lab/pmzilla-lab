"""
The run before a push proves which search of suites the selection loaded, and says the drift of the specifications (author's decision 27/12,
point 1: no proof for the selection, no push; drift without proof: "APPEL NON PROUVÉ", never blocking).

Lines of tests/run_all.sh --avant-poussee, with workshop.version in the tree:

    run_all : recherche des suites : version <n>, commit <40 hex>, fichier <suite_search.py really loaded>
    run_all : dérive des specifications : version <n>, commit <40 hex> : écarts : <N>
    run_all : dérive des specifications : version <n>, commit <40 hex> : APPEL NON PROUVÉ : <reason>

The false root of aide_avant_poussee gets the REAL selector and a false installed version beside it; nothing real is called.
"""
import hashlib
import re
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_avant_poussee import RACINE_DEPOT, DepotFaux, suite_tracee  # noqa: E402

COMMIT = "0123456789abcdef0123456789abcdef01234567"
NUMBER = "31"
SEARCH_LINE = "run_all : recherche des suites : "
DRIFT_LINE = "run_all : dérive des specifications : "
NAMED_SEARCH = "return lab_paths.lab_folder(content) / VERSIONS_FOLDER / named.group(1) / \"tools\" / SEARCH_FILE"
# The false drift tool notes its arguments and its working folder beside itself, then gives the prepared answer.
TOOL = """import os, pathlib, sys
here = pathlib.Path(sys.argv[0]).resolve().parent
(here / "called").write_text(" ".join(sys.argv[1:]) + "|" + os.getcwd(), encoding="utf-8")
code, _, text = (here / "answer").read_text(encoding="utf-8").partition("\\n")
print(text)
sys.exit(int(code))
"""


class NamedVersionPush(DepotFaux):
    def setUp(self):
        super().setUp()
        self.version = self.base.resolve() / "workshop-versions" / COMMIT
        self.tools = self.version / "tools"
        self.tools.mkdir(parents=True)
        (self.version / "VERSION").write_text(NUMBER + "\n", encoding="utf-8")
        engine = (RACINE_DEPOT / "tools" / "suite_engine.sh").read_bytes()
        (self.tools / "suite_engine.sh").write_bytes(engine)
        self.search = self.tools / "suite_search.py"
        shutil.copy(RACINE_DEPOT / "tools" / "suite_search.py", self.search)
        self.drift(0, "spec_drift : aucun écart dans les parties lues")
        blob = hashlib.sha1(b"blob %d\0" % len(engine) + engine).hexdigest()
        self.git("checkout", "-q", "main")
        self.ecrire("workshop.version", COMMIT + "\n")
        self.ecrire("tests/laid_copies/laid_files.tsv", f"tools/suite_engine.sh\t{COMMIT}\t{blob}\n")
        self.ecrire("openspec/config.yaml", "schema: spec-driven\n")
        for name in ("select_suites.py", "lab_paths.py", "lab_paths.sh", "suite_search.py"):
            shutil.copy(RACINE_DEPOT / "tools" / name, self.racine / "tools" / name)
        self.valider("a tree that names a version of the workshop")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "-B", "feat/x")
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal) + "\n")
        self.valider("a product file")

    def drift(self, code, text):
        (self.tools / "spec_drift.py").write_text(TOOL, encoding="utf-8")
        (self.tools / "answer").write_text(f"{code}\n{text}", encoding="utf-8")

    def push_run(self):
        result = self.lancer("--avant-poussee", PMZILLA_LAB_WORKSPACE=None)
        return result, result.stdout + result.stderr

    def lines(self, output, prefix):
        return [line for line in output.splitlines() if line.startswith(prefix)]

    def assert_green(self, result, output):
        self.assertEqual(result.returncode, 0, output)
        self.assertEqual(self.releve()["verdict"], "vert", output)

    def assert_not_green(self, result, output):
        record = self.releve()
        self.assertNotEqual((record or {}).get("verdict"), "vert", output)
        self.assertNotEqual(result.returncode, 0, output)


class SelectionProof(NamedVersionPush):
    def test_the_run_names_the_search_it_loaded(self):
        loaded = self.base / "search_loaded"
        with open(self.search, "a", encoding="utf-8") as handle:
            handle.write(f"\nopen({str(loaded)!r}, 'a').write('loaded')\n")
        result, output = self.push_run()
        self.assert_green(result, output)
        self.assertTrue(loaded.exists(), "the search of the named version was not loaded\n" + output)
        self.assertEqual(self.lines(output, SEARCH_LINE),
                         [f"{SEARCH_LINE}version {NUMBER}, commit {COMMIT}, fichier {self.search}"], output)

    def test_a_selection_that_loads_the_neighbouring_copy_gives_no_green_record(self):
        selector = self.racine / "tools" / "select_suites.py"
        text = selector.read_text(encoding="utf-8")
        self.assertIn(NAMED_SEARCH, text)
        selector.write_text(text.replace(NAMED_SEARCH, "return here / SEARCH_FILE"), encoding="utf-8")
        self.valider("a selector that loads the neighbouring copy despite the named version")
        result, output = self.push_run()
        self.assert_not_green(result, output)
        for line in self.lines(output, SEARCH_LINE):
            self.assertNotIn(str(self.search), line, output)

    def test_a_named_version_without_its_search_gives_no_green_record(self):
        self.search.unlink()
        result, output = self.push_run()
        self.assert_not_green(result, output)


class DriftProof(NamedVersionPush):
    def drift_said(self, output):
        said = self.lines(output, DRIFT_LINE)
        self.assertEqual(len(said), 1, output)
        head = f"{DRIFT_LINE}version {NUMBER}, commit {COMMIT} : "
        self.assertTrue(said[0].startswith(head), said[0])
        return said[0][len(head):]

    def assert_not_proven(self):
        result, output = self.push_run()
        self.assert_green(result, output)
        self.assertRegex(self.drift_said(output), r"^APPEL NON PROUVÉ : \S")

    def test_drifts_counted_after_a_real_call_never_red(self):
        self.drift(1, "spec_drift : dérive : c : cap : « x »\nspec_drift : 2 écart(s)")
        result, output = self.push_run()
        self.assert_green(result, output)
        self.assertEqual(self.drift_said(output), "écarts : 2")
        self.assertEqual((self.tools / "called").read_text(encoding="utf-8"), f"check|{self.racine.resolve()}")

    def test_no_drift(self):
        result, output = self.push_run()
        self.assert_green(result, output)
        self.assertEqual(self.drift_said(output), "écarts : 0")
        self.assertTrue((self.tools / "called").exists(), output)

    def test_tool_absent_from_the_version(self):
        (self.tools / "spec_drift.py").unlink()
        self.assert_not_proven()

    def test_tool_that_cannot_compute(self):
        self.drift(3, "spec_drift : calcul impossible (openspec illisible)")
        self.assert_not_proven()

    def test_unreadable_answer(self):
        self.drift(0, "xyz")
        self.assert_not_proven()

    def test_a_red_run_stays_red_with_a_clean_drift(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, ok=False))
        self.valider("a red product suite")
        result, output = self.push_run()
        self.assert_not_green(result, output)
        self.assertEqual(self.drift_said(output), "écarts : 0")



if __name__ == "__main__":
    unittest.main()
