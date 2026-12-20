"""
Passe de nuit avancee du 17/12 (argus-couverture.md N3 ; Argus H-3 : tester le repli plutot que le retirer, une defense en profondeur sur un chemin de donnees reelles) : le repli en shell de la garde de base du
lancement (tests/run_all.sh : schema, #, virgule ou ? dans l'autorite, @ apres l'autorite) refuse seul. Le test remplace tools/db.py de la fausse racine par une copie dont verifier_url accepte tout : seul
le repli shell peut alors refuser ; code 3, ligne de garde, aucune suite lancee, aucun releve. Un temoin montre que l'adresse propre n'est pas refusee dans ce meme montage.

    python3 -m unittest discover -s tests/run_all -v

Meme fausse racine jetable que test_avant_poussee_base_url.py ; doublures seulement, aucune base, jamais le port 5432 joint.
"""
import unittest

from aide_avant_poussee import DepotFaux, suite_tracee

LIGNE_GARDE = "run_all : base visée autre que la base de test, lancement refusé (garde des données réelles)"
PORT = "55432"
DB_PERMISSIVE = ('"""Copie de test : verifier_url accepte tout, la règle unique ne refuse rien : seul le repli shell peut refuser."""\n'
                 'def verifier_url(url):\n    return url\n'
                 'def base_jetable_refusee(env, role=None, connecter=None):\n    return False\n')


class RepliShellSeul(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal))
        self.ecrire("tools/db.py", DB_PERMISSIVE)
        self.valider("db.py permissif")

    def avec_url(self, url):
        return self.lancer("--avant-poussee", DBTEST_PORT=PORT, PMZILLA_LAB_DB_PORT=PORT, PMZILLA_LAB_DB_URL=url)

    def refus(self, resultat):
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set(), "aucune suite ne tourne")
        self.assertIsNone(self.releve(), "aucun relevé pour l'arbre")

    def test_chaque_forme_du_repli_est_refusee_sans_l_aide_de_db_py(self):
        cas = {
            "schema autre": f"mysql://postgres@127.0.0.1:{PORT}/pmzilla",
            "fragment": f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla#f",
            "virgule dans l'autorite": f"postgresql://postgres@127.0.0.1:{PORT},127.0.0.1:5432/pmzilla",
            "point d'interrogation dans l'autorite": f"postgresql://postgres@127.0.0.1:{PORT}?sslmode=disable",
            "arobase apres l'autorite": f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla@127.0.0.1:5432",
        }
        for nom, url in cas.items():
            with self.subTest(cas=nom):
                self.refus(self.avec_url(url))

    def test_temoin_une_adresse_propre_n_est_pas_refusee_dans_ce_montage(self):
        resultat = self.avec_url(f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla")
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout)


if __name__ == "__main__":
    unittest.main()
