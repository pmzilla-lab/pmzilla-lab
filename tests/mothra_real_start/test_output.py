"""Nothing secret in a file; lines of the server that are shown; address; the three Jira filters (task 1.1, rows of the Tests table)."""
import subprocess
import unittest

from fixtures import KEY, Lab

# An identifier of this test alone: the process search covers the whole machine, where the text of a running pass carries the usual one.
IDENTIFIER = "lead-temoin-857"
SECRETS = ("<secret-temoin>", "<secret-stockage-temoin>", IDENTIFIER, KEY)
COLLISION = "Mothra: two teams give the same identifier, the sheet routes are not served."


def filters(start, end):
    head = '((project = AAA) OR (project = BBB)) AND project not in ("ZZZ") AND '
    return (head + 'issuetype in ("Bug") AND created >= "%s" AND created < "%s"' % (start, end),
            head + 'issuetype in ("Bug") AND statusCategory = Done AND resolved >= "%s" AND resolved < "%s"' % (start, end),
            head + 'issuetype in ("Story", "Task") AND statusCategory = Done AND resolved >= "%s" AND resolved < "%s"' % (start, end))


class Secrets(Lab):
    def test_nothing_in_the_journal_the_files_or_the_process_arguments(self):
        run = self.serve(identifier=IDENTIFIER)
        self.assertEqual(self.record("server.json")["env"]["MOTHRA_ADMIN_USER"], IDENTIFIER)
        processes = subprocess.run(["ps", "-ax", "-o", "command"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(self.stop(run), 0, run.all)
        self.assertIn(KEY, run.tty)
        written = b"".join(path.read_bytes() for path in self.written_files())
        arguments = self.record("server.json")["argv"] + self.record("npm.json")["argv"]
        for secret in SECRETS:
            self.assertNotIn(secret, run.journal)
            self.assertNotIn(secret, processes)
            self.assertNotIn(secret, " ".join(arguments))
            self.assertNotIn(secret.encode(), written)
        for secret in SECRETS[:3]:
            self.assertNotIn(secret, run.tty)

    def test_server_output_is_discarded_but_for_the_closed_list(self):
        self.behave(stderr=[COLLISION, "error 4242 team-temoin"])
        run = self.serve()
        run.wait_for(lambda: COLLISION in run.all, "the collision line")
        self.stop(run)
        self.assertNotIn("4242", run.all)
        self.assertNotIn("team-temoin", run.all)

    def test_database_stopped_shows_the_refusal_and_starts_no_database(self):
        self.assert_server_refusal("mothra: refused (DATABASE_UNAVAILABLE)", 6)
        for name in ("docker", "colima"):
            self.assertFalse((self.fake / (name + ".called")).exists(), name)

    def test_account_that_is_not_administrator(self):
        self.assert_server_refusal("mothra: refused (ADMIN_UNKNOWN)", 4)

    def test_general_failure_is_shown(self):
        self.assert_server_refusal("mothra: failed", 1)

    def test_names_list_refused_by_the_server(self):
        self.assert_server_refusal("mothra: refused (SETTING_INVALID) MOTHRA_SENSITIVE_NAMES_FILE", 5)

    def assert_server_refusal(self, line, code):
        self.behave(stderr=[line], exit=code)
        run = self.start(["--vraie-base"])
        self.type_identifier(run, "lead-a")
        self.assertEqual(run.wait(), 5, run.all)
        self.assertIn(line, run.all)

    def test_browser_is_not_opened(self):
        run = self.serve()
        self.stop(run)
        self.assertFalse((self.fake / "open.called").exists())


class Notice(Lab):
    def test_notice_says_what_is_read_and_that_only_buttons_write(self):
        run = self.serve()
        self.assertIn("Le serveur va lire les vues agrégées et les listes de noms.", run.all)
        self.assertIn("Ne clique pas sur « En faire une fiche ».", run.all)
        self.stop(run)
        self.assertIn("Mothra est arrêté.", run.all)


class Filters(Lab):
    def assert_filters(self, day, start, end):
        self.day = day
        run = self.serve()
        self.stop(run)
        for expected in filters(start, end):
            self.assertIn(expected, run.tty)
        return run

    def test_several_collection_queries_on_28_december(self):
        self.assert_filters("2026-12-28", "2026-07-01", "2026-10-01")

    def test_quarter_change_on_2_january(self):
        self.assert_filters("2027-01-02", "2026-10-01", "2027-01-01")

    def test_filters_stay_out_of_every_file(self):
        run = self.assert_filters("2026-12-28", "2026-07-01", "2026-10-01")
        arguments = self.record("server.json")["argv"] + self.record("npm.json")["argv"]
        self.assertNotIn("AAA", run.journal)
        self.assertNotIn("AAA", " ".join(arguments))
        for path in self.written_files():
            self.assertNotIn(b"AAA", path.read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
