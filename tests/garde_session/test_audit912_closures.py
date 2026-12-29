"""Audit R-912, second pass, O-1 (first part), O-2 and M5: forms the session guard refuses.

Only the text of each command is given to the guard: nothing is run, no container and no database is reached.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402

CONTAINER_STARTS = ("docker run", "docker create", "docker container run", "docker container create")
OTHER_CONTAINER_OPTIONS = ("--network container:other", "--network=container:other", "--net container:other", "--net=container:other",
                           "--pid container:other", "--pid=container:other", "--privileged", "--privileged=true",
                           "--device /dev/zz0", "--device=/dev/zz0",
                           # The long network syntax, name= first or not, and the host processes (review of Argus, B-1).
                           "--network name=container:other", "--network=name=container:other", "--net name=container:other",
                           "--net=name=container:other", "--network alias=zz,name=container:other", "--network=alias=zz,name=container:other",
                           "--pid host", "--pid=host")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def refused(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNotNone(self.a.cle(command))

    def admitted(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(self.a.cle(command))


class OtherContainer(Base):
    def test_network_processes_and_devices_are_refused(self):
        self.refused(*(f"{start} {option} image-fictive" for start in CONTAINER_STARTS for option in OTHER_CONTAINER_OPTIONS))

    def test_with_a_global_option(self):
        self.refused("docker --context zz run --privileged image-fictive", "docker -H unix:///x run --net=container:other image-fictive")

    def test_a_plain_start_and_a_quoting_message_are_admitted(self):
        self.admitted("docker run --rm -e A=b -p 80:80 alpine",
                      "docker run --network bridge image-fictive", "docker create --network=name=bridge,alias=zz image-fictive", "git commit -m 'guard: docker run --privileged is refused'")


class DockerCopy(Base):
    def test_copy_is_refused_with_or_without_a_global_option(self):
        self.refused("docker cp other:/a /tmp/b", "docker container cp other:/a /tmp/b", "docker --context zz cp other:/a /tmp/b",
                     "docker --context=zz container cp other:/a /tmp/b", "docker -H unix:///x cp other:/a /tmp/b",
                     "docker compose cp db:/a /tmp/b", "docker compose -p autre cp db:/a /tmp/b",
                     "docker --context zz compose cp db:/a /tmp/b", "docker-compose -p autre cp db:/a /tmp/b")

    def test_the_host_copy_is_admitted(self):
        self.admitted("cp a b", "git commit -m 'guard: docker cp is refused'")


class NoIndex(Base):
    def test_diff_and_grep_with_no_index_are_refused(self):
        self.refused("git diff --no-index a b", "git diff --stat --no-index -- a b", "git -C docs diff --no-index a b",
                     "git grep --no-index motif", "git grep -l --no-index motif -- tools", "git -C docs grep -n --no-index motif")

    def test_diff_and_grep_without_it_are_admitted(self):
        self.admitted("git diff --stat main", "git grep -n motif -- tools", "git grep -n -e --no-index -- tools")


if __name__ == "__main__":
    unittest.main()
