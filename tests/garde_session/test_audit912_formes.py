"""Audit R-912: two command forms that must not escape the session guard (H1 "=program", B1 grouped options of env).

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402


class Forms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def test_equals_form_is_refused_as_the_bare_program(self):
        for bare in ("git push origin HEAD:main", "gh auth token", "security find-generic-password -s x -w", "docker exec pmzilla-lab-db-1 psql"):
            self.assertIsNotNone(self.a.cle(bare), bare)
            for command in ("=" + bare, "env =" + bare, "command =" + bare, "echo x | xargs =" + bare):
                with self.subTest(command=command):
                    self.assertIsNotNone(self.a.cle(command))

    def test_env_grouped_options_that_clear_the_environment_are_refused(self):
        for command in ("env -vi git commit -m x", "env -iv git commit -m x", "env -vu CLAUDECODE git commit -m x"):
            with self.subTest(command=command):
                self.assertIsNotNone(self.a.cle(command))


if __name__ == "__main__":
    unittest.main()
