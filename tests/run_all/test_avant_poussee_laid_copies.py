"""
Change test-strategy-workshop-common-files (commit K, design D5 ; revue d'Argus du commit K, constat 1) : la suite laid_copies tourne à chaque poussée, quel que soit le plancher que calcule
tools/echappements.py socle (sans mesure de durée, après 14 jours sans prise, au budget, calcul impossible) et même quand le sélecteur la reporte à la nuit. Seul le comportement du lanceur le prouve :
un test du texte de run_all.sh reste vert avec une ligne sans effet qui porte le nom.

    bash tests/run_all.sh run_all

Faux : le sélecteur, la doublure de tools/echappements.py (rend le plancher voulu, ici sans la suite), tools/ci_local.sh, la doublure de la porte du masquage. Jamais la vraie base ni le vrai dossier de données.
"""
import json
import unittest

from aide_avant_poussee import DepotFaux, selecteur, suite_tracee
from test_avant_poussee_socle import DOUBLURE
from test_avant_poussee_reportees import avec_reportees

SUITE = "laid_copies"
SELECTION = ("secret_scan", "identifiants_personnels", "alpha")


class LaidCopiesChaquePoussee(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire(f"tests/{SUITE}/test_{SUITE}.py", suite_tracee(SUITE, self.journal))
        self.valider("la suite des copies posées")

    def plancher(self, noms, code=0):
        """Le plancher rendu par la doublure, et la liste de tests/socle_poussee.txt : ni l'un ni l'autre ne nomme laid_copies, seule la ligne du lanceur peut la faire tourner."""
        self.ecrire("tools/echappements.py", DOUBLURE)
        self.ecrire("tools/echappements_reponse.json", json.dumps({"code": code, "socle": list(noms)}))
        self.ecrire("tests/socle_poussee.txt", "# plancher de la fausse racine\nbeta\n")
        self.valider("un plancher")

    def lancer_au_plafond(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70, SUITE: 50})
        return self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")

    def verifier_lancee(self, resultat, code=0):
        self.assertEqual(resultat.returncode, code, resultat.stdout)
        self.assertIn(SUITE, self.suites_lancees(), "les copies posées sont contrôlées à chaque poussée : " + resultat.stdout)
        self.assertNotIn(SUITE, self.releve()["produit"]["coupees"], "jamais coupée au plafond")

    def test_plancher_calcule_vide(self):
        self.plancher([])
        self.verifier_lancee(self.lancer_au_plafond())

    def test_plancher_calcule_avec_un_autre_nom(self):
        self.plancher(["beta"])
        self.verifier_lancee(self.lancer_au_plafond())

    def test_calcul_du_plancher_impossible(self):
        self.plancher([], code=4)
        self.verifier_lancee(self.lancer_au_plafond())

    def test_le_selecteur_reporte_la_suite_a_la_nuit(self):
        self.plancher([])
        self.ecrire("tools/select_suites.py", avec_reportees(selecteur(SELECTION), [SUITE]))
        self.valider("sélecteur du cas")
        self.verifier_lancee(self.lancer_au_plafond())

    def test_une_copie_en_ecart_rend_la_poussee_rouge(self):
        self.plancher([])
        self.ecrire(f"tests/{SUITE}/test_{SUITE}.py", suite_tracee(SUITE, self.journal, ok=False))
        self.valider("une copie en écart")
        self.verifier_lancee(self.lancer_au_plafond(), code=1)
        self.assertEqual(self.releve()["verdict"], "rouge")


if __name__ == "__main__":
    unittest.main()
