"""
Passe du 17/12, constat S5 d'Argus : le lanceur tests/run_all.sh appelle la règle unique tools/db.py (base_jetable_refusee) au lieu de verifier_url seule.

    python3 -m unittest discover -s tests/run_all -v

Même fausse racine jetable que test_avant_poussee_base.py ; tools/db.py y est remplacé par une doublure sans dépendance dont base_jetable_refusee rend une valeur fixe.
Si le lanceur n'appelle que verifier_url, la valeur de la règle unique n'a aucun effet : il laisse passer (rouge). Aucune base, aucun Docker.
"""
import unittest

from aide_avant_poussee import DepotFaux, suite_tracee

LIGNE_GARDE = "run_all : base visée autre que la base de test, lancement refusé (garde des données réelles)"
PORT = "55432"

DOUBLURE = '''"""Doublure de tools/db.py : la règle unique rend une valeur fixe ; verifier_url accepte tout."""
PORT_STANDARD = 5432
VARIABLE_URL = "PMZILLA_LAB_DB_URL"


class ErreurBase(Exception):
    pass


def verifier_url(url):
    return url


def adresse_ambigue(url):
    return False


def port_decimal_simple(texte):
    return int(texte) if texte and texte.isdigit() else None


def base_jetable_refusee(env):
    return %s
'''


class LeLanceurAppelleLaRegleUnique(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal))
        self.valider("alpha")

    def avec_regle(self, valeur):
        self.ecrire("tools/db.py", DOUBLURE % valeur)
        self.valider("doublure de la règle unique")

    def lancer_avec_url(self):
        return self.lancer("--avant-poussee", session=None, DBTEST_PORT=PORT, PMZILLA_LAB_DB_PORT=PORT,
                           PMZILLA_LAB_DB_URL=f"postgresql://postgres@127.0.0.1:{PORT}/pmzilla")

    def test_la_regle_unique_qui_refuse_ferme_le_lanceur_meme_pour_une_adresse_propre(self):
        self.avec_regle("True")
        resultat = self.lancer_avec_url()
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set(), "aucune suite ne tourne")

    def test_la_regle_unique_qui_refuse_ferme_le_lanceur_sans_adresse(self):
        self.avec_regle("True")
        resultat = self.lancer("--avant-poussee", session=None, DBTEST_PORT=PORT, PMZILLA_LAB_DB_PORT=PORT)
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)

    def test_temoin_la_regle_unique_qui_accepte_laisse_passer(self):
        self.avec_regle("False")
        resultat = self.lancer_avec_url()
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)


if __name__ == "__main__":
    unittest.main()
