"""
Constat d'audit Q1 (audit d'Argus du 17/12, decision de l'auteur du 17/12 05:12) : la garde de la base du lancement avant poussee doit aussi refuser
  1. toute URL PMZILLA_LAB_DB_URL qui porte un parametre de requete de destination (port, host, hostaddr, service) : libpq s'y connecte malgre le port lu dans l'adresse ;
  2. DBTEST_PORT vide quand une base est designee par PMZILLA_LAB_DB_URL (aucune base visee ne doit laisser passer l'URL de la base reelle).
Code 3 et ligne de garde, aucune suite lancee, aucun releve. Une URL propre avec un parametre sans effet sur la destination reste acceptee (temoin).

    python3 -m unittest discover -s tests/run_all -v

Meme fausse racine jetable que test_avant_poussee_base.py ; doublures seulement, aucune base, aucun Docker, jamais le port 5432 joint.
"""
import unittest

from aide_avant_poussee import DepotFaux, suite_tracee

LIGNE_GARDE = "run_all : base visée autre que la base de test, lancement refusé (garde des données réelles)"
PORT = "55432"


class GardeUrlEtPortVide(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal))
        self.valider("alpha")

    def refus(self, resultat):
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set(), "aucune suite ne tourne")
        self.assertIsNone(self.releve(), "aucun relevé pour l'arbre")

    def avec_url(self, url, **variables):
        return self.lancer("--avant-poussee", DBTEST_PORT=PORT, PMZILLA_LAB_DB_PORT=PORT, PMZILLA_LAB_DB_URL=url, **variables)

    def test_parametre_port_dans_la_requete(self):
        for url in (f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?port=5432",
                    f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?sslmode=disable&port=5432",
                    f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?port=5432&sslmode=disable",
                    f"postgresql://postgres@127.0.0.1:{PORT}?port=5432",
                    f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?port=",
                    f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?port={PORT}"):
            with self.subTest(url=url):
                self.refus(self.avec_url(url))

    def test_parametres_de_destination_autres_que_port(self):
        for param in ("host=db.exemple.invalid", "hostaddr=10.0.0.9", "service=reelle", "host=127.0.0.1,db.exemple.invalid", "port=5432,5432"):
            with self.subTest(param=param):
                self.refus(self.avec_url(f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?{param}"))

    def test_parametre_de_destination_apres_une_autre_requete(self):
        self.refus(self.avec_url(f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?application_name=x&port=5432#f"))

    def test_adresses_ambigues_pour_libpq(self):
        # Constat d'audit P1 et P2 : la garde du lanceur s'aligne sur la règle unique de tools/db.py (adresse_ambigue, verifier_url).
        cas = {
            "fragment puis port": f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?application_name=x#&port=5432",
            "fragment en fin de requete": f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?sslmode=disable#",
            "plusieurs hotes": f"postgresql://postgres@127.0.0.1:5432,127.0.0.1:{PORT}/pmzilla",
            "point d'interrogation dans les identifiants": "postgresql://" + "x:" + PORT + "?@127.0.0.1:5432/pmzilla",
            "forme cle=valeur": f"host=127.0.0.1 port=5432 application_name=a:{PORT}",
            "schema en majuscules": f"POSTGRESQL://postgres@127.0.0.1:{PORT}/pmzilla",
            "arobase apres le premier slash": f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla@127.0.0.1:5432",
        }
        for nom, url in cas.items():
            with self.subTest(cas=nom):
                self.refus(self.avec_url(url))

    def test_url_sans_parametre_de_destination_reste_acceptee(self):
        resultat = self.avec_url(f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla?sslmode=disable&application_name=essai")
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout)

    def test_dbtest_port_vide_et_url_de_la_base_reelle(self):
        self.refus(self.lancer("--avant-poussee", DBTEST_PORT="", PMZILLA_LAB_DB_URL="postgresql://postgres@127.0.0.1:5432/pmzilla"))

    def test_dbtest_port_vide_et_url_sur_un_autre_port(self):
        self.refus(self.lancer("--avant-poussee", DBTEST_PORT="", PMZILLA_LAB_DB_URL=f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla"))

    def test_dbtest_port_vide_sans_aucune_variable_de_base_la_passe_continue(self):
        resultat = self.lancer("--avant-poussee", DBTEST_PORT="")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)


if __name__ == "__main__":
    unittest.main()
