"""Readiness checks, identifier, passwords and settings (task 1.1)."""
import unittest

from fixtures import FLUX, Lab, listening

WITNESS = "TEMOIN"


class Readiness(Lab):
    def test_modified_file_and_missing_dependencies_give_one_line_each(self):
        self.put("mothra/package.json", "{}\n")
        (self.workspace / "mothra/node_modules/.package-lock.json").unlink()
        (self.workspace / "mothra/node_modules").rmdir()
        run = self.assert_refused(["--vraie-base"], 78)
        self.assertEqual(run.all.count("pas encore prêt : "), 2, run.all)
        self.assertIsNone(self.record("npm.json"), "a process was started")

    def test_branch_other_than_main_is_not_ready(self):
        self.git("checkout", "-q", "-b", "other")
        self.assert_refused(["--vraie-base"], 78, "pas encore prêt : ")

    def test_second_start_while_the_first_runs(self):
        first = self.serve()
        record = self.record("server.json")
        second = self.start(["--vraie-base"])
        self.assertEqual(second.wait(), 78, second.all)
        self.assertIn("pas encore prêt : le port est déjà utilisé", second.all)
        self.assertEqual(self.record("server.json")["pid"], record["pid"])
        self.assertTrue(listening(self.port))
        self.assertEqual(self.stop(first), 0)

    def test_started_from_the_home_folder(self):
        run = self.serve(cwd=self.home)
        self.assertEqual(self.stop(run), 0, run.all)

    def test_pages_are_rebuilt_before_the_server_starts(self):
        run = self.serve()
        self.assertEqual(self.record("npm.json")["argv"], ["run", "build"])
        self.assertEqual(self.record("server.json")["page"], "new page")
        self.stop(run)

    def test_build_has_no_secret_in_its_environment(self):
        run = self.serve()
        env = self.record("npm.json")["env"]
        self.assertEqual([n for n, v in env.items() if "PASSWORD" in n or "secret" in v], [])
        self.stop(run)

    def test_build_failure_stops_before_any_password(self):
        self.behave(npm_exit=1)
        run = self.start(["--vraie-base"])
        self.type_identifier(run, "admin-a")
        self.assertEqual(run.wait(), 5, run.all)
        self.assertIn("construction des pages en échec", run.all)
        self.assert_nothing_opened()


class Identifier(Lab):
    def test_malformed_identifier_is_not_repeated_and_reads_no_password(self):
        run = self.start(["--vraie-base"])
        self.type_identifier(run, "Admin A")
        self.assertEqual(run.wait(), 2, run.all)
        self.assertIn("identifiant mal formé", run.all)
        self.assertNotIn("Admin A", run.all)
        self.assert_nothing_opened()

    def test_empty_identifier_starts_without_administrator_and_says_so(self):
        run = self.serve(identifier="")
        self.assertIn("démarrage sans administrateur", run.all)
        self.assertFalse(self.record("server.json")["env"].get("MOTHRA_ADMIN_USER"))
        self.stop(run)

    def test_typed_identifier_reaches_the_server(self):
        run = self.serve()
        self.assertEqual(self.record("server.json")["env"]["MOTHRA_ADMIN_USER"], "admin-a")
        self.assertNotIn("démarrage sans administrateur", run.all)
        self.stop(run)


class Passwords(Lab):
    def test_missing_password_starts_no_server(self):
        for service in ("pmzilla-lab-db-pmzilla_mothra_views", "pmzilla-lab-db-pmzilla_mothra"):
            with self.subTest(service=service):
                self.behave(missing=[service])
                run = self.start(["--vraie-base"])
                self.type_identifier(run, "admin-a")
                self.assertEqual(run.wait(), 4, run.all)
                self.assertIn("mot de passe absent du Trousseau", run.all)
                self.assertIsNone(self.record("server.json"))

    def test_server_receives_passwords_by_descriptors_and_a_closed_environment(self):
        run = self.serve(env=self.environment(SOMETHING_ELSE="x"))
        record = self.record("server.json")
        env = record["env"]
        self.assertEqual(sorted(record["passwords"].values()), ["<secret-stockage-temoin>", "<secret-temoin>"])
        self.assertEqual([n for n, v in env.items() if "secret" in v], [])
        self.assertNotIn("SOMETHING_ELSE", env)
        self.assertNotIn("CLAUDECODE", env)
        self.assertEqual(env["MOTHRA_DATASET"], "real")
        self.assertEqual(env["MOTHRA_HOST"], "127.0.0.1")
        self.assertEqual(env["MOTHRA_SHOW_TEAM_NAMES"], "false")
        self.assertEqual(env["MOTHRA_PORT"], str(self.port))
        self.stop(run)


class Settings(Lab):
    def assert_settings_refused(self, text):
        self.put("Flux-Lab/flux.yaml", text)
        run = self.start(["--vraie-base"])
        run.wait_for(lambda: run.poll() is not None or run.echo_off(), "an answer")
        if run.poll() is None:
            run.type("admin-a\n")
        self.assertEqual(run.wait(), 78, run.all)
        self.assertIn("pas encore prêt : réglages de flux incomplets", run.all)
        self.assertIsNone(self.record("server.json"))
        return run

    def test_missing_query_forbidden_projects_or_defect_types(self):
        for key in ("jql_exports:", "forbidden_projects:", "defect_types:"):
            with self.subTest(key=key):
                lines = FLUX.splitlines()
                kept, skipping = [], False
                for line in lines:
                    skipping = line.startswith(key) or (skipping and line.startswith(" "))
                    if not skipping:
                        kept.append(line)
                self.assert_settings_refused("\n".join(kept) + "\n")

    def test_messages_of_the_settings_reader_are_held(self):
        """P9: nothing of flux_config (message, trace) reaches the terminal or the journal; a witness project never appears."""
        cases = {
            "broken yaml": FLUX + "other: [%s\n" % WITNESS,
            "retired block": FLUX + "boards: [%s]\n" % WITNESS,
            "unreadable forbidden list": FLUX.replace("[ZZZ]", WITNESS + "-1 not a list"),
            "wrong defect types": FLUX.replace("[Bug]", WITNESS),
            "duplicated key": FLUX + "defect_types: [%s]\n" % WITNESS,
        }
        for label, text in cases.items():
            with self.subTest(label):
                run = self.assert_settings_refused(text)
                for forbidden in (WITNESS, "Traceback", "flux.yaml"):
                    self.assertNotIn(forbidden, run.all)
                for path in self.written_files():
                    self.assertNotIn(WITNESS.encode(), path.read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
