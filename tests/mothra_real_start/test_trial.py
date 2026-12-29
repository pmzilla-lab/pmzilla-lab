"""Trial form on the throwaway database, with a fake server (task 1.2, finding 1 of the review; P8: a session's marker reaches the server as 1)."""
import unittest

from fixtures import Lab


class Marker(Lab):
    def trial(self, **extra):
        run = self.serve(["--base-jetable"], env=self.trial_environment(**extra))
        env = self.record("server.json")["env"]
        self.assertEqual(self.stop(run), 0, run.all)
        return env

    def assert_session(self, env):
        self.assertEqual(env.get("CLAUDECODE"), "1")
        lists = str(self.workspace / "mothra/server/test/listes")
        for name in ("MOTHRA_SENSITIVE_NAMES_FILE", "MOTHRA_TEAM_NAMES_FILE"):
            if name in env:
                self.assertTrue(env[name].startswith(lists + "/"), name)
        self.assertIn("MOTHRA_SENSITIVE_NAMES_FILE", env)

    def test_session_marker_reaches_the_server_with_the_fictitious_lists(self):
        self.assert_session(self.trial(CLAUDECODE="1"))

    def test_empty_marker_reaches_the_server_as_1(self):
        self.assert_session(self.trial(CLAUDECODE=""))

    def test_names_lists_of_the_caller_are_not_passed_on(self):
        env = self.trial(CLAUDECODE="1", MOTHRA_SENSITIVE_NAMES_FILE=str(self.workspace / "Flux-Lab/noms-sensibles.txt"),
                         MOTHRA_TEAM_NAMES_FILE=str(self.workspace / "Flux-Lab/equipes-lisibles.yaml"))
        self.assert_session(env)


class Trial(Lab):
    def test_trial_uses_the_synthetic_dataset_and_the_declared_port_without_the_branch_checks(self):
        self.git("checkout", "-q", "-b", "other")
        self.put("mothra/package.json", "{}\n")
        run = self.serve(["--base-jetable"], env=self.trial_environment())
        env = self.record("server.json")["env"]
        self.assertEqual(self.stop(run), 0, run.all)
        self.assertEqual(env["MOTHRA_DATASET"], "synthetic")
        self.assertEqual(env.get("DBTEST_PORT"), str(self.trial_port()))
        self.assertNotIn("CLAUDECODE", env)
        self.assertFalse((self.fake / "security.log").exists(), "the trial read the keychain")
        self.assertNotIn("#key=", run.all)

    def test_trial_aimed_at_another_database_is_refused(self):
        undeclared = self.trial_environment()
        del undeclared["DBTEST_PORT"]
        cases = {"no port declared": undeclared,
                 "standard port": self.trial_environment(DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432"),
                 "another connection port": self.trial_environment(PMZILLA_LAB_DB_PORT="5432")}
        for label, env in cases.items():
            with self.subTest(label):
                self.assert_refused(["--base-jetable"], 3, "essai refusé : base jetable seulement", env)


if __name__ == "__main__":
    unittest.main()
