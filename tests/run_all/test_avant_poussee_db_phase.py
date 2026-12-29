"""
Phase `base` of the pre-push run (change test-strategy-run-db-suites, design D2 to D5): the touched database tests are played through tools/dbtest.sh, and a test
skipped for want of a database is never green. Fake root (aide_avant_poussee.py), fake selector, fake tools/dbtest.sh that calls the COPIED launcher as the real
one does; no Docker, no database.

    python3 -m unittest discover -s tests/run_all -p 'test_avant_poussee_db_phase.py' -v
"""
import json
import unittest

from aide_avant_poussee import RACINE_DEPOT, DepotFaux
from test_avant_poussee_npm import CACHE, FAUX_NPM, VERROU, VERSION

SKIP = "base jetable absente (lancer bash tools/dbtest.sh)"

FAKE_DBTEST = """#!/bin/bash
SUITES_PAR_DEFAUT=(db flow_store)
root=$(cd "$(dirname "$0")/.." && pwd)
[ $# -gt 0 ] || set -- "${SUITES_PAR_DEFAUT[@]}"
printf 'args=%s\\n' "$*" >> "$FAKE_DBTEST_LOG"
printf 'claudecode=%s\\n' "${CLAUDECODE-absent}" >> "$FAKE_DBTEST_LOG"
if [ "${FAKE_DBTEST_MODE:-db}" = down ]; then echo 'Docker ne répond pas'; exit 2; fi
rc=0
for name in "$@"; do
  if [ "${FAKE_DBTEST_MODE:-db}" = nodb ]; then bash "$root/tests/run_all.sh" "$name" || rc=1
  else DBTEST_PORT=55432 bash "$root/tests/run_all.sh" "$name" || rc=1; fi
done
exit $rc
"""


def fake_selector(chosen, base_names, code=0):
    """--base-tests prints the names; --range prints one line per chosen suite. code 2: the selector cannot answer."""
    return ("import sys\n"
            f"if {code} == 2: sys.exit(2)\n"
            "if '--base-tests' in sys.argv:\n"
            f"    for n in {list(base_names)!r}: print(n)\n"
            "else:\n"
            f"    for n in {list(chosen)!r}: print(f'select_suites : {{n}} : file x')\n")


def db_test(name, journal, body="pass", skips=1):
    """A suite file: the first `skips` tests need the throwaway database; each run is noted with its presence."""
    text = ("import os, unittest\n"
            f"JOURNAL = {str(journal)!r}\n"
            "class T(unittest.TestCase):\n")
    for i in range(skips):
        text += (f"    @unittest.skipUnless(os.environ.get('DBTEST_PORT'), {SKIP!r})\n"
                 f"    def test_db{i}(self):\n"
                 f"        open(JOURNAL, 'a').write('{name} played\\n')\n"
                 f"        {body}\n")
    text += "    def test_plain(self):\n        pass\n"
    return text


class DbPhaseBase(DepotFaux):
    def setUp(self):
        super().setUp()
        self.played = self.base / "played.log"
        self.dbtest_log = self.base / "dbtest.log"
        self.ecrire("tests/db/test_a.py", db_test("test_a", self.played))
        self.ecrire("tests/db/test_b.py", db_test("test_b", self.played))
        self.ecrire("tests/flow_store/test_x.py", db_test("test_x", self.played))
        self.ecrire("tools/dbtest.sh", FAKE_DBTEST)
        self.set_selector(("db",), ("db--test_a",))

    def set_selector(self, chosen, names, code=0):
        self.ecrire("tools/select_suites.py", fake_selector(("secret_scan", "identifiants_personnels", *chosen), names, code))
        self.commit()

    def commit(self):
        if self.git("status", "--porcelain"):
            self.valider("fixture")

    def run_push(self, **variables):
        return self.lancer("--avant-poussee", FAKE_DBTEST_LOG=str(self.dbtest_log), **variables)

    def dbtest_calls(self):
        lines = self.dbtest_log.read_text().splitlines() if self.dbtest_log.exists() else []
        return [l[len("args="):] for l in lines if l.startswith("args=")]

    def played_names(self):
        return self.played.read_text().splitlines() if self.played.exists() else []

    def assert_verdict(self, result, verdict):
        self.assertEqual(result.returncode, 0 if verdict == "vert" else 1, result.stdout + result.stderr)
        self.assertEqual(self.releve()["verdict"], verdict, result.stdout)


