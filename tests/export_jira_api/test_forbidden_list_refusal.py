"""The export refuses a ban missing from the setting (change jira-flow-forbidden-list-refusal, ticket R-1045). Invented bans SUPX and SUPY only; no real data.
Fake Jira server and in-memory store: `forbidden_bans()` of the store gives the `flow` list of the database."""
import copy
import unittest

import psycopg

from test_export_jira_api import TICKETS, Base

REFUSAL_EN = ("project bans in the database but not in the settings (forbidden_projects): {} (database: {}, settings: {}); "
              "nothing written; put the missing bans back in the settings")
UNREADABLE_EN = "list of project bans unreadable in the database: nothing written"
SCOPE = "scope_projects: [PRJA]\n"


class ExportRefusal(Base):
    def setUp(self):
        super().setUp()
        self.faux.tickets = {"PRJA-1": copy.deepcopy(TICKETS["ABC-1"])}
        self.settings()

    def settings(self, guard=SCOPE + "forbidden_projects: [SUPX]\n"):
        self.ecrire_reglages("jql_export: project = PRJA\n", garde=guard)

    def assert_nothing_read_or_written(self):
        self.assertEqual(self.faux.brut, [])
        self.assertEqual((self.magasin.passages, self.magasin.instantanes), ([], []))

    def test_export_refused_before_jira(self):
        self.magasin.bans = ["SUPX", "SUPY"]
        code, output = self.lancer("export", "--language", "en")
        self.assertEqual(code, 6, output)
        self.assertIn(REFUSAL_EN.format(1, 2, 1), output)
        self.assertNotIn("SUPY", output)
        self.assert_nothing_read_or_written()
        self.assertEqual(self.magasin.bans, ["SUPX", "SUPY"])

    def test_export_with_the_same_bans(self):
        self.magasin.bans = ["SUPX"]
        code, output = self.lancer("export", "--language", "en")
        self.assertEqual(code, 0, output)
        self.assertEqual([i["issue_key"] for i in self.magasin.instantanes], ["PRJA-1"])

    def test_database_list_unreadable(self):
        self.magasin.bans_error = psycopg.OperationalError("zzdetail")
        code, output = self.lancer("export", "--language", "en")
        self.assertEqual(code, 1, output)
        self.assertIn(UNREADABLE_EN, output)
        self.assertNotIn("zzdetail", output)
        self.assert_nothing_read_or_written()

    def test_setting_missing(self):
        self.settings(SCOPE)
        self.magasin.bans = ["SUPX"]
        code, output = self.lancer("export", "--language", "en")
        self.assertEqual(code, 6, output)
        self.assertIn("Jira request refused: setting missing, empty or unreadable (forbidden_projects)", output)
        self.assertNotIn("project bans in the database", output)

    def test_ban_removed_or_corrected_in_the_setting(self):
        self.magasin.bans = ["SUPX", "SUPY"]
        for _ in range(2):
            code, output = self.lancer("export", "--language", "en")
            self.assertEqual(code, 6, output)
            self.assertIn(REFUSAL_EN.format(1, 2, 1), output)
        self.assertEqual(self.magasin.bans, ["SUPX", "SUPY"])


if __name__ == "__main__":
    unittest.main()
