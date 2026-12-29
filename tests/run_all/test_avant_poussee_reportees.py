"""
Change suites-lourdes-perimetre (R-20261221-54 (2), cadrage de Winston §4) : le lanceur lit, sur la sortie standard du sélecteur, les lignes

    select_suites : reportée à la nuit : <suite> (périmètre non touché)

Ces suites ne sont pas exigées : comme toute suite non touchée, elles ne sont pas lancées avant la poussée, elles tournent à la passe suivante. Seulement sous le code 0 ou sous un code 3 valide.
Inconnu : toute réponse douteuse du sélecteur (code 3 douteux, code 2) garde l'exécution complète, lignes « reportée » ignorées. Les gardes ne changent pas ; le plancher l'emporte (une suite du plancher n'est jamais reportée).
La ligne « reportée » n'est pas une ligne de suite pour l'extraction des noms du lanceur (« select_suites : <nom> : »).

    python3 -m unittest discover -s tests/run_all -v

Faux : le sélecteur (il imprime les lignes du cas), tools/ci_local.sh, la doublure de la porte du masquage ; suites jetables à durées estimées par RUN_ALL_DURATIONS. Jamais la vraie base ni le vrai dossier de données.
"""
import unittest

from aide_avant_poussee import DepotFaux, GARDES, PRODUIT, selecteur
from test_avant_poussee_code3 import SousLeCode3, selecteur3

REPORTEE = "select_suites : reportée à la nuit : %s (périmètre non touché)"


def avec_reportees(texte, reportees):
    """Le texte d'un faux sélecteur, plus une ligne « reportée » par suite, imprimée avant la sortie."""
    lignes = "".join(f"print({REPORTEE % nom!r})\n" for nom in reportees)
    return texte.replace("import sys\n", "import sys\n" + lignes, 1)


class SousLeCode0(DepotFaux):
    def choisir(self, texte):
        self.ecrire("tools/select_suites.py", texte)
        self.valider("sélecteur du cas")

    def test_une_suite_reportee_ne_tourne_ni_en_reste_ni_coupee(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        self.choisir(avec_reportees(selecteur(("secret_scan", "identifiants_personnels", "alpha")), ["beta"]))
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.suites_lancees() & set(PRODUIT), {"alpha"}, "seule la suite exigée est lancée")
        produit = self.releve()["produit"]
        self.assertEqual(sorted(produit["lancees"]), ["alpha"], produit)
        self.assertEqual(produit["coupees"], [], "aucune suite coupée")

    def test_la_ligne_reportee_ne_rend_pas_la_suite_exigee(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        self.choisir(avec_reportees(selecteur(("secret_scan", "identifiants_personnels", "alpha")), ["beta", "gamma"]))
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.suites_lancees() & set(PRODUIT), {"alpha"}, resultat.stdout)
        self.assertEqual(self.releve()["produit"], {"lancees": ["alpha"], "coupees": []})

    def test_les_gardes_ne_changent_pas(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        self.choisir(avec_reportees(selecteur(("secret_scan", "identifiants_personnels", "alpha")), ["beta"]))
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual({g["suite"] for g in self.releve()["gardes"]}, {"secret_scan", "identifiants_personnels"})

    def test_code_2_du_selecteur_execution_complete_les_lignes_reportees_sont_ignorees(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        self.choisir(avec_reportees("import sys\nsys.exit(2)\n", ["beta"]))
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(PRODUIT) <= self.suites_lancees(), "doute : tout le produit tourne, la suite reportée comprise")

    def test_code_3_douteux_execution_complete_les_lignes_reportees_sont_ignorees(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        self.choisir(avec_reportees(selecteur((), code=3), ["beta"]))   # code 3 sans ligne « exécution complète requise » : douteux
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("code 3 sans ligne d'exécution complète : exécution complète", resultat.stdout)
        self.assertTrue(set(PRODUIT) <= self.suites_lancees(), "doute : tout le produit tourne, la suite reportée comprise")


class SousUnCode3Valide(SousLeCode3):
    def choisir_reporte(self, reportees, exigees=("alpha",)):
        noms = [*GARDES, *exigees, "prot_a", "prot_b"]
        self.ecrire("tools/select_suites.py", avec_reportees(selecteur3(noms), reportees))
        self.valider("sélecteur du cas")

    def test_une_suite_reportee_sort_du_reste_sous_un_code_3_valide(self):
        self.choisir_reporte(["beta"])
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertNotIn("exécution complète", resultat.stdout.replace("exécution complète requise", ""), "la liste est crue")
        lancees = self.suites_lancees()
        self.assertTrue({"alpha", "prot_a", "prot_b"} <= lancees, lancees)
        self.assertFalse({"gamma", "delta"} & lancees, "non touchées : pas lancées")
        self.assertNotIn("beta", lancees, "reportée à la nuit : pas exigée")
        self.assertNotIn("beta", self.releve()["produit"]["coupees"])

    def test_le_plancher_l_emporte_sur_le_report(self):
        self.git("checkout", "-q", "main")
        self.ecrire("tests/socle_poussee.txt", "# plancher de main\nbeta\n")
        self.valider("le plancher de main")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "feat/x")
        self.git("-c", "user.email=t@example.org", "-c", "user.name=test", "rebase", "-q", "main")
        self.choisir_reporte(["beta"])
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("beta", self.suites_lancees(), "beta est au plancher de main : le report ne la retire pas")


if __name__ == "__main__":
    unittest.main()
