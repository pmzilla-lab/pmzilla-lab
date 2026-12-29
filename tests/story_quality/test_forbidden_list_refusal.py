"""The quality collection refuses a ban missing from the setting (change jira-flow-forbidden-list-refusal, ticket R-1045). Invented bans SUPX and SUPY only; no real data.

The completion of the `quality` list is tested on the throwaway database (test_magasin_base.py).
"""
import unittest

import psycopg

from aide_story_quality import REQUETE_A, EspaceCollecte, ticket

REFUSAL_EN = ("project bans in the database but not in the settings (forbidden_projects): {} (database: {}, settings: {}); "
              "nothing written; put the missing bans back in the settings")
UNREADABLE_EN = "list of project bans unreadable in the database: nothing written"


class QualityCollectionRefusal(EspaceCollecte):
    def setUp(self):
        super().setUp()
        self.faux.ajouter(REQUETE_A, ticket("ZZA-1"))

    def assert_nothing_read_or_stored(self):
        self.assertEqual(self.faux.brut, [])
        self.assertEqual((self.magasin.ecritures, self.magasin.elements), (0, {}))

    def test_refused_on_one_query(self):
        self.magasin.bans = ["SUPX", "SUPY"]
        code, output, error = self.lancer("collect", "--query", "alpha", "--language", "en")
        self.assertEqual(code, 6, output + error)
        self.assertIn(REFUSAL_EN.format(1, 2, 1), error)
        self.assertNotIn("SUPY", output + error)
        self.assert_nothing_read_or_stored()
        self.assertEqual(self.magasin.bans, ["SUPX", "SUPY"])

    def test_database_list_unreadable(self):
        self.magasin.bans_error = psycopg.OperationalError("zzdetail")
        code, output, error = self.lancer("collect", "--language", "en")
        self.assertEqual(code, 1, output + error)
        self.assertIn(UNREADABLE_EN, output + error)
        self.assertNotIn("zzdetail", output + error)
        self.assert_nothing_read_or_stored()


if __name__ == "__main__":
    unittest.main()
