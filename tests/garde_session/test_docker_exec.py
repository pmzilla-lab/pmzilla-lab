"""Bare `docker exec` is closed by the session guard (author's decision, before the publication of Golem).

Only the text of each command is given to the guard: nothing is run, no container and no database is reached.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402

PROGRAMS = ("docker", "=docker", "env docker", "/usr/local/bin/docker", "/opt/homebrew/bin/docker")
SUBCOMMANDS = ("exec pmzilla-lab-db-1", "container exec pmzilla-lab-db-1", "compose exec db")
INNER = ("psql", "pg_dump", "sh", "bash")


class DockerExec(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def _refused(self, subcommand):
        for program in PROGRAMS:
            for inner in INNER:
                command = f"{program} {subcommand} {inner}"
                with self.subTest(command=command):
                    self.assertIsNotNone(self.a.cle(command))

    def test_docker_exec_is_refused(self):
        self._refused(SUBCOMMANDS[0])

    def test_docker_container_exec_is_refused(self):
        self._refused(SUBCOMMANDS[1])

    def test_docker_compose_exec_is_refused(self):
        self._refused(SUBCOMMANDS[2])

    def test_interactive_options_do_not_open_the_form(self):
        for command in ("docker exec -it pmzilla-lab-db-1 psql", "docker exec -i pmzilla-lab-db-1 pg_dump",
                        "docker container exec -it pmzilla-lab-db-1 sh", "docker compose exec -T db pg_dump"):
            with self.subTest(command=command):
                self.assertIsNotNone(self.a.cle(command))

    def test_a_message_quoting_the_words_is_admitted(self):
        for command in ("git commit -m 'guard: docker exec psql, pg_dump and sh are refused'",
                        "echo 'docker compose exec db psql'"):
            with self.subTest(command=command):
                self.assertIsNone(self.a.cle(command))

    def test_a_frozen_envelope_is_admitted(self):
        command = f"/bin/bash --noprofile --norc -p {self.a.home}/.pmzilla-lab/outils-figes/ci_local.sh build"
        self.assertIsNone(self.a.cle(command))


if __name__ == "__main__":
    unittest.main()