class DbPhase(DbPhaseBase):
    def test_touched_test_file_is_played_alone(self):
        result = self.run_push()
        self.assertEqual(self.dbtest_calls(), ["db--test_a"], result.stdout)
        self.assertEqual(self.played_names(), ["test_a played"])
        lines = result.stdout.splitlines()
        self.assertIn("run_all : tests de base touchés : db--test_a", lines, result.stdout)
        self.assertIn("run_all : tests de base non touchés, laissés à la nuit : db", lines, result.stdout)
        self.assert_verdict(result, "vert")

    def test_touched_test_red_on_the_database_is_red_and_not_inherited(self):
        self.ecrire("tests/db/test_a.py", db_test("test_a", self.played, body="self.fail('wrong')"))
        self.commit()
        result = self.run_push()
        self.assert_verdict(result, "rouge")
        self.assertFalse(self.releve().get("heritees"), result.stdout)

    def test_no_touched_database_test(self):
        self.set_selector(("db",), ())
        result = self.run_push()
        self.assertIn("run_all : tests de base touchés : aucun", result.stdout.splitlines(), result.stdout)
        self.assertEqual(self.dbtest_calls(), [])
        self.assert_verdict(result, "vert")

    def test_doubtful_selection_plays_the_default_list_whole(self):
        self.set_selector(("db",), (), code=2)
        result = self.run_push()
        self.assertEqual(self.dbtest_calls(), ["db flow_store"], result.stdout)
        self.assertEqual(sorted(self.played_names()), ["test_a played", "test_b played", "test_x played"], result.stdout)

    def test_run_launched_by_a_session_calls_the_script_without_the_session_variable(self):
        result = self.run_push(session="1")
        self.assertIn("claudecode=absent", self.dbtest_log.read_text() if self.dbtest_log.exists() else "", result.stdout)
        self.assertEqual(self.played_names(), ["test_a played"])

    def test_the_phase_is_not_cut_at_the_time_cap(self):
        self.ecrire_durees({"db": 500})
        result = self.run_push(RUN_ALL_PLAFOND_S="1")
        self.assertEqual(self.dbtest_calls(), ["db--test_a"], result.stdout)

    def test_time_added_to_the_run_is_in_the_per_suite_durations(self):
        result = self.run_push()
        path = self.donnees / "ci" / "avant-poussee-suites" / f"{self.arbre()}.json"
        entries = [e for e in json.loads(path.read_text(encoding="utf-8"))["suites"] if e["phase"] == "base"]
        self.assertEqual([e["suite"] for e in entries], ["db"], result.stdout)
        self.assertGreaterEqual(entries[0]["duree_s"], 0)
        self.assertEqual(self.releve()["format"], 2)


class NotChosen(DbPhaseBase):
    """A touched database test is never dropped in silence, even when its suite is not in the chosen list."""

    def assert_played_or_red(self, name):
        self.set_selector(("db",), (name,))
        result = self.run_push()
        self.assertNotIn("run_all : tests de base touchés : aucun", result.stdout.splitlines(), result.stdout)
        played = name in " ".join(self.dbtest_calls()).split()
        self.assertTrue(played or self.releve()["verdict"] == "rouge", f"{name} neither played nor red\n{result.stdout}")

    def test_touched_suite_outside_the_chosen_list(self):
        self.assert_played_or_red("mothra")

    def test_touched_file_outside_the_chosen_list(self):
        self.assert_played_or_red("mothra--roles")

    def test_whole_suite_db_is_played_although_db_is_not_chosen(self):   # coverage of the existing exception: green
        self.set_selector((), ("db",))
        result = self.run_push()
        self.assertEqual(self.dbtest_calls(), ["db"], result.stdout)


