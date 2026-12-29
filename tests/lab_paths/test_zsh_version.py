"""
Defect 1226-170: an exported ZSH_VERSION must not change what a bash script does with tools/lab_paths.sh.

    bash tests/run_all.sh lab_paths

lab_paths.sh picks zsh on the mere presence of ZSH_VERSION. Under bash it then loses its own location, believes it is run
directly and calls "exit" with the code of its listing: the sourcing script stops with code 0 without having done its work.

Each script is copied into a throwaway lab (temporary folder, fake HOME, its own Git repository). Right after the line that
loads the shared module, a probe line is inserted that prints a marker and exits 42: nothing after the loading is ever run
(no backup, no database, no launchd, no container). The expected result is the same with and without the variable.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
EXPORTED = {"ZSH_VERSION": "5.9"}
MARKER = "__AFTER_LOADING__"
CODE = 42
PROBE = 'echo "%s ${BASH_VERSION:+bash}"; exit %d' % (MARKER, CODE)
LOADING = re.compile(r'^\s*(\.|source)\s+.*lab_paths\.sh')
# bash scripts that load the module, with arguments that lead to the loading line
BASH_SCRIPTS = {
    "db_backup.sh": (),
    "offsite_backup.sh": (),
    "db_restore_test.sh": (),
    "sauvegarde_sanctum.sh": (),
    "doctor.sh": (),
    "worktree.sh": (),
    "run_worktree.sh": ("status",),
    "copie_epinglee.sh": ("status",),
    "morning_state.sh": ("check",),
    "portables_mac.sh": (),
}


class Lab:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.home = tmp / "home"
        self.home.mkdir()
        self.root = tmp / "lab" / "workspace"
        (self.root / "tools").mkdir(parents=True)
        self.outside = tmp / "outside"
        self.outside.mkdir()
        self.git_env = {"GIT_CONFIG_GLOBAL": str(tmp / "gitconfig"), "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
        shutil.copy(TOOLS / "lab_paths.sh", self.root / "tools" / "lab_paths.sh")
        for name in [*BASH_SCRIPTS, "install_links.sh"]:
            self.probed(name)
        for command in (["init", "-q", "-b", "main"], ["add", "-A"],
                        ["-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-q", "-m", "init"]):
            subprocess.run(["git", "-C", str(self.root), *command], check=True, capture_output=True, env={**os.environ, **self.git_env})

    def probed(self, name: str):
        """Copy of a script with the probe inserted right after its single loading line."""
        lines = (TOOLS / name).read_text(encoding="utf-8").split("\n")
        found = [i for i, line in enumerate(lines) if LOADING.match(line)]
        assert len(found) == 1, "%s: expected one loading line, found %d" % (name, len(found))
        lines.insert(found[0] + 1, PROBE)
        (self.root / "tools" / name).write_text("\n".join(lines), encoding="utf-8")

    def env(self, **extra) -> dict:
        return {"PATH": os.environ["PATH"], "HOME": str(self.home), "TMPDIR": str(self.tmp), **self.git_env, **extra}

    def run(self, command, **extra):
        return subprocess.run(command, capture_output=True, text=True, env=self.env(**extra), cwd=str(self.outside), timeout=60)


class LabCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.lab = Lab(Path(os.path.realpath(cls._tmp.name)))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()


class TestBashScripts(LabCase):
    def check(self, extra):
        for name, args in BASH_SCRIPTS.items():
            with self.subTest(script=name):
                result = self.lab.run(["/bin/bash", str(self.lab.root / "tools" / name), *args], **extra)
                self.assertIn(MARKER, result.stdout, "%s stopped at the loading of lab_paths.sh with code %d" % (name, result.returncode))
                self.assertEqual(result.returncode, CODE)

    def test_without_the_variable(self):
        self.check({})

    def test_with_zsh_version_exported(self):
        self.check(EXPORTED)


class TestModuleUnderBash(LabCase):
    def test_sourced_it_returns_silently_to_the_caller(self):
        command = '. "%s" && lab_paths_init && printf %%s "$LAB_CODE_ROOT"' % (self.lab.root / "tools" / "lab_paths.sh")
        result = self.lab.run(["/bin/bash", "-c", command], **EXPORTED)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, str(self.lab.root), ""))

    def test_sourced_in_a_subshell_it_prints_nothing_of_its_own(self):
        command = 'folder=$( . "%s"; lab_paths_worktrees_folder /a/b ); printf %%s "$folder"' % (self.lab.root / "tools" / "lab_paths.sh")
        result = self.lab.run(["/bin/bash", "-c", command], **EXPORTED)
        self.assertEqual((result.returncode, result.stdout), (0, "/a/worktrees"))

    def test_run_directly_it_lists_the_same_folders(self):
        script = ["/bin/bash", str(self.lab.root / "tools" / "lab_paths.sh")]
        reference = self.lab.run(script)
        self.assertEqual(reference.returncode, 0, reference.stderr)
        result = self.lab.run(script, **EXPORTED)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, reference.stdout, ""))


@unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
class TestInstallLinks(LabCase):
    """install_links.sh needs zsh and restarts itself under it: the exported variable must not stop that."""

    def check(self, extra):
        result = self.lab.run(["/bin/bash", str(self.lab.root / "tools" / "install_links.sh"), "--verify"], **extra)
        self.assertIn(MARKER, result.stdout, "install_links.sh: code %d, %s" % (result.returncode, result.stderr))
        self.assertNotIn(MARKER + " bash", result.stdout, "install_links.sh went on under bash")
        self.assertEqual(result.returncode, CODE)

    def test_without_the_variable(self):
        self.check({})

    def test_with_zsh_version_exported(self):
        self.check(EXPORTED)


if __name__ == "__main__":
    unittest.main()
