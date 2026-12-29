"""Session guard: the relay settings file is a watched word (workshop connection, group 2, commit Q).

The bare file name is used: a path under tools/hooks is already watched through the folder.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402

NAME = "session_relay.json"


class SessionRelaySettingsWatched(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.tree.fermer()

    def test_unreadable_command_naming_the_settings_is_refused(self):
        for command in (f"echo 'x > {NAME}", f"cat {NAME} '", f'ls {NAME} "', f"echo $(cat {NAME}"):
            with self.subTest(command=command):
                self.assertEqual(self.tree.cle(command, cwd=self.tree.espace), "entree-illisible")

    def test_reading_the_settings_stays_allowed(self):
        self.assertIsNone(self.tree.cle(f"cat tools/hooks/{NAME}", cwd=self.tree.espace))


if __name__ == "__main__":
    unittest.main()
