"""
[16/12, change test-strategy-simple-push, D4, D6 : tests existants adaptés par Pénélope (partie B-fait du fichier brouillons penelope-atelier-simple-1-7-retraits.md). Chaque cas de refus_tronc reste : mêmes réponses de la doublure, même code 91, mêmes cas illisibles ou contradictoires
(le doute refuse). Seuls changent la phrase (« pousser_main : baisse d'une protection des données réelles : geste de l'auteur (<n>) », sans nom d'enveloppe : le geste est celui de l'auteur, plus de fusionner_protegee.sh), la ligne de journal « protection-donnees-reelles »
et le contexte (relevé vert de l'arbre au lieu des verdicts du juge). Un chemin de la liste de masquage touché sans être desserré n'est plus un 91 : c'est la liste sensible, donc la revue d'Argus (95).]
Branche fix/porte-nouvelle (décision de l'auteur du 12/12 12:33, R-20261212-31 et -33, question 2 ; audit du groupe 2, constat C2) : LE TRONC REFUSE EN 91 LES PLAGES QUI DESSERRENT UNE LISTE PROTÉGÉE, TOUCHENT LA GARDE JIRA
OU LE MASQUAGE, ET LES ENVOIE VERS fusionner_protegee.sh.

Banc de test_enveloppe_pousser_main.py (aucun test existant n'est modifié). Interface lue par le tronc dans la copie figée (python3 -I, dossier courant = le dépôt) :
  refus_tronc.py desserre --repo <depot> --base <base> --tip <sommet exact> --json   {"format": 1, "listes": [...], "garde_jira": [...], "raison": null|texte} ; code 0 rien, 1 au moins un élément ou un
  calcul impossible. Échec fermé : un autre code, une sortie illisible, un format autre que 1, une réponse qui contredit son code, une raison non textuelle valent « protégé ».
Le refus rend 91, dit « renvoi voie protégée » et nomme fusionner_protegee.sh ; rien ne bouge. Il vient AVANT les verdicts du juge et d'Argus. Les prédictions de masquage (liste « prediction-masquage:<change> »)
sont des éléments de `listes` ; la liste de masquage elle-même reste vue par voie_protegee.py (régression gardée ici).

    uv run python tests/outils_figes_pousser/test_enveloppe_pousser_main_voie91.py
"""
import json
import shutil
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import aide_porte_nouvelle as aide  # noqa: E402
import re  # noqa: E402
from test_enveloppe_pousser_main import BRANCHE  # noqa: E402
from test_enveloppe_pousser_main_allegee import Allege, P_91, P_REVUE  # noqa: E402


class Voie91(Allege):
    def setUp(self):
        super().setUp()
        aide.poser_pousser_main(self)
        self.releve_poussee()
        self.revue()

    def renvoyee(self, r, nomme=True):
        """91, la phrase du geste de l'auteur, main et origine inchangés, une ligne « protection-donnees-reelles » ; `nomme` n'a plus d'objet (aucune enveloppe n'est nommée) et reste pour garder les appels."""
        self.non_pousse(r, 91, re.escape(P_91) if nomme else r"pousser_main : baisse d'une protection des données réelles : .*geste de l'auteur")   # un calcul impossible a sa phrase : « calcul impossible (geste de l'auteur) »
        self.assertIn("protection-donnees-reelles", self.journal()[-1])
        self.assertNotIn("fusionner_protegee", self.sortie(r))

    def passe(self):
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 0, self.sortie(r))
        self.assertEqual(self.main(), self.sommet)
        self.assertEqual(self.origine(), self.sommet)


class ListesEtGardeJira(Voie91):
    def test_une_liste_desserree_est_renvoyee_en_91(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["tools/finish_masking_paths.txt"]))
        self.renvoyee(self.va(BRANCHE))

    def test_une_suite_de_protection_retiree_est_renvoyee_en_91(self):
        # test-strategy-db-guards-sensitive, tâche 1.4 (R-20261218-30, design D3) : la liste des suites de protection nommée par refus_tronc donne le 91 du geste de l'auteur
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["tests/suites_protection.txt"]))
        self.renvoyee(self.va(BRANCHE))

    def test_un_ensemble_de_garde_qui_perd_un_element_est_renvoye_en_91(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["TESTS_GARDE_JIRA", "MODULES_HTTP"]))
        self.renvoyee(self.va(BRANCHE))

    def test_une_prediction_de_masquage_changee_est_renvoyee_en_91(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["prediction-masquage:un-change"]))
        self.renvoyee(self.va(BRANCHE))

    def test_la_garde_d_ecriture_jira_touchee_est_renvoyee_en_91(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(garde_jira=["tools/jira_write_guard.py"]))
        self.renvoyee(self.va(BRANCHE))

    def test_un_calcul_impossible_est_renvoye_en_91_meme_sans_element(self):
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(raison="calcul impossible : git en échec"))
        self.renvoyee(self.va(BRANCHE), nomme=False)

    def test_une_reponse_illisible_ou_contradictoire_est_renvoyee_en_91(self):
        cas = {"code 4": (4, aide.reponse_tronc()), "code 2": (2, ""), "pas du json": (0, "pas du json"), "format 2": (0, json.dumps({"format": 2, "listes": [], "garde_jira": [], "raison": None})),
               "code 0 avec un element": (0, aide.reponse_tronc(listes=["x"])), "code 1 sans rien": (1, aide.reponse_tronc()), "listes pas une liste": (0, json.dumps({"format": 1, "listes": "x", "garde_jira": [], "raison": None})),
               "garde absente": (0, json.dumps({"format": 1, "listes": [], "raison": None})), "raison pas du texte": (1, json.dumps({"format": 1, "listes": [], "garde_jira": [], "raison": 3}))}
        for nom, (code, sortie) in cas.items():
            with self.subTest(nom):
                aide.repondre_refus_tronc(self, code, sortie)
                self.renvoyee(self.va(BRANCHE), nomme=False)       # calcul impossible : le doute refuse (91) ; le message n'a pas à nommer l'enveloppe

    def test_rien_a_signaler_passe(self):
        self.passe()


class Masquage(Voie91):
    def test_un_chemin_de_la_liste_de_masquage_touche_exige_la_revue_d_argus_95(self):
        self.voie(["tools/finish_masking_paths.txt"])
        shutil.rmtree(self.donnees / "revue-poussee")
        self.non_pousse(self.va(BRANCHE), 95, P_REVUE)
        self.une_ligne("revue-argus-absente")


class OrdreEtCopieFigee(Voie91):
    def test_le_renvoi_vient_avant_le_releve_et_la_revue_d_argus(self):
        shutil.rmtree(self.donnees / "ci" / "avant-poussee")
        shutil.rmtree(self.donnees / "revue-poussee")
        aide.repondre_refus_tronc(self, 1, aide.reponse_tronc(listes=["x"]))
        self.renvoyee(self.va(BRANCHE))

    def test_le_lecteur_tourne_depuis_la_copie_isole_dans_le_depot_pour_le_sommet_exact(self):
        self.passe()
        appels = [a for a in self.appels() if a["outil"] == "refus_tronc.py"]
        self.assertEqual(len(appels), 1, self.appels())
        a = appels[0]
        self.assertEqual(a["argv"][0], "desserre")
        self.assertTrue(a["isole"], "python3 -I")
        self.assertEqual(Path(a["cwd"]).resolve(), self.workspace.resolve())
        self.assertIn(self.sommet, a["argv"], "le sommet exact est nommé")
        self.assertIn("--json", a["argv"])


if __name__ == "__main__":
    unittest.main()
