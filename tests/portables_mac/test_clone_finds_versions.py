"""
The clone of the night finds the installed workshop versions beside it (step 3b): the launcher of the clone looks for the engine in the lab folder of the clone.

The real function pm_etape_archive is read from tools/portables_mac.sh and run on a throwaway repository and an invented lab.

    python3 -m unittest discover -s tests/portables_mac -p test_clone_finds_versions.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "portables_mac.sh"


class CloneFindsVersions(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.lab = Path(temporary.name).resolve()
        self.space, self.night = self.lab / "workspace", self.lab / "portables-mac" / "lab"
        self.space.mkdir()
        self.night.mkdir(parents=True)
        (self.lab / "workshop-versions" / "one").mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *arguments):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        done = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *arguments],
                              cwd=self.space, env=env, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def clone(self, name):
        (self.space / name).write_text("0" * 40 + "\n", encoding="utf-8")
        self.git("add", name)
        self.git("commit", "-q", "-m", "one")
        function = re.search(r"^pm_etape_archive\(\) \{.*?^\}$", SCRIPT.read_text(encoding="utf-8"), re.M | re.S).group(0)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update({"PM_ESPACE": str(self.space), "PM_LAB": str(self.night), "PM_ARBRE": str(self.night / "arbre"), "LAB_FOLDER": str(self.lab),
                    "PM_SOMMET": self.git("rev-parse", "HEAD")})
        for _ in range(2):   # a second attempt never writes inside the real versions folder
            done = subprocess.run(["/bin/bash", "-c", function + '\nrm -rf "$PM_ARBRE"; pm_etape_archive'], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_tree_that_names_a_version_sees_the_installed_ones(self):
        self.clone("workshop.version")
        self.assertTrue((self.night / "workshop-versions" / "one").is_dir())
        self.assertEqual([p.name for p in (self.lab / "workshop-versions").iterdir()], ["one"])

    def test_a_tree_without_a_version_gets_no_link(self):
        self.clone("other.txt")
        self.assertFalse(os.path.lexists(self.night / "workshop-versions"))


if __name__ == "__main__":
    unittest.main()
