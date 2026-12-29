"""End of a step script whose journal is lost, replaced or cut: exit code 9 exactly, never "(OK)", and the sentence that says what may have been done.

    python3 -I -B -m unittest discover -s tests/simulation_geste -p test_lost_journal.py -v

Same harness as test_dossier_etapes.py: both templates, temporary folders only, osascript replaced.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_dossier_etapes as steps  # noqa: E402

LOST = "journal perdu ou incomplet : la fin du geste n'est pas prouvée ; "
DEFAULT_ADVICE = "des actions ont pu être faites, vérifier l'état avant tout rejeu"
NOTHING_STARTED = "journal impossible à écrire : rien n'est lancé"
BEGIN = 'echo "body line"; sleep 0.3; touch "{witness}"; '   # sleep: the line reaches the journal through tee first


class Harness(unittest.TestCase):
    setUp = steps.StageFolder.setUp
    run_template = steps.StageFolder.run_template

    def run_step(self, name, body, label="stage"):
        stage = self.tmp / f"{label}-{name}"
        stage.mkdir()
        result, witness = self.run_template(name, stage, body)
        journals = [p for p in stage.glob("*.log") if not p.is_symlink()] if stage.exists() else []
        return result, witness, journals

    def fake(self, name, text):
        path = self.tmp / "bin" / name
        path.write_text("#!/bin/sh\n" + text, encoding="utf-8")
        path.chmod(0o755)


class LostJournal(Harness):
    def assert_lost(self, name, body, code=9, advice=DEFAULT_ADVICE, label="stage"):
        result, witness, _ = self.run_step(name, body, label)
        output = result.stdout + result.stderr
        self.assertTrue(witness.exists(), f"the body did not run:\n{output}")
        self.assertEqual(result.returncode, code, output)
        self.assertIn(LOST + advice, output)
        self.assertIn(f"code {code} (ÉCHEC)", output)
        self.assertNotIn("(OK)", output)

    def for_each_template(self, body, **expected):
        for name in steps.TEMPLATES:
            with self.subTest(name):
                self.assert_lost(name, body, **expected)

    def test_folder_removed(self):
        self.for_each_template(BEGIN + 'rm -rf "$ETAPE_DIR"\nsortir 0\n')

    def test_journal_removed(self):
        self.for_each_template(BEGIN + 'rm "$JOURNAL"\nsortir 0\n')

    @unittest.skipIf(steps.os.geteuid() == 0, "root writes into a read-only file: the case does not exist")
    def test_journal_read_only(self):
        self.for_each_template(BEGIN + 'chmod 400 "$JOURNAL"\nsortir 0\n')

    def test_journal_replaced_by_a_copy_that_carries_the_first_line(self):
        self.for_each_template(BEGIN + 'cp "$JOURNAL" "$JOURNAL.copy"; mv -f "$JOURNAL.copy" "$JOURNAL"\nsortir 0\n')

    def test_same_file_emptied(self):
        self.for_each_template(BEGIN + ': > "$JOURNAL"\nsortir 0\n')

    @unittest.skipIf(steps.os.geteuid() == 0, "root writes into a read-only file: the case does not exist")
    def test_one_failed_write_during_the_body_even_if_the_journal_comes_back(self):
        self.for_each_template(BEGIN + 'chmod 400 "$JOURNAL"; ecrire "a line"; chmod 600 "$JOURNAL"\nsortir 0\n')

    @unittest.skipIf(steps.os.geteuid() == 0, "root writes into a read-only file: the case does not exist")
    def test_one_failed_write_in_a_subshell_or_a_pipe_even_if_the_journal_comes_back(self):
        writes = {"subshell": '( ecrire "a line" )', "pipe": 'ecrire "a line" | cat'}
        for label, write in writes.items():
            for name in steps.TEMPLATES:
                with self.subTest(name, write=label):
                    self.assert_lost(name, BEGIN + 'chmod 400 "$JOURNAL"; ' + write + '; chmod 600 "$JOURNAL"\nsortir 0\n', label=label)

    def test_banner_not_found_when_the_journal_is_read_back(self):
        self.fake("tail", "exit 0\n")
        self.for_each_template(BEGIN + "\nsortir 0\n")

    def test_a_failure_of_the_body_keeps_its_own_code(self):
        self.for_each_template(BEGIN + 'rm "$JOURNAL"\nsortir 5\n', code=5)

    def test_the_step_says_what_may_have_been_done(self):
        self.for_each_template(BEGIN + 'MESSAGE_PERDU="the bikes may have been moved"; rm "$JOURNAL"\nsortir 0\n', advice="the bikes may have been moved")

    def test_journal_lost_during_the_final_check(self):
        damages = {"removed": 'rm "$JOURNAL"', "emptied": ': > "$JOURNAL"', "replaced": 'cp "$JOURNAL" "$JOURNAL.copy"; mv -f "$JOURNAL.copy" "$JOURNAL"'}
        for label, damage in damages.items():
            with self.subTest(label):
                (self.tmp / "witness-modele-piege-fin.sh").unlink(missing_ok=True)
                self.assert_lost("modele-piege-fin.sh", "controle_final() {{ " + damage + "; FINAL_VERT=1; }}\n" + BEGIN + "\nsortir 0\n", label=label)


class JournalKept(Harness):
    def test_success_is_shown_once_and_written_in_the_journal(self):
        for name in steps.TEMPLATES:
            with self.subTest(name):
                result, _, journals = self.run_step(name, BEGIN + "\nsortir 0\n")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                [journal] = journals
                for text in (result.stdout, journal.read_text(encoding="utf-8")):
                    self.assertEqual(text.count("===== TERMINÉ : "), 1, text)
                    self.assertEqual(text.count("code 0 (OK)"), 1, text)
                    self.assertNotIn("journal perdu", text)

    def test_relative_folder_then_change_of_folder_is_a_complete_success(self):
        for name in steps.TEMPLATES:
            with self.subTest(name):
                start = self.tmp / f"start-{name}"
                (start / "stage").mkdir(parents=True)
                (start / "elsewhere").mkdir()
                result, _ = self.run_template(name, "stage", 'cd elsewhere\necho "body line"\nsortir 0\n', cwd=start)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                [journal] = [p for p in (start / "stage").glob("*.log") if not p.is_symlink()]
                text = journal.read_text(encoding="utf-8")
                for expected in ("body line", "code 0 (OK)"):
                    self.assertIn(expected, text)


@unittest.skipIf(steps.os.geteuid() == 0, "root writes into a read-only file: the case does not exist")
class LostBeforeTheFirstLine(Harness):
    """The journal was created, then refuses its first line: nothing is started, with or without the pipe."""

    def assert_not_started(self, after):
        # The fake mkfifo is the only command that runs between the creation of the journal and its first line.
        self.fake("mkfifo", 'chmod 400 "$ETAPE_DIR"/*-*.log\n' + after)
        for name in steps.TEMPLATES:
            with self.subTest(name):
                result, witness, journals = self.run_step(name, None)
                output = result.stdout + result.stderr
                self.assertEqual(len(journals), 1, "the case is not exercised")
                self.assertEqual(result.returncode, 78, output)
                self.assertIn(NOTHING_STARTED, output)
                self.assertNotIn("(OK)", output)
                self.assertFalse(witness.exists(), "the body ran")

    def test_with_the_pipe(self):
        self.assert_not_started('exec /usr/bin/mkfifo "$@"\n')

    def test_without_the_pipe(self):
        self.assert_not_started("exit 1\n")

    def test_without_the_pipe_the_refusal_comes_before_the_redirection(self):
        # Without its own refusal, the redirection into the journal fails and the shell adds its own error to the output.
        self.fake("mkfifo", 'chmod 400 "$ETAPE_DIR"/*-*.log\nexit 1\n')
        for name in steps.TEMPLATES:
            with self.subTest(name):
                result, witness, _ = self.run_step(name, None, label="said")
                self.assertEqual((result.returncode, result.stdout, result.stderr), (78, "", NOTHING_STARTED + "\n"))
                self.assertFalse(witness.exists(), "the body ran")


if __name__ == "__main__":
    unittest.main()
