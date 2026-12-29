"""
The simple launcher of tests/run_all.sh: no engine beside, no workshop.version, no RUN_ALL_MOTEUR (change test-strategy-workshop-launcher, design D6, step 3a).

    python3 -m unittest discover -s tests/simple_launcher -v

Standard library only. The launcher is always copied into a false root; no container, no network, no database: the rule of tools/db.py is played by a false uv.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RUN_ALL = REPO / "tests" / "run_all.sh"
SIMPLE_LINE = "run_all : lanceur simple, une suite à la fois (ni relevé ni empreinte)"
NO_ENGINE = "run_all : moteur introuvable ou illisible (suite_engine.sh)"
OTHER_DATABASE = "run_all : base visée autre que la base de test, lancement refusé (garde des données réelles)"
WITNESS = """import os, unittest
class T(unittest.TestCase):
    def test_a(self):
        with open(os.environ["WITNESS"], "a") as f:
            f.write("%s %s\\n" % (__name__, ",".join(sorted(k for k in os.environ if k.startswith(("PMZILLA_LAB_DB_", "MOTHRA_DB_"))))))
"""
SHELL_WITNESS = ('echo "shell $(env | cut -d= -f1 | grep -E \'^(PMZILLA_LAB_DB_|MOTHRA_DB_)\' | sort | paste -sd, -)" >> "$WITNESS"\n'
                 'echo "1 réussis, 0 échec(s)"\n')
# uv for the suites: the Python of the test; for the rule of tools/db.py (--no-project): the answer the case asks for.
FALSE_UV = """#!/bin/bash
if [ "$2" = --no-project ]; then exit "${DATABASE_RULE:-1}"; fi
shift 2
exec python3 "$@"
"""
REMOVED = ("RUN_ALL_", "PMZILLA_", "MOTHRA_", "CLAUDECODE", "DBTEST_", "FINISH_", "GIT_")


class FalseRoot(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.root = self.base / "tree"
        text = RUN_ALL.read_text(encoding="utf-8").replace("\nSUITES_NPM=(mothra:mothra)\n", "\nSUITES_NPM=()\n")
        self.launcher = self.write("tests/run_all.sh", text)
        self.write("tests/alpha/test_alpha.py", WITNESS)
        self.write("tests/beta/test_beta.py", WITNESS)
        self.write("tests/shell/check.sh", SHELL_WITNESS)
        self.write("tests/suites_shell.txt", "tests/shell/check.sh shell bash\n")
        self.write("tests/suites_mac.txt", "# none\n")
        self.write("tests/suites_both.txt", "# none\n")
        self.write("tools/db.py", "")
        self.write("bin/uv", FALSE_UV).chmod(0o755)
        self.witness = self.base / "witness"
        self.durations = self.base / "durations.tsv"
        self.engine = self.root / "tools" / "suite_engine.sh"

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def launch(self, *arguments, injected=True, **variables):
        env = {k: v for k, v in os.environ.items() if not k.startswith(REMOVED)}
        env.update({"RUN_ALL_DEPS": "", "RUN_ALL_DURATIONS": str(self.durations), "WITNESS": str(self.witness),
                    "PMZILLA_LAB_DATA": str(self.base / "data"), "PATH": f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}"})
        if injected:
            env["RUN_ALL_ROOT"] = str(self.root)
        env.update(variables)
        return subprocess.run(["bash", str(self.launcher), *arguments], env=env, cwd=self.root, capture_output=True, text=True, timeout=60)

    def ran(self):
        return self.witness.read_text(encoding="utf-8").splitlines() if self.witness.exists() else []

    def assert_refused(self, result, code, line):
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertIn(line, output)
        self.assertEqual(self.ran(), [], output)


class Runs(FalseRoot):
    def test_the_suites_run_one_after_the_other_in_the_declared_order(self):
        for value in (None, ""):
            with self.subTest(RUN_ALL_MOTEUR=value):
                self.witness.unlink(missing_ok=True)
                result = self.launch(**({} if value is None else {"RUN_ALL_MOTEUR": value}))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(SIMPLE_LINE, result.stdout.splitlines())
                self.assertEqual([line.split(" ")[0] for line in self.ran()], ["test_alpha", "test_beta", "shell"])
                self.assertIn("TOTAL : 3 tests dans 3 suites · tous réussis", result.stdout)
                self.assertFalse(self.durations.exists(), "no durations file")

    def test_a_named_suite_runs_alone_and_an_unknown_name_gives_code_5(self):
        self.assertEqual(self.launch("beta").returncode, 0)
        self.assertEqual([line.split(" ")[0] for line in self.ran()], ["test_beta"])
        self.assertEqual(self.launch("nowhere").returncode, 5)

    def test_a_whole_green_launch_leaves_no_fingerprint_and_no_record(self):
        git = ["git", "-c", "core.hooksPath=/dev/null"]
        subprocess.run([*git, "init", "-q"], cwd=self.root, check=True, capture_output=True)
        subprocess.run([*git, "add", "tests"], cwd=self.root, check=True, capture_output=True)
        fingerprint = self.root / ".git" / "pmzilla-run-all-ok"
        fingerprint.write_text("old\n", encoding="utf-8")
        result = self.launch(injected=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(fingerprint.exists(), "the old fingerprint leaves, no new one is written")
        self.assertEqual([str(p) for p in self.base.glob("data/**/*") if p.is_file()], [])


class Reds(FalseRoot):
    def red(self, text, suite="alpha", path="tests/alpha/test_alpha.py"):
        self.write(path, text)
        result = self.launch()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertRegex(result.stdout, rf"suite\(s\) en échec : {suite}")
        self.assertIn("TOTAL", result.stdout)
        self.assertIn("shell", " ".join(self.ran()), "the next suites still run")

    def test_a_failed_test(self):
        self.red(WITNESS + "    def test_b(self):\n        self.fail('x')\n")

    def test_a_suite_that_cannot_be_imported(self):
        self.red("import nothing_of_that_name\n")

    def test_a_suite_with_no_test(self):
        self.red("import unittest\n")

    def test_a_shell_suite_without_a_count_or_with_a_failure_and_code_0(self):
        for text in ("exit 0\n", 'echo "2 réussis, 1 échec(s)"\n', 'echo "0 réussis, 0 échec(s)"\n', 'echo "1 réussis, 0 échec(s)"; exit 3\n'):
            with self.subTest(text=text):
                self.write("tests/shell/check.sh", text)
                result = self.launch("shell")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_a_listed_shell_suite_that_is_absent(self):
        (self.root / "tests/shell/check.sh").unlink()
        self.assertEqual(self.launch().returncode, 1)


class Refusals(FalseRoot):
    def test_any_option_is_refused(self):
        for option in ("-v", "--staged", "--portable", "--mac", "--other"):
            with self.subTest(option=option):
                self.assert_refused(self.launch(option), 2, "aucune option admise")

    def test_the_launch_before_a_push_is_refused(self):
        self.assert_refused(self.launch("--avant-poussee"), 2, NO_ENGINE)

    def test_an_unusable_engine_version_line_or_variable_never_gives_the_simple_launcher(self):
        cases = {"variable": lambda: None, "broken link": lambda: self.engine.symlink_to(self.base / "nowhere"),
                 "version line alone": lambda: self.write("workshop.version", "0" * 40 + "\n"),
                 "version line as a broken link": lambda: (self.root / "workshop.version").symlink_to(self.base / "nowhere")}
        for name, prepare in cases.items():
            with self.subTest(case=name):
                prepare()
                variables = {"RUN_ALL_MOTEUR": str(self.base / "nowhere.sh")} if name == "variable" else {}
                self.assert_refused(self.launch(**variables), 2, NO_ENGINE)
                for path in (self.engine, self.root / "workshop.version"):
                    if path.exists() or path.is_symlink():
                        path.unlink()


class DatabaseVariables(FalseRoot):
    NAMES = {"PMZILLA_LAB_DB_PASSWORD": "x", "MOTHRA_DB_PORT": "1"}

    def test_without_a_throwaway_database_no_suite_receives_them(self):
        for port in ({}, {"DBTEST_PORT": ""}):
            with self.subTest(port=port):
                self.witness.unlink(missing_ok=True)
                result = self.launch(**self.NAMES, **port)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(self.ran(), ["test_alpha ", "test_beta ", "shell "])

    def test_with_the_test_database_the_suites_receive_them(self):
        result = self.launch(**self.NAMES, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432", DATABASE_RULE="0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        expected = "MOTHRA_DB_PORT,PMZILLA_LAB_DB_PASSWORD,PMZILLA_LAB_DB_PORT"
        self.assertEqual(self.ran(), [f"test_alpha {expected}", f"test_beta {expected}", f"shell {expected}"])

    def test_another_database_is_refused_with_code_3(self):
        cases = ({"DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432", "DATABASE_RULE": "0"},
                 {"DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "5432", "DATABASE_RULE": "0"},
                 {"PMZILLA_LAB_DB_URL": "postgresql://127.0.0.1:55432/x", "DATABASE_RULE": "0"},
                 {"DBTEST_PORT": "55432", "PMZILLA_LAB_DB_PORT": "55432", "DATABASE_RULE": "1"})
        for variables in cases:
            with self.subTest(variables=variables):
                self.assert_refused(self.launch(**variables), 3, OTHER_DATABASE)


if __name__ == "__main__":
    unittest.main()
