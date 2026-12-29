"""
Change suites-lourdes-perimetre (R-20261221-54 (2), revue d'Argus au sommet 1f2d630ac, bloquant B1) : les six balayages du dépôt entier (suite run_all_balayages, dont UnSeulEcrivain, qui garde l'unicité
de l'écrivain du relevé que lit pousser_main.sh) tournent à chaque poussée, quel que soit le plancher que calcule tools/echappements.py socle : sans mesure de durée, après 14 jours sans prise, au budget,
calcul impossible, et même quand le sélecteur reporte la suite à la nuit. Le texte de tests/socle_poussee.txt ne le garantit pas : seul le comportement du lanceur le prouve.

    python3 -m unittest discover -s tests/run_all -v

Faux : le sélecteur, la doublure de tools/echappements.py (rend le plancher voulu, ici sans la suite), tools/ci_local.sh, la doublure de la porte du masquage. Jamais la vraie base ni le vrai dossier de données.
"""
import json
import unittest

from aide_avant_poussee import DepotFaux, selecteur, suite_tracee
from test_avant_poussee_socle import DOUBLURE
from test_avant_poussee_reportees import avec_reportees

BALAYAGES = "run_all_balayages"
SELECTION = ("secret_scan", "identifiants_personnels", "alpha")


class BalayagesChaquePoussee(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire(f"tests/{BALAYAGES}/test_{BALAYAGES}.py", suite_tracee(BALAYAGES, self.journal))
        self.valider("la suite des balayages")

    def plancher(self, noms, code=0, liste=("beta",)):
        """Le plancher effectif rendu par la doublure : les noms dits, jamais les balayages ; la liste de tests/socle_poussee.txt les nomme, comme la vraie."""
        self.ecrire("tools/echappements.py", DOUBLURE)
        self.ecrire("tools/echappements_reponse.json", json.dumps({"code": code, "socle": list(noms)}))
        self.ecrire("tests/socle_poussee.txt", "# plancher de la fausse racine\n" + "".join(n + "\n" for n in (*liste, BALAYAGES)))
        self.valider("un plancher")

    def choisir(self, texte):
        self.ecrire("tools/select_suites.py", texte)
        self.valider("sélecteur du cas")

    def lancer_au_plafond(self):
        """Le reste du produit est coupé au plafond (une seconde) : seules les suites exigées ou du plancher tournent ; les balayages n'ont ni mesure ni place dans le reste."""
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70, BALAYAGES: 50})
        return self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")

    def verifier_lancee(self, resultat, code=0):
        self.assertEqual(resultat.returncode, code, resultat.stdout)
        self.assertIn(BALAYAGES, self.suites_lancees(), "les balayages tournent à chaque poussée : " + resultat.stdout)
        self.assertNotIn(BALAYAGES, self.releve()["produit"]["coupees"], "jamais coupés au plafond")

    def test_sans_plafond_ni_report_les_balayages_tournent_avec_le_reste(self):
        self.plancher([])
        resultat = self.lancer("--avant-poussee")
        self.verifier_lancee(resultat)

    def test_plancher_calcule_sans_les_balayages_sans_mesure(self):
        self.plancher([])   # le calcul sort la suite « sans mesure » : le plancher effectif est vide
        self.verifier_lancee(self.lancer_au_plafond())

    def test_plancher_calcule_sans_les_balayages_apres_quatorze_jours_ou_au_budget(self):
        self.plancher(["beta"])   # les balayages sortis du plancher effectif, un autre nom y reste
        resultat = self.lancer_au_plafond()
        self.verifier_lancee(resultat)
        self.assertIn("beta", self.suites_lancees())

    def test_le_selecteur_reporte_les_balayages_a_la_nuit(self):
        self.plancher([])
        self.choisir(avec_reportees(selecteur(SELECTION), [BALAYAGES]))
        self.verifier_lancee(self.lancer_au_plafond())

    def test_calcul_du_plancher_impossible(self):
        self.plancher([], code=4, liste=("beta",))
        self.verifier_lancee(self.lancer_au_plafond())

    def test_un_balayage_rouge_rend_la_poussee_rouge(self):
        self.plancher([])
        self.ecrire(f"tests/{BALAYAGES}/test_{BALAYAGES}.py", suite_tracee(BALAYAGES, self.journal, ok=False))
        self.valider("un balayage rouge")
        resultat = self.lancer_au_plafond()
        self.verifier_lancee(resultat, code=1)
        self.assertEqual(self.releve()["verdict"], "rouge")

    def test_les_balayages_ne_sont_pas_une_garde_des_donnees_reelles(self):
        self.plancher([])
        self.verifier_lancee(self.lancer_au_plafond())
        gardes = {g["suite"] for g in self.releve()["gardes"]}
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= gardes, gardes)
        self.assertNotIn(BALAYAGES, gardes)


if __name__ == "__main__":
    unittest.main()
