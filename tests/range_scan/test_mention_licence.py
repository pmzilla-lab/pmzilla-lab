"""
Acceptance test: tools/range_scan.py shares the one tolerance of the identifier scan for the copyright sentence of the
public edition (author's decision of 26/12): that exact sentence, last line of the root README.md at the commit read,
for the "identifier" kind only. The sentence is composed in two halves so that this tracked file never holds the
identifier. Throwaway repositories and fictive lists (tests/range_scan/test_range_scan.py).

    uv run python -W ignore -m unittest discover -s tests/range_scan -p "test_mention_licence.py" -q
"""
import ast
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_range_scan import OUTILS, Depot, jeton, range_scan  # noqa: E402

ID = "edo" "nis"
PHRASE = ("© 2026 " + ID + ". All rights reserved. You may read this code; any other use requires written permission. "
          "Third-party components keep their own licenses.")
BEFORE = "# Title\n\ntext\n\n"          # the sentence is then line 5
SYSTEM_PYTHON = "/usr/bin/python3"


class Copyright(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.depot = Depot(Path(temp.name).resolve())
        (self.depot.contenu / ".pmzilla" / "identifiants.txt").write_text(ID + "\n", encoding="utf-8")

    def findings(self, branches=()):
        report = self.depot.rapport(branches=list(branches))
        self.assertIsNone(report.error)
        self.assertEqual(report.exit, 1 if report.findings else 0)
        return report.findings

    def on_lines(self, branches=()):
        return [(f["kind"], f["file"], f["line"]) for f in self.findings(branches)]

    def test_exact_sentence_as_last_line_of_the_root_readme_is_admitted(self):
        for end in ("\n", ""):
            with self.subTest(final_newline=end):
                self.depot.commit({"README.md": BEFORE + PHRASE + end})
                self.assertEqual(self.findings(), [])

    def test_admitted_by_the_command_itself(self):
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"})
        code, output, _ = self.depot.lancer("feat/x")
        self.assertEqual(code, 0, output)

    def test_modified_sentence_is_refused(self):
        variants = {"word changed": PHRASE.replace("may read", "may copy"), "text before": "Note: " + PHRASE,
                    "text after": PHRASE + " Contact us.", "trailing space": PHRASE + " ",
                    "other year": PHRASE.replace("2026", "2027"), "other case": PHRASE.replace(ID, ID.upper()),
                    "final dot removed": PHRASE[:-1]}
        for number, (name, line) in enumerate(variants.items()):
            with self.subTest(name):
                self.depot.git("checkout", "-q", "-B", f"feat/v{number}", "origin/main")
                self.depot.commit({"README.md": BEFORE + line + "\n"})
                report = self.depot.rapport(tip=f"feat/v{number}")
                self.assertEqual([(f["kind"], f["file"], f["line"]) for f in report.findings],
                                 [("identifier", "README.md", 5)])

    def test_sentence_on_another_line_is_refused(self):
        self.depot.commit({"README.md": "# Title\n\n" + PHRASE + "\n\nmore text\n"})
        self.assertEqual(self.on_lines(), [("identifier", "README.md", 3)])

    def test_a_second_copy_is_refused(self):
        self.depot.commit({"README.md": PHRASE + "\n\ntext\n\n" + PHRASE + "\n"})
        self.assertEqual(self.on_lines(), [("identifier", "README.md", 1)])

    def test_sentence_in_another_file_is_refused(self):
        for number, name in enumerate(("docs/README.md", "NOTICE.md", "readme.md.txt")):
            with self.subTest(name):
                self.depot.git("checkout", "-q", "-B", f"feat/f{number}", "origin/main")
                self.depot.commit({name: BEFORE + PHRASE + "\n"})
                report = self.depot.rapport(tip=f"feat/f{number}")
                self.assertEqual([(f["kind"], f["file"], f["line"]) for f in report.findings], [("identifier", name, 5)])

    def test_earlier_commit_where_it_was_not_last_is_refused(self):
        first = self.depot.commit({"README.md": BEFORE + PHRASE + "\nafter\n"})
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"})      # the tip is clean, the commit that leaves is not
        self.assertEqual([(f["kind"], f["commit"], f["line"]) for f in self.findings()], [("identifier", first, 5)])

    def test_last_at_the_commit_read_is_enough(self):
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"})
        self.depot.commit({"README.md": BEFORE + PHRASE + "\nafter\n"})   # adds no line holding the identifier
        self.assertEqual(self.findings(), [])

    def test_commit_message_is_refused(self):
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"}, message=PHRASE)
        self.assertEqual([(f["kind"], f["where"]) for f in self.findings()], [("identifier", "message")])

    def test_branch_name_is_refused(self):
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"})
        self.assertEqual([(f["kind"], f["where"]) for f in self.findings(branches=[PHRASE])], [("identifier", "branch")])

    def test_path_is_refused(self):
        self.depot.commit({PHRASE: "nothing\n"})
        self.assertEqual([(f["kind"], f["where"]) for f in self.findings()], [("identifier", "path")])

    def test_a_sensitive_name_on_the_tolerated_line_is_still_found(self):
        self.depot.noms.write_text("Third-party\n", encoding="utf-8")   # fictive name that the sentence holds
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"})
        self.assertEqual(self.on_lines(), [("name", "README.md", 5)])

    def test_a_secret_on_the_tolerated_line_is_still_found(self):
        line = PHRASE + " " + jeton()      # the sentence cannot hold a secret: the shared constant is widened for this test
        with mock.patch.object(range_scan.identifiants_personnels, "COPYRIGHT_SENTENCE", line):
            self.depot.commit({"README.md": BEFORE + line + "\n"})
            self.assertEqual(self.on_lines(), [("secret", "README.md", 5)])

    def test_the_tolerance_is_the_shared_one(self):
        self.depot.commit({"README.md": BEFORE + PHRASE + "\n"})
        with mock.patch.object(range_scan.identifiants_personnels, "tolerated_line", return_value=None):
            self.assertEqual(self.on_lines(), [("identifier", "README.md", 5)])


class OneCopyAndPython39(unittest.TestCase):
    def test_the_sentence_is_written_in_one_tool_only(self):
        holders = sorted(p.name for p in OUTILS.glob("*.py") if "All rights reserved. You may read" in p.read_text(encoding="utf-8"))
        self.assertEqual(holders, ["identifiants_personnels.py"])

    def test_the_shared_module_parses_with_the_3_9_grammar(self):
        ast.parse((OUTILS / "identifiants_personnels.py").read_text(encoding="utf-8"), feature_version=(3, 9))

    def test_import_under_the_system_python_3_9(self):
        if not Path(SYSTEM_PYTHON).is_file():
            self.skipTest("no system python")
        version = subprocess.run([SYSTEM_PYTHON, "-c", "import sys; print(sys.version_info[:2] == (3, 9))"],
                                 capture_output=True, text=True).stdout.strip()
        if version != "True":
            self.skipTest("the system python is not 3.9 (the launchd job of the Mac is)")
        script = (f"import sys; sys.path.insert(0, {str(OUTILS)!r}); import range_scan; "
                  "e = range_scan.ERREUR_IMPORT; assert e is None, type(e).__name__; "
                  "assert range_scan.identifiants_personnels.tolerated_line('README.md', ['x']) is None")
        done = subprocess.run([SYSTEM_PYTHON, "-B", "-I", "-c", script], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