class NotPlayed(DbPhaseBase):
    def test_skipped_although_the_phase_ran(self):
        self.ecrire("tests/db/test_a.py", db_test("test_a", self.played, skips=2))
        self.commit()
        result = self.run_push(FAKE_DBTEST_MODE="nodb")
        self.assertIn("run_all : non joué : db--test_a : 2 test(s) sauté(s) faute de base", result.stdout.splitlines(), result.stdout)
        self.assert_verdict(result, "rouge")

    def test_throwaway_database_not_started_or_container_already_present(self):
        # The script gives the same exit 2 for a silent Docker and for an existing container; the launcher itself never calls Docker.
        docker_log = self.base / "docker.log"
        (self.base / "bin" / "docker").write_text(f"#!/bin/bash\necho \"$*\" >> {docker_log}\n")
        (self.base / "bin" / "docker").chmod(0o755)
        result = self.run_push(FAKE_DBTEST_MODE="down")
        self.assertIn("run_all : non joué : db--test_a : base jetable non démarrée (code 2)", result.stdout.splitlines(), result.stdout)
        self.assert_verdict(result, "rouge")
        self.assertFalse(docker_log.exists())

    def test_intended_skip_is_not_a_non_played_test(self):
        self.ecrire("tests/db/test_a.py", db_test("test_a", self.played)
                    + "class U(unittest.TestCase):\n    @unittest.skip('uv absent')\n    def test_u(self):\n        pass\n")
        self.commit()
        result = self.run_push()
        self.assertEqual(self.dbtest_calls(), ["db--test_a"], result.stdout)
        self.assertNotIn("non joué", result.stdout)
        self.assert_verdict(result, "vert")


FAKE_NODE = """#!/bin/bash
if [ "$1" = --version ]; then echo v%s; exit 0; fi
printf 'cwd=%%s args=%%s\\n' "$PWD" "$*" >> "$FAKE_NODE_LOG"
printf 'TAP version 13\\nok 1 - reads roles # SKIP DBTEST_PORT absent : pas de base jetable\\n1..1\\n# tests 1\\n# pass 0\\n# fail 0\\n# cancelled 0\\n# skipped 1\\n# todo 0\\n'
""" % VERSION


class NpmFile(DbPhaseBase):
    """One file of the npm suite (design D4): node --test --test-concurrency=1 test/db/<file>.test.ts in mothra/server."""

    def setUp(self):
        super().setUp()
        self.node_log = self.base / "node.log"
        for name in ("npm_lock_check.py", "npm_ci_conditions.py"):
            self.ecrire(f"tools/{name}", (RACINE_DEPOT / "tools" / name).read_text(encoding="utf-8"))
        self.ecrire("mothra/package-lock.json", json.dumps(VERROU))
        self.ecrire("mothra/.node-version", VERSION + "\n")
        self.ecrire("mothra/server/test/db/roles.test.ts", "// fixture\n")
        self.ecrire(".gitignore", "__pycache__/\nnode_modules/\ntools/ci_appels\n")
        for name, text in (("node", FAKE_NODE), ("npm", FAUX_NPM)):
            (self.base / "bin" / name).write_text(text)
            (self.base / "bin" / name).chmod(0o755)
        self.set_selector(("mothra",), ("mothra--roles",))
        modules = self.racine / "mothra" / "node_modules"
        (modules / "a").mkdir(parents=True)
        (modules / "a" / "package.json").write_text("{}")
        (modules / ".package-lock.json").write_text(CACHE)
        self.npm_env = {"RUN_ALL_SUITES_NPM": "mothra:mothra", "RUN_ALL_ROOT": str(self.racine), "FAKE_NODE_LOG": str(self.node_log),
                        "FAUX_NPM_JOURNAL": str(self.base / "npm.log")}

    def node_calls(self):
        return self.node_log.read_text().splitlines() if self.node_log.exists() else []

    def test_only_the_named_file_runs_on_the_throwaway_database(self):
        result = self.lancer("mothra--roles", session=None, DBTEST_PORT="55432", **self.npm_env)
        self.assertEqual(self.node_calls(), [f"cwd={self.racine.resolve()}/mothra/server args=--test --test-concurrency=1 test/db/roles.test.ts"], result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_name_stays_unknown_outside_the_throwaway_database(self):   # regression guard: green before the code
        result = self.lancer("mothra--roles", session=None, **self.npm_env)
        self.assertEqual(result.returncode, 5, result.stdout)
        self.assertEqual(self.node_calls(), [])

    def test_skip_reason_of_the_npm_suite(self):
        result = self.run_push(session=None, **self.npm_env)
        self.assertIn("run_all : non joué : mothra--roles : 1 test(s) sauté(s) faute de base", result.stdout.splitlines(), result.stdout)
        self.assert_verdict(result, "rouge")


if __name__ == "__main__":
    unittest.main()
