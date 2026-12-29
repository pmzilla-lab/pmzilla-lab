"""
R-1105: full read of tracked files (tools/commit_names_scan.py --tracked) and the precise line exceptions (sensitive_names.is_accepted_line),
read by that full read and by the pre-commit hook.

    uv run python -W ignore -m unittest discover -s tests/sensitive_names -q

Temporary repositories and invented names only; the real list and the real team extract are never read. The synthetic exception is added
to a temporary copy of tools/, never to the repository. The test of the declared real exceptions lives in tests/private_guards/.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "commit_names_scan.py"
NAME = "Zorglubia"
ACCEPTED_PATH = "vendor/asset.csv"
ACCEPTED_LINE = f"method,{NAME} exercise,vendored"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "workspace"
        self.repo.mkdir()
        self.names = self.repo / "Flux-Lab" / "noms-sensibles.txt"   # untracked, where the hook looks for it
        self.names.parent.mkdir()
        self.names.write_text(NAME + "\n", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("PMZILLA_", "GIT_", "FINISH_LOCK", "CLAUDE"))}
        self.env.update(PMZILLA_LAB_SENSITIVE_NAMES=str(self.names), PMZILLA_LAB_WORKSPACE=str(self.repo), HOME=str(self.tmp),
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        self.git("init", "-q", "-b", "main", ".")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "t@example.org")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=self.env, capture_output=True, text=True, check=True).stdout.strip()

    def put(self, relative, content):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    def commit(self, files):
        for relative, content in files.items():
            self.put(relative, content)
            self.git("add", relative)
        self.git("commit", "-q", "--no-verify", "-m", "synthetic")

    def scan(self, *args, tool=TOOL):
        done = subprocess.run([sys.executable, str(tool), "--tracked", *args], cwd=self.repo, env=self.env,
                              capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def assert_no_word(self, output):
        self.assertNotIn(NAME.lower(), output.lower())


class FullRead(Base):
    def test_reads_every_tracked_file_not_only_the_modified_ones(self):
        self.commit({"old/untouched.txt": f"one\nold line {NAME}\n", "other.txt": "clean\n"})
        self.commit({"other.txt": "clean, changed\n"})   # the last commit does not touch the hit
        code, output = self.scan()
        self.assertEqual(code, 1, output)
        self.assertIn("nom dans old/untouched.txt, ligne 2", output)
        self.assertIn("2 fichier(s) lu(s), 0 binaire(s) non lu(s), 1 ligne(s) avec un nom", output)
        self.assert_no_word(output)
        self.assertNotIn("old line", output)

    def test_reads_the_revision_not_the_working_tree(self):
        self.commit({"a.txt": "clean\n"})
        self.put("a.txt", f"{NAME}\n")           # uncommitted change
        self.put("untracked.txt", f"{NAME}\n")   # never added
        code, output = self.scan()
        self.assertEqual(code, 0, output)
        self.assertIn("1 fichier(s) lu(s), 0 binaire(s) non lu(s), 0 ligne(s) avec un nom", output)

    def test_default_revision_is_main_and_another_one_can_be_given(self):
        self.commit({"a.txt": "clean\n"})
        self.git("checkout", "-q", "-b", "work")
        self.commit({"b.txt": f"{NAME}\n"})
        code, output = self.scan()
        self.assertEqual(code, 0, output)
        code, output = self.scan("work")
        self.assertEqual(code, 1, output)
        self.assertIn("nom dans b.txt, ligne 1", output)

    def test_path_that_holds_a_name_is_never_printed(self):
        self.commit({f"docs/{NAME}.md": f"about {NAME}\n"})
        code, output = self.scan()
        self.assertEqual(code, 1, output)
        self.assertIn("nom dans fichier n°1, ligne 1", output)
        self.assert_no_word(output)

    def test_binary_files_are_counted_not_read(self):
        self.commit({"a.txt": "clean\n", "blob.bin": b"\0" + NAME.encode()})
        code, output = self.scan()
        self.assertEqual(code, 0, output)
        self.assertIn("1 fichier(s) lu(s), 1 binaire(s) non lu(s)", output)

    def test_empty_list_is_refused(self):
        self.commit({"a.txt": f"{NAME}\n"})
        self.names.write_text("# nothing\n", encoding="utf-8")
        code, output = self.scan()
        self.assertEqual(code, 2, output)
        self.assertIn("liste vide", output)
        self.assertNotIn("fichier(s) lu(s)", output)

    def test_missing_list_is_refused(self):
        self.commit({"a.txt": f"{NAME}\n"})
        self.names.unlink()
        code, output = self.scan()
        self.assertEqual(code, 2, output)
        self.assertNotIn("fichier(s) lu(s)", output)

    def test_unknown_revision_is_an_error_not_a_clean_result(self):
        self.commit({"a.txt": "clean\n"})
        code, output = self.scan("nowhere")
        self.assertEqual(code, 3, output)
        self.assertNotIn("fichier(s) lu(s)", output)


class PreciseException(Base):
    """One synthetic exception: ACCEPTED_PATH with the fingerprint of ACCEPTED_LINE."""

    def setUp(self):
        super().setUp()
        self.tools = self.tmp / "code" / "tools"
        shutil.copytree(ROOT / "tools", self.tools, ignore=shutil.ignore_patterns("__pycache__"))
        fingerprint = hashlib.sha256(ACCEPTED_LINE.encode("utf-8")).hexdigest()
        with (self.tools / "sensitive_names.py").open("a", encoding="utf-8") as module:
            module.write(f"\nACCEPTED_LINES = frozenset({{({ACCEPTED_PATH!r}, {fingerprint!r})}})\n")

    def both(self, files):
        """(code, output) of the full read, then of the pre-commit hook on the same files staged."""
        for relative, content in files.items():
            self.put(relative, content)
            self.git("add", relative)
        hook = subprocess.run([sys.executable, str(self.tools / "hooks" / "pre-commit")], cwd=self.repo, env=self.env,
                              capture_output=True, text=True)
        self.git("commit", "-q", "--no-verify", "-m", "synthetic")
        return (self.scan(tool=self.tools / "commit_names_scan.py"), (hook.returncode, hook.stdout + hook.stderr))

    def assert_accepted(self, files):
        for code, output in self.both(files):
            self.assertEqual(code, 0, output)

    def assert_refused(self, files, relative, number):
        full, hook = self.both(files)
        for (code, output), message in ((full, f"nom dans {relative}, ligne {number}"),
                                        (hook, f"nom sensible dans {relative}, ligne {number}")):
            self.assertEqual(code, 1, output)
            self.assertIn(message, output)
            self.assertEqual(output.count(", ligne "), 1, output)
            self.assert_no_word(output)

    def test_same_path_and_same_fingerprint_is_accepted(self):
        self.assert_accepted({ACCEPTED_PATH: f"header\n{ACCEPTED_LINE}\n"})

    def test_modified_line_is_refused(self):
        self.assert_refused({ACCEPTED_PATH: f"header\n{ACCEPTED_LINE} \n"}, ACCEPTED_PATH, 2)

    def test_same_line_in_another_file_is_refused(self):
        self.assert_refused({"vendor/copy.csv": f"header\n{ACCEPTED_LINE}\n"}, "vendor/copy.csv", 2)

    def test_another_line_of_the_same_file_is_refused(self):
        self.assert_refused({ACCEPTED_PATH: f"{ACCEPTED_LINE}\nanother line with {NAME}\n"}, ACCEPTED_PATH, 2)


class PathHits(Base):
    """A name held by the path alone is a hit, binaries included, and the path is never printed."""

    def assert_path_hit(self, code, output):
        self.assertEqual(code, 1, output)
        self.assertIn("nom dans le chemin du fichier n°1", output)
        self.assert_no_word(output)

    def test_name_only_in_the_path_with_clean_content(self):
        self.commit({f"docs/{NAME}.md": "clean\n"})
        code, output = self.scan()
        self.assert_path_hit(code, output)
        self.assertIn("0 ligne(s) avec un nom, 1 chemin(s) avec un nom", output)

    def test_name_in_the_path_of_a_binary_file(self):
        self.commit({f"docs/{NAME}.bin": b"\0\x01\x02"})
        code, output = self.scan()
        self.assert_path_hit(code, output)
        self.assertIn("binaire non lu : fichier n°1", output)
        self.assertIn("1 binaire(s) non lu(s)", output)

    def test_underscore_separates_words_in_a_path(self):
        self.commit({f"docs/{NAME}_follow_up.md": f"about {NAME}\n"})
        code, output = self.scan()
        self.assert_path_hit(code, output)
        self.assertIn("nom dans fichier n°1, ligne 1", output)


class ExceptionsFile(Base):
    """The data file beside sensitive_names.py: absent means no exception, malformed means every control refuses."""

    def setUp(self):
        super().setUp()
        self.tools = self.tmp / "code" / "tools"
        shutil.copytree(ROOT / "tools", self.tools, ignore=shutil.ignore_patterns("__pycache__"))
        self.exceptions = self.tools / "hooks" / "sensitive_names_accepted.tsv"
        self.exceptions.unlink(missing_ok=True)
        self.put(ACCEPTED_PATH, ACCEPTED_LINE + "\n")
        self.git("add", ACCEPTED_PATH)

    def hook(self):
        done = subprocess.run([sys.executable, str(self.tools / "hooks" / "pre-commit")], cwd=self.repo, env=self.env,
                              capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def full_read(self):
        self.git("commit", "-q", "--no-verify", "-m", "synthetic")
        return self.scan(tool=self.tools / "commit_names_scan.py")

    def entry(self):
        return f"{ACCEPTED_PATH}\t{hashlib.sha256(ACCEPTED_LINE.encode('utf-8')).hexdigest()}\n"

    def test_a_declared_entry_is_applied(self):
        self.exceptions.write_text("# comment\n\n" + self.entry(), encoding="utf-8")
        for code, output in (self.hook(), self.full_read()):
            self.assertEqual(code, 0, output)

    def test_absent_file_means_no_exception(self):
        for code, output in (self.hook(), self.full_read()):
            self.assertEqual(code, 1, output)
            self.assertIn(f"{ACCEPTED_PATH}, ligne 1", output)
            self.assert_no_word(output)

    def test_malformed_file_makes_every_control_refuse_without_quoting_it(self):
        digest = self.entry().split("\t")[1].strip()
        malformed = {"no tab": f"{ACCEPTED_PATH} {digest}\n", "short digest": f"{ACCEPTED_PATH}\t{digest[:-1]}\n",
                     "empty path": f"\t{digest}\n", "extra field": f"{ACCEPTED_PATH}\t{digest}\t{NAME}\n"}
        self.git("commit", "-q", "--no-verify", "-m", "synthetic")
        self.put("other.txt", "clean\n")
        self.git("add", "other.txt")
        for label, bad in malformed.items():
            with self.subTest(label):
                self.exceptions.write_text(self.entry() + bad, encoding="utf-8")
                hook = self.hook()
                full = self.scan(tool=self.tools / "commit_names_scan.py")
                self.assertEqual(hook[0], 1, hook[1])
                self.assertEqual(full[0], 3, full[1])
                for _, output in (hook, full):
                    self.assertIn("ValueError", output)
                    self.assertNotIn(digest[:16], output)
                    self.assert_no_word(output)


class ExceptionsFileProtected(unittest.TestCase):
    def test_the_session_guard_protects_the_exceptions_file(self):
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import garde_session
        finally:
            sys.path.remove(str(ROOT / "tools"))
        self.assertTrue(garde_session.relatif_protege("tools/hooks/sensitive_names_accepted.tsv"))


if __name__ == "__main__":
    unittest.main()
