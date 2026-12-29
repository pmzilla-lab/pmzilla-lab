"""The history collection refuses a ban missing from the setting (change jira-flow-forbidden-list-refusal, ticket R-1045). Invented bans SUPX and SUPY only; no real data.

    bash tests/run_all.sh history_jira
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aide_historique as aide  # noqa: E402

REFUSAL_EN = ("project bans in the database but not in the settings (forbidden_projects): {} (database: {}, settings: {}); "
              "nothing written; put the missing bans back in the settings")
UNREADABLE_EN = "list of project bans unreadable in the database: nothing written"


class HistoryCollectionRefusal(aide.Base):
    def setUp(self):
        super().setUp()
        self.ecrire_reglages("scopes", garde=["scope_projects: [PRJA]", "forbidden_projects: [SUPX]"])
        self.faux.ajouter("PRJA-1")
        self.ecrire_export([("PRJA-1", "Story", "Equipe Test", False)])

    def collect(self, *options):
        with mock.patch.object(self.magasin, "enregistrer", wraps=self.magasin.enregistrer) as written:
            code, output = self.lancer("collect", "--language", "en", *options)
        return code, output, written

    def test_refused_with_nothing_to_query(self):
        self.magasin.stock["PRJA-1"]["a_historique"] = True
        self.magasin.bans = ["SUPX", "SUPY"]
        code, output, written = self.collect()
        self.assertEqual(code, 6, output)
        self.assertIn(REFUSAL_EN.format(1, 2, 1), output)
        self.assertNotIn("SUPY", output)
        self.assertEqual(self.faux.brut, [])
        written.assert_not_called()

    def test_refused_in_strict_mode(self):
        self.magasin.bans = ["SUPX", "SUPY"]
        code, output, written = self.collect("--strict")
        self.assertEqual(code, 6, output)
        self.assertEqual(self.faux.brut, [])
        written.assert_not_called()
        self.assertFalse(self.magasin.stock["PRJA-1"]["a_historique"])

    def test_database_list_unreadable(self):
        self.magasin.bans_error = psycopg.OperationalError("zzdetail")
        code, output, written = self.collect()
        self.assertEqual(code, 1, output)
        self.assertIn(UNREADABLE_EN, output)
        self.assertNotIn("zzdetail", output)
        self.assertEqual(self.faux.brut, [])
        written.assert_not_called()


if __name__ == "__main__":
    unittest.main()
