"""
Preuve sur base jetable que le port de la requête l'emporte sur celui de l'autorité (R-20261117-24, Q-C), pour libpq lui-même.

    uv run --with "psycopg[binary]" python -m unittest discover -s tests/db -v

Lancé seulement quand DBTEST_PORT est posé (par tools/dbtest.sh), sauté sinon comme les autres tests sur base jetable de ce dossier.
Garde-fou d'abord, sans aucune connexion : DBTEST_PORT de forme décimale simple et différent du port de la vraie base (5432) ; la garde
commune (base_jetable_disponible) refuse en plus un port de connexion configuré différent du repère. Puis une connexion psycopg DIRECTE,
sans db.connect ni garde, à l'adresse dont l'autorité vise le port 1 et dont la requête porte le port de la base jetable : elle réussit,
donc la requête l'emporte. Enfin db.verifier_url refuse cette même adresse. Aucune autre adresse, aucun autre port.
"""
import os
import unittest

import test_db as base          # noqa: E402  (même dossier)
from test_db import db          # noqa: E402


class PortDeLaRequeteLEmporte(unittest.TestCase):
    def setUp(self):
        self.repere = os.environ.get(base.VARIABLE_REPERE)
        if not self.repere:
            self.skipTest(base.MESSAGE_SAUT)
        # Garde-fou, sans aucune connexion : forme décimale simple et jamais le port de la vraie base.
        port = base._port_valide(self.repere)
        if port is None or port == base.PORT_STANDARD:
            self.fail("DBTEST_PORT n'est pas de forme décimale simple ou vise le port de la vraie base : aucune connexion tentée")
        if not base.BASE_DISPONIBLE:       # la garde commune refuse aussi un port de connexion configuré différent du repère
            self.skipTest(base.MESSAGE_SAUT)

    def adresse(self):
        return f"postgresql://postgres@127.0.0.1:1/pmzilla?port={self.repere}"

    def test_la_connexion_directe_reussit_donc_le_port_de_la_requete_l_emporte(self):
        with db.psycopg.connect(self.adresse(), password=base.MOT_DE_PASSE, connect_timeout=2) as connexion:
            self.assertEqual(connexion.execute("SELECT 1").fetchone()[0], 1)

    def test_verifier_url_refuse_la_meme_adresse(self):
        with self.assertRaises(db.ErreurBase):
            db.verifier_url(self.adresse())


if __name__ == "__main__":
    unittest.main()
