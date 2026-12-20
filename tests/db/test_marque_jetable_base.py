"""
Change test-strategy-test-database-mark (scénarios « Throwaway container accepted » et « Database without the mark refused ») : la règle de tools/db.py sur la vraie base jetable de
`dbtest`. Sauté hors `dbtest` (la garde base_jetable_disponible, comme tests/db/test_db.py) ; ne tourne que sur le conteneur jetable de tools/dbtest.sh, jamais sur la base réelle
ni sur la copie de répétition.

    bash tools/dbtest.sh marque_jetable   (par l'enveloppe gestes.sh dbtest, jamais directement)

  1. avec les variables que dbtest donne (DBTEST_PORT, PMZILLA_LAB_DB_PORT, mot de passe), la règle n'refuse pas la base `pmzilla` du conteneur (la marque posée par dbtest.sh) ;
  2. une base pmzilla_test_<hex> créée sur le même conteneur sans la marque est refusée par la règle (même port, adresse sur cette base) ; supprimée en tearDown.
Rouges avant le code sous dbtest : 1 (aucune marque posée, la règle ne lit rien).
"""
import os
import secrets
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garde_base_jetable import base_jetable_disponible  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import db  # noqa: E402

BASE_DISPONIBLE = base_jetable_disponible()
# Lu une seule fois à l'import : les tests de test_db.py, qui passent avant, ne doivent pas pouvoir retirer le mot de passe de dbtest.
MOT_DE_PASSE = os.environ.get("PMZILLA_LAB_DB_PASSWORD")


@unittest.skipUnless(BASE_DISPONIBLE, "pas de base jetable (dbtest) : suite sautée")
class LaRegleSurLaBaseJetable(unittest.TestCase):
    def test_la_base_du_conteneur_jetable_est_acceptee(self):
        env = dict(os.environ)
        env.pop(db.VARIABLE_URL, None)
        env["PMZILLA_LAB_DB_PASSWORD"] = MOT_DE_PASSE
        self.assertFalse(db.base_jetable_refusee(env), "la marque posée par dbtest.sh est lue dans la base pmzilla du conteneur")

    def test_une_base_sans_la_marque_sur_le_meme_conteneur_est_refusee(self):
        nom = "pmzilla_test_" + secrets.token_hex(6)
        env = dict(os.environ)
        port = env["PMZILLA_LAB_DB_PORT"]
        env[db.VARIABLE_URL] = f"postgresql://postgres@127.0.0.1:{port}/{nom}"
        env["PMZILLA_LAB_DB_PASSWORD"] = MOT_DE_PASSE
        # Mot de passe de la base jetable donné par dbtest (jamais le Trousseau : il porterait le superutilisateur de la base réelle).
        with db.connect(dbname="postgres", password=MOT_DE_PASSE, autocommit=True) as admin:
            admin.execute(f'CREATE DATABASE "{nom}"')
            try:
                self.assertTrue(db.base_jetable_refusee(env), "sans la marque, même port, la base est refusée")
            finally:
                admin.execute(f'DROP DATABASE IF EXISTS "{nom}" WITH (FORCE)')


if __name__ == "__main__":
    unittest.main()
