"""The import refuses a ban missing from the setting (change jira-flow-forbidden-list-refusal, ticket R-1045). Invented bans SUPX and SUPY only; no real data.
Fake connection of test_derivation; here an insert completes the fictive list, as ON CONFLICT DO NOTHING does."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import psycopg

import test_derivation
from test_derivation import FausseConnexionDerivation, instantane, lancer, vivant

REFUSAL_EN = ("project bans in the database but not in the settings (forbidden_projects): {} (database: {}, settings: {}); "
              "nothing written; put the missing bans back in the settings")
UNREADABLE_EN = "list of project bans unreadable in the database: nothing written"


class Connection(FausseConnexionDerivation):
    unreadable = False

    def execute(self, sql, params=None):
        if self.unreadable and sql.lstrip().upper().startswith("SELECT") and "flow.forbidden_projects" in sql:
            raise psycopg.OperationalError("zzdetail")
        return super().execute(sql, params)

    def executemany(self, sql, lots):
        before = list(self.liste_interdits)
        super().executemany(sql, lots)
        if sql.startswith("INSERT INTO flow.forbidden_projects"):
            self.liste_interdits = sorted(set(before) | set(self.liste_interdits))


def connection(bans):
    return Connection([instantane("PRJA-1")], [vivant("PRJA-1", status="Done"), vivant("PRJA-2")], passage=(1, True),
                      visites=["PRJA-1"], liste_interdits=bans)


class ImportRefusal(unittest.TestCase):
    def run_import(self, setting, fake, *options):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "flux.yaml"
            path.write_text(f"forbidden_projects: {setting}\n", encoding="utf-8")
            with mock.patch.object(test_derivation, "REGLAGES_FICTIFS", path):
                code, output, error = lancer(*options, "--language", "en", connexion=fake)
        return code, output + error

    def assert_refused(self, *options):
        fake = connection(["SUPX", "SUPY"])
        code, output = self.run_import("[SUPX]", fake, *options)
        self.assertEqual(code, 6, output)
        self.assertIn(REFUSAL_EN.format(1, 2, 1), output)
        self.assertNotIn("SUPY", output)
        self.assertEqual((fake.ecritures, fake.valide), ([], 0))
        self.assertEqual(fake.liste_interdits, ["SUPX", "SUPY"])

    def test_import_refused(self):
        self.assert_refused()

    def test_dry_run_refused(self):
        self.assert_refused("--dry-run")

    def test_rebuild_refused(self):
        self.assert_refused("--rebuild")

    def test_rebuild_with_seed_refused(self):
        self.assert_refused("--rebuild", "--seed", "--apply")

    def test_import_completes_the_list(self):
        fake = connection(["SUPX"])
        code, output = self.run_import("[SUPX, SUPY]", fake)
        self.assertEqual(code, 0, output)
        self.assertEqual(fake.liste_interdits, ["SUPX", "SUPY"])
        self.assertFalse([s for s, _ in fake.ecritures if s.startswith("DELETE FROM flow.forbidden_projects")])

    def test_database_list_unreadable(self):
        fake = connection(["SUPX"])
        fake.unreadable = True
        code, output = self.run_import("[SUPX]", fake)
        self.assertEqual(code, 1, output)
        self.assertIn(UNREADABLE_EN, output)
        self.assertNotIn("zzdetail", output)
        self.assertEqual((fake.ecritures, fake.valide), ([], 0))


if __name__ == "__main__":
    unittest.main()
