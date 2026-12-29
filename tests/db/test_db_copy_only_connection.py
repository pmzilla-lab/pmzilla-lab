"""tools/db.py verifier-liste-interdite : jamais la vraie base, ni par défaut ni par son port ; refus avant mot de passe et connexion (aucune base)."""
import contextlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import db  # noqa: E402


@unittest.skipIf(db.psycopg is None, "psycopg absent")
class TestCopyOnlyConnection(unittest.TestCase):
    def run_command(self, env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("PMZILLA_LAB_DB_", "PG"))}
        out = io.StringIO()
        with mock.patch.dict(os.environ, clean | env, clear=True), \
                mock.patch.object(db, "lire_liste_interdite", return_value=("FICTA",)), \
                mock.patch.object(db, "lire_mot_de_passe", return_value="fake") as password, \
                mock.patch.object(db.psycopg, "connect", side_effect=db.psycopg.OperationalError("fake")) as opened, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = db.main(["verifier-liste-interdite"])
        return code, password, opened

    def test_refused_before_password_and_connection(self):
        url = "postgresql://postgres@127.0.0.1{}/pmzilla"
        for env in ({}, {db.VARIABLE_URL: url.format("")}, {db.VARIABLE_URL: url.format(":5432")},
                    {db.VARIABLE_URL: url.format(":55432"), "PMZILLA_LAB_DB_PORT": "55432"},
                    {db.VARIABLE_URL: url.format(":49153"), "PMZILLA_LAB_DB_PORT": "x"}):
            with self.subTest(env=env):
                code, password, opened = self.run_command(env)
                self.assertNotEqual(code, 0)
                password.assert_not_called()
                opened.assert_not_called()

    def test_copy_address_reaches_the_connection(self):
        _, _, opened = self.run_command({db.VARIABLE_URL: "postgresql://postgres@127.0.0.1:49153/pmzilla"})
        opened.assert_called()


if __name__ == "__main__":
    unittest.main()
