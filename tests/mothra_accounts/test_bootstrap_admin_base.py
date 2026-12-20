"""
Tests de l'outil d'amorçage du premier administrateur de Mothra sur une base jetable (tâche 10.1, décisions L2 et L9).

    bash tools/dbtest.sh mothra_accounts        (passe de l'auteur : sans base jetable, ces tests sautent)

Une base pmzilla_test_<hex> migrée entièrement, supprimée en fin de test ; l'outil reçoit une connexion dont la session a pris le rôle de
stockage de Mothra (pmzilla_mothra), le seul qui écrit dans ce schéma : ses droits suffisent donc, et ses refus se voient. Identifiants inventés.
"""
from __future__ import annotations

import contextlib
import io
import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(RACINE / "tests" / "db"))
import mothra_accounts as outil  # noqa: E402
import test_db as base  # noqa: E402
from test_db import db  # noqa: E402

LISTE = "Bluthfield\n"


class AmorcageSurBaseJetable(unittest.TestCase):
    def setUp(self):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.url = base.url_vers(self.nom_base)
        self.ouvertes = []
        migration = self.ouvrir()
        db.migrer(migration, db.lister_migrations(db.DOSSIER_MIGRATIONS))
        migration.commit()
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        liste = Path(dossier.name) / "liste.txt"
        liste.write_text(LISTE, encoding="utf-8")
        patch = mock.patch.dict(os.environ, {"PMZILLA_LAB_SENSITIVE_NAMES": str(liste)})
        patch.start()
        self.addCleanup(patch.stop)

    def _supprimer(self):
        for c in self.ouvertes:
            with contextlib.suppress(Exception):
                c.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        self.admin.close()

    def ouvrir(self):
        c = db.connect(self.url, password=base.MOT_DE_PASSE)
        self.ouvertes.append(c)
        return c

    def connecter(self, **options):
        self.assertEqual(options, {"role": "pmzilla_mothra"})
        c = self.ouvrir()
        c.execute("SET ROLE pmzilla_mothra")        # la session de l'outil porte le rôle de stockage, comme sa vraie connexion
        c.commit()
        return c

    def lancer(self, *argv):
        sortie, erreur = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = outil.main(["bootstrap-admin", *argv], env={}, connecter=self.connecter)
        return code, sortie.getvalue(), erreur.getvalue()

    def lire(self, sql):
        return self.ouvrir().execute(sql).fetchall()

    def test_l_administrateur_et_ses_roles_sont_ecrits_puis_un_second_passage_est_refuse_sans_rien_changer(self):
        code, sortie, erreur = self.lancer("admin-a", "--role", "author")
        self.assertEqual((code, erreur), (0, ""))
        self.assertNotIn("admin-a", sortie)
        self.assertEqual(self.lire("SELECT id FROM mothra.users"), [("admin-a",)])
        self.assertEqual(sorted(self.lire("SELECT user_id, role FROM mothra.user_roles")), [("admin-a", "admin"), ("admin-a", "author")])
        code, sortie, erreur = self.lancer("admin-b", "--role", "reviewer")
        self.assertEqual((code, sortie), (3, ""))
        self.assertNotIn("admin-b", erreur)
        self.assertEqual(self.lire("SELECT id FROM mothra.users"), [("admin-a",)])
        self.assertEqual(len(self.lire("SELECT 1 FROM mothra.user_roles")), 2)

    def test_un_identifiant_refuse_n_ecrit_rien(self):
        code, sortie, erreur = self.lancer("bluthfield-a")
        self.assertEqual(code, 2)
        self.assertEqual(self.lire("SELECT id FROM mothra.users"), [])


if __name__ == "__main__":
    unittest.main()
