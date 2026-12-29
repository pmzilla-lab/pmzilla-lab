"""Unit tests of the evening `npm audit` and of the list of container reds (tools/portables_mac.sh): no pass, no network, no real npm."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_portables import appeler  # noqa: E402

AUDIT = 'PM_JOB=$1; PM_ESPACE=$2; PM_SOMMET_LU=$(git -C "$2" rev-parse HEAD); PM_DEBUT_ISO=2026-01-01T18:00:00; PM_CMD_NPM=("$3"); pm_npm_audit'


def npm_output(**counts):
    levels = {"info": 0, "low": 0, "moderate": 0, "high": 0, "critical": 0}
    levels.update(counts)
    return json.dumps({"metadata": {"vulnerabilities": levels}})


class NpmAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.repo = self.base / "repo"
        (self.repo / "mothra").mkdir(parents=True)
        for name in ("package.json", "package-lock.json"):
            (self.repo / "mothra" / name).write_text("{}\n", encoding="utf-8")
        self.job = self.base / "job"
        self.job.mkdir()
        for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "x")):
            subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def run_audit(self, body, code):
        fake = self.base / "npm"
        fake.write_text(f"#!/bin/bash\nprintf '%s\\n' \"$*\" > {str(self.base / 'args')!r}\ncat <<'END'\n{body}\nEND\nexit {code}\n", encoding="utf-8")
        fake.chmod(0o755)
        done = appeler(AUDIT, self.job, self.repo, fake)
        self.assertEqual(done.returncode, 0, done.stderr)
        line = (self.job / "audit-npm.tsv").read_text(encoding="utf-8").splitlines()[-1].split("\t")
        return done.stdout, line

    def test_clean_lock_and_no_fix(self):
        _, line = self.run_audit(npm_output(), 0)
        self.assertEqual(line[2], "sain")
        arguments = (self.base / "args").read_text(encoding="utf-8").split()
        self.assertEqual(arguments[:3], ["audit", "--json", "--package-lock-only"])
        self.assertNotIn("fix", arguments)
        self.assertFalse((self.job / "audit-npm").exists())

    def test_vulnerabilities_are_reported_without_failing(self):
        output, line = self.run_audit(npm_output(high=2), 1)
        self.assertEqual(line[2], "vulnérable")
        self.assertIn("high=2", line[3])
        self.assertIn("sans effet sur le verdict", output)

    def test_unreachable_registry_is_said_not_red(self):
        output, line = self.run_audit('{"error": {"code": "ENOTFOUND"}}', 1)
        self.assertEqual(line[2], "injoignable")
        self.assertIn("pas un rouge", output)

    def test_only_the_evening_pass_is_due(self):
        for hour, expected in (("01", 1), ("09", 1), ("18", 0), ("19", 0)):
            self.assertEqual(appeler('pm_npm_audit_due "$1"', hour).returncode, expected, hour)


class ContainerReds(unittest.TestCase):
    def reds(self, *lines):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt") as output:
            output.write("\n".join(lines) + "\n")
            output.flush()
            return appeler('pm_rouges_conteneur "$1"', output.name, env={"LC_ALL": "en_US.UTF-8"}).stdout.strip()

    def test_every_red_phase_is_listed(self):
        self.assertEqual(self.reds("ci_passage : phase portable : rouge · 5 s : alpha, beta", "ci_passage : phase base : rouge · 9 s : db",
                                   "ci_passage : phase e2e : rouge · 4 s : passe Playwright"), "alpha,beta,base,e2e")

    def test_later_phases_listed_when_the_portable_names_are_unreadable(self):
        self.assertEqual(self.reds("ci_passage : phase portable : rouge · 5 s : code 3", "ci_passage : phase e2e : rouge · 4 s : serveur"), "e2e")


if __name__ == "__main__":
    unittest.main()
