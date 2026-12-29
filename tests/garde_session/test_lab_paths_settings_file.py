"""
test-strategy-workshop-lab-paths, design D4, commit P: the session guard and the settings file of lab_paths, tools/hooks/lab_paths.tsv.
Scenarios "Unreadable command that names the settings file" and "Settings file written by the shell".

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.tree.fermer()


class UnreadableCommandNamingTheSettingsFile(Base):
    def test_refused_even_without_the_tools_prefix(self):
        for command in ("cat hooks/lab_paths.tsv '", "tee hooks/lab_paths.tsv '", 'cp x "hooks/lab_paths.tsv', "echo $(cat hooks/lab_paths.tsv",
                        "cat lab_paths.tsv '"):
            with self.subTest(command=command):
                self.assertEqual(self.tree.cle(command), "entree-illisible")

    def test_unreadable_command_naming_another_file_passes(self):
        for command in ("cat hooks/price_list.tsv '", "cat hooks/lab_paths_tsv '"):
            with self.subTest(command=command):
                self.assertIsNone(self.tree.cle(command))

    def test_readable_command_reading_the_file_passes(self):
        self.assertIsNone(self.tree.cle("cat tools/hooks/lab_paths.tsv", self.tree.espace))


class SettingsFileWrittenByTheShell(Base):
    def test_refused_in_the_workspace(self):
        for command in ("echo x > tools/hooks/lab_paths.tsv", "echo x >> tools/hooks/lab_paths.tsv", "tee tools/hooks/lab_paths.tsv",
                        "cp /tmp/x tools/hooks/lab_paths.tsv", "mv tools/hooks/lab_paths.tsv /tmp/x", "rm tools/hooks/lab_paths.tsv",
                        "sed -i '' s/a/b/ tools/hooks/lab_paths.tsv"):
            with self.subTest(command=command):
                self.assertEqual(self.tree.cle(command, self.tree.espace), "C")

    def test_refused_in_the_run_tree(self):
        for command in ("echo x > tools/hooks/lab_paths.tsv", "rm tools/hooks/lab_paths.tsv"):
            with self.subTest(command=command):
                self.assertEqual(self.tree.cle(command, self.tree.run), "C")
        for root in (self.tree.espace, self.tree.run):
            command = f"echo x > {root}/tools/hooks/lab_paths.tsv"
            with self.subTest(command=command):
                self.assertEqual(self.tree.cle(command, self.tree.wt), "C")

    def test_the_copy_of_a_worktree_stays_writable(self):
        self.assertIsNone(self.tree.cle("echo x > tools/hooks/lab_paths.tsv", self.tree.wt))


if __name__ == "__main__":
    unittest.main()
