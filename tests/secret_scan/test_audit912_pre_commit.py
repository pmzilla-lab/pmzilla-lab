"""Audit R-912, B3: the pre-commit hook reads a type change (a link replaced by a file) and judges the file names.
Throwaway repository, invented list, fake token.

    uv run python -W ignore -m unittest discover -s tests/secret_scan -q -f
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import valeurs as v  # noqa: E402

HOOK = HERE.parents[1] / "tools" / "hooks" / "pre-commit"


class PreCommit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "workspace"
        (self.repo / "Flux-Lab").mkdir(parents=True)
        self.env = {k: val for k, val in os.environ.items() if not k.startswith(("PMZILLA", "GIT_", "CLAUDECODE"))}
        self.env["PMZILLA_LAB_WORKSPACE"] = str(self.repo)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.org")
        self.git("config", "user.name", "test")
        (self.repo / "Flux-Lab" / "noms-sensibles.txt").write_text("EquipeTest\n", encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True)

    def hook(self):
        return subprocess.run([sys.executable, str(HOOK)], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60).returncode

    def test_control_a_clean_file_passes(self):
        (self.repo / "clean.md").write_text("nothing\n", encoding="utf-8")
        self.git("add", "clean.md")
        self.assertEqual(self.hook(), 0)

    def test_a_link_replaced_by_a_file_holding_a_secret_is_refused(self):
        os.symlink("elsewhere", self.repo / "note.md")
        self.git("add", "note.md")
        self.git("commit", "-q", "-m", "link")
        (self.repo / "note.md").unlink()
        (self.repo / "note.md").write_text(v.jeton_github() + "\n", encoding="utf-8")
        self.git("add", "note.md")
        self.assertEqual(self.hook(), 1)

    def test_a_file_name_holding_a_listed_name_is_refused(self):
        (self.repo / "EquipeTest.md").write_text("nothing\n", encoding="utf-8")
        self.git("add", "EquipeTest.md")
        self.assertEqual(self.hook(), 1)


if __name__ == "__main__":
    unittest.main()
