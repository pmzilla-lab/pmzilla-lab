"""A step script whose stage folder is missing or not writable must refuse before any action (code 78), and a gesture whose
journal is lost or cut on the way never ends in success.

Scripts are built from the two tracked templates (tools/etapes/), body replaced by one harmless witness command, run in temporary folders only.
No real gesture, no notification (osascript replaced), nothing outside the temporary folder.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BODY_MARKER = "# ===== CORPS DU FICHIER =====\n"
TEMPLATES = {
    "modele-geste.zsh": (["zsh", "-f"], 'faire touch "{witness}"\nsortir 0\n'),
    "modele-piege-fin.sh": (["bash"], 'touch "{witness}"\nsortir 0\n'),
}
# The template refuses its empty password names line before the body: it is filled with an invented name.
EMPTY_NAMES = "STEP_PASSWORD_PREFIX=(); STEP_PASSWORD_NAMES=()\n"
FILLED_NAMES = "STEP_PASSWORD_PREFIX=(DEMO_); STEP_PASSWORD_NAMES=(DEMO_PASSWORD)\n"


class StageFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "bin").mkdir()
        stub = self.tmp / "bin" / "osascript"
        stub.write_text("#!/bin/sh\nexit 0\n")
        stub.chmod(0o755)

    def run_template(self, name: str, stage: Path | str, body: str | None = None, cwd: Path | None = None):
        shell, default_body = TEMPLATES[name]
        body = default_body if body is None else body
        head, marker, _ = (ROOT / "tools" / "etapes" / name).read_text(encoding="utf-8").partition(BODY_MARKER)
        self.assertTrue(marker, f"{name}: body marker missing")
        self.assertEqual(head.count(EMPTY_NAMES), int(name == "modele-geste.zsh"), f"{name}: password names line")
        head = head.replace(EMPTY_NAMES, FILLED_NAMES)
        witness = self.tmp / f"witness-{name}"
        script = self.tmp / name
        script.write_text(head + marker + body.format(witness=witness), encoding="utf-8")
        env = {"HOME": str(self.tmp), "PATH": f"{self.tmp / 'bin'}:/usr/bin:/bin", "TMPDIR": str(self.tmp),
               "LANG": "en_US.UTF-8", "ETAPE_DIR": str(stage)}
        result = subprocess.run([*shell, str(script)], env=env, cwd=cwd or self.tmp, capture_output=True, text=True, timeout=60,
                                stdin=subprocess.DEVNULL)
        return result, witness

    def assert_refused(self, name: str, stage: Path):
        result, witness = self.run_template(name, stage)
        output = result.stdout + result.stderr
        self.assertFalse(witness.exists(), f"{name}: the body ran although the stage folder is unusable:\n{output}")
        self.assertEqual(result.returncode, 78, f"{name}: refusal code:\n{output}")
        self.assertIn("pas encore prêt", result.stderr, f"{name}: refusal sentence:\n{output}")
        self.assertNotIn("(OK)", output, f"{name}: success announced:\n{output}")

    def test_control_usable_folder_runs_the_body(self):
        for name in TEMPLATES:
            with self.subTest(name):
                stage = self.tmp / f"stage-{name}"
                stage.mkdir()
                result, witness = self.run_template(name, stage)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(witness.exists(), result.stdout + result.stderr)

    def test_missing_folder_is_refused_and_not_created(self):
        for name in TEMPLATES:
            with self.subTest(name):
                stage = self.tmp / "absent" / "stage"
                self.assert_refused(name, stage)
                self.assertFalse(stage.exists(), f"{name}: the refusal created the stage folder")

    def test_path_that_is_a_file_is_refused(self):
        stage = self.tmp / "stage-is-a-file"
        stage.write_text("")
        for name in TEMPLATES:
            with self.subTest(name):
                self.assert_refused(name, stage)

    @unittest.skipIf(os.geteuid() == 0, "root writes into a read-only folder: the case does not exist")
    def test_folder_not_writable_is_refused(self):
        stage = self.tmp / "stage-read-only"
        stage.mkdir(mode=0o500)
        self.addCleanup(stage.chmod, 0o700)
        for name in TEMPLATES:
            with self.subTest(name):
                self.assert_refused(name, stage)


class JournalDuringTheGesture(StageFolder.__base__):
    """The journal is lost or cut while the body runs: the end must not be announced as a success.

    The code is not 78 either: actions have already run, and 78 means that nothing was modified.
    """

    setUp = StageFolder.setUp
    run_template = StageFolder.run_template

    def assert_not_success(self, name: str, damage: str):
        stage = self.tmp / f"stage-{name}"
        stage.mkdir()
        # sleep: the line reaches the journal through tee before the journal is damaged
        body = 'echo "body line"; sleep 0.3; ' + damage + '\ntouch "{witness}"\nsortir 0\n'
        result, witness = self.run_template(name, stage, body)
        output = result.stdout + result.stderr
        self.assertTrue(witness.exists(), f"{name}: the body did not run, the case is not exercised:\n{output}")
        self.assertNotIn("(OK)", output, f"{name}: success announced without a complete journal:\n{output}")
        self.assertNotIn(result.returncode, (0, 78), f"{name}: exit code:\n{output}")

    def test_stage_folder_removed(self):
        for name in TEMPLATES:
            with self.subTest(name):
                self.assert_not_success(name, 'rm -rf "$ETAPE_DIR"')

    def test_journal_removed_alone(self):
        for name in TEMPLATES:
            with self.subTest(name):
                self.assert_not_success(name, 'rm "$JOURNAL"')

    @unittest.skipIf(os.geteuid() == 0, "root writes into a read-only file: the case does not exist")
    def test_journal_made_read_only(self):
        for name in TEMPLATES:
            with self.subTest(name):
                self.assert_not_success(name, 'chmod 400 "$JOURNAL"')

    def test_relative_stage_folder_then_change_of_folder(self):
        """Either the end is not a success, or the journal in the starting folder is complete."""
        for name in TEMPLATES:
            with self.subTest(name):
                start = self.tmp / f"start-{name}"
                (start / "stage").mkdir(parents=True)
                (start / "elsewhere").mkdir()
                result, witness = self.run_template(name, "stage", 'cd elsewhere\necho "body line"\ntouch "{witness}"\nsortir 0\n', cwd=start)
                output = result.stdout + result.stderr
                self.assertTrue(witness.exists(), f"{name}: the body did not run, the case is not exercised:\n{output}")
                if result.returncode == 0 or "(OK)" in output:
                    journals = [p for p in (start / "stage").glob("*.log") if not p.is_symlink()]
                    self.assertEqual(len(journals), 1, f"{name}: journals in the starting folder:\n{output}")
                    text = journals[0].read_text(encoding="utf-8")
                    for expected in ("body line", "===== TERMINÉ", "code 0 (OK)"):
                        self.assertIn(expected, text, f"{name}: success announced, journal incomplete:\n{output}")


if __name__ == "__main__":
    unittest.main()
