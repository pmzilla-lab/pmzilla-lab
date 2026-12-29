"""Password names carried by the header of a step file, and compared to the settings (C1 to C8). Masking first: invented values only.

    python3 -I -m unittest discover -s tests/simulation_geste -p test_step_header.py -v
"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_step_settings as settings  # noqa: E402

PREFIX, NAMES, header = settings.PREFIX, settings.NAMES, settings.header
HEAD, TAIL = "fakeAA", "fakeZZ"   # the two ends of the fake value: neither may ever show
VALUE = HEAD + TAIL
EMPTY_HEADER = "STEP_PASSWORD_PREFIX=(); STEP_PASSWORD_NAMES=()"
STOP = "réglage des mots de passe absent ou illisible : rien n'est lancé"
DIFFERENT = "simulation : script hors gabarit (noms des mots de passe différents du réglage)"
ZSH = "/bin/zsh" if os.path.exists("/bin/zsh") else "/usr/bin/zsh"


class Direct(settings.SettingsTree):
    """The step file run by zsh itself, as the author launches it."""

    def setUp(self):
        super().setUp()
        (self.work / "bin" / "osascript").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (self.work / "bin" / "osascript").chmod(0o755)
        self.steps = self.work / "steps"
        self.steps.mkdir()
        self.marker = self.work / "marker"

    def launch(self, text, dry, **variables):
        path = self.work / "direct.zsh"
        path.write_text(text, encoding="utf-8")
        for journal in self.steps.glob("*.log"):
            journal.unlink()
        env = {"HOME": str(self.work), "PATH": f"{self.work / 'bin'}:/usr/bin:/bin", "LANG": "C.UTF-8", "ETAPE_DIR": str(self.steps)}
        if dry:
            env["ETAPE_A_BLANC"] = "1"
        env.update(variables)
        result = subprocess.run([ZSH, "-f", str(path)], env=env, cwd=self.work, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        journal = "".join(j.read_text(encoding="utf-8") for j in self.steps.glob("*.log") if not j.is_symlink())
        return result.returncode, result.stdout + result.stderr, journal

    def assert_hidden(self, output, journal):
        for piece in (HEAD, TAIL):
            self.assertNotIn(piece, output, "value printed")
            self.assertNotIn(piece, journal, "value in the journal")

    def password_body(self):
        return f'faire env {PREFIX}={VALUE} touch "{self.marker}"\nsortir 0'

    def assert_stopped(self, line, template=None, **variables):
        text = settings.step_text(self.password_body(), line) if template is None else template
        for dry in (True, False):
            with self.subTest(dry=dry):
                self.marker.unlink(missing_ok=True)
                code, output, journal = self.launch(text, dry, **variables)
                self.assertEqual(code, 2, output)
                for expected in (STOP, "===== TERMINÉ : ", "code 2 (ÉCHEC)"):
                    self.assertIn(expected, journal)
                self.assertNotIn("à blanc : ", journal)
                self.assertFalse(self.marker.exists(), "the body ran")
                self.assert_hidden(output, journal)


class Header(Direct):
    def test_empty_header_stops_before_any_command(self):
        template = settings.TEMPLATE.read_text(encoding="utf-8")
        before = template.split(settings.BLOCK_MARK)[0]
        self.assertIn("\n" + EMPTY_HEADER + "\n", before, "the template carries the empty header before the block")
        head = template.split(settings.BODY_MARK)[0]
        self.assert_stopped(None, template=head + settings.BODY_MARK + "\n" + self.password_body() + "\n")

    def test_missing_or_wrong_header(self):
        names = " ".join(NAMES)
        cases = {"line removed": "",
                 "prefix array only": f"STEP_PASSWORD_PREFIX=({PREFIX})",
                 "names array only": f"STEP_PASSWORD_NAMES=({names})",
                 "plain texts": f'STEP_PASSWORD_PREFIX={PREFIX}; STEP_PASSWORD_NAMES="{names}"',
                 "two prefixes": f"STEP_PASSWORD_PREFIX=({PREFIX} OTHER); STEP_PASSWORD_NAMES=({names})",
                 "no name": f"STEP_PASSWORD_PREFIX=({PREFIX}); STEP_PASSWORD_NAMES=()",
                 "forbidden prefix": "STEP_PASSWORD_PREFIX=(A-B); STEP_PASSWORD_NAMES=(A-B)",
                 "forbidden name": header(names=[PREFIX + "-X"]),
                 "name outside the prefix": header(names=[PREFIX, "OTHER_NAME"])}
        for name, line in cases.items():
            with self.subTest(case=name):
                self.assert_stopped(line)

    def test_environment_cannot_replace_the_header(self):
        self.assert_stopped("", STEP_PASSWORD_PREFIX=PREFIX, STEP_PASSWORD_NAMES=" ".join(NAMES))

    def test_prefix_masks_unlisted_names(self):
        other = PREFIX + "_OTHER"
        bodies = {"argument": f"faire true {other}={VALUE}\nsortir 0",
                  "environment then reused alone": f'export {other}="{VALUE}"\nfaire true "${other}"\nsortir 0'}
        for name, body in bodies.items():
            for dry in (True, False):
                with self.subTest(case=name, dry=dry):
                    code, output, journal = self.launch(settings.step_text(body), dry)
                    self.assertEqual(code, 0, output)
                    self.assertIn("***", journal)
                    self.assert_hidden(output, journal)

    def test_generic_names_stay_masked(self):
        for name in ("PGPASSWORD", "POSTGRES_PASSWORD"):
            for dry in (True, False):
                with self.subTest(name=name, dry=dry):
                    code, output, journal = self.launch(settings.step_text(f"faire true {name}={VALUE}\nsortir 0"), dry)
                    self.assertEqual(code, 0, output)
                    self.assertIn("***", journal)
                    self.assert_hidden(output, journal)

    def test_body_cannot_change_the_names(self):
        for reassignment in ("STEP_PASSWORD_PREFIX=(OTHER)", "STEP_PASSWORD_NAMES=(OTHER)"):
            with self.subTest(reassignment=reassignment):
                self.marker.unlink(missing_ok=True)
                code, output, _ = self.launch(settings.step_text(f'{reassignment}\nfaire touch "{self.marker}"\nsortir 0'), False)
                self.assertNotEqual(code, 0, output)
                self.assertFalse(self.marker.exists(), "the next command ran")


class Simulated(settings.SettingsTree):
    def test_simulation_refuses_a_different_header(self):
        cases = {"one name less": (header(names=NAMES[:2]), "faire true"),
                 "one name more": (header(names=NAMES + [PREFIX + "_MORE"]), "faire true"),
                 "other order": (header(names=NAMES[::-1]), "faire true"),
                 "other prefix": (header(prefix="EXAMPLE_DB"), "faire true"),
                 "line absent": ("", "faire true"),
                 "line twice": (header() + "\n" + header(), "faire true"),
                 "mention in the body": (header(), 'print -r -- "$STEP_PASSWORD_NAMES"')}
        for name, (line, body) in cases.items():
            with self.subTest(case=name):
                result = self.run_tool(self.step(body + "\nsortir 0", line))
                self.assertEqual((result.returncode, result.stdout), (3, DIFFERENT + "\n"), result.stderr)
                self.assertEqual(self.docker_calls(), [])

    def test_simulation_accepts_the_expected_header(self):
        result = self.run_tool(self.step("# STEP_PASSWORD_NAMES: a comment does not count\nfaire true\nsortir 0"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("simulation : verte (1 commande(s) en écho)", result.stdout)


if __name__ == "__main__":
    unittest.main()
