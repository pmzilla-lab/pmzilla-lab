"""Verrou du projet interdit sur les lectures du texte stocké (change jira-flow-forbidden-project-lock, tâche 1.3, design D9 ; spec
story-quality-analysis « Quality reads leave out stored items of a forbidden project »), partie analyse et coach sur le faux magasin
d'analyse (aide_analyse.py) : un élément SUPX et un élément déclaré sont stockés ; seul le déclaré atteint le moteur double.
review et la détection lisent le vrai magasin : ils sont dans test_projet_interdit_base.py.
"""
from __future__ import annotations

import json
import unittest

from aide_analyse import EspaceAnalyse
from aide_story_quality import EQUIPE_A

LIGNE_EN = "forbidden project: tickets or references set aside"
LIGNE_FR = "projet interdit : tickets ou références écartés"


class LecturesSansProjetInterdit(EspaceAnalyse):
    def setUp(self):
        super().setUp()
        self.analyse.ajouter("ZZA-001", (EQUIPE_A,), "story", description="Texte du declare")
        self.analyse.ajouter("SUPX-001", (EQUIPE_A,), "story", titre="Titre zzinterdit", description="Texte zzinterdit")

    def requetes(self):
        return json.dumps(self.moteur.requetes)

    def test_analyse_n_envoie_que_l_element_declare_et_le_compte(self):
        code, sortie, erreur = self.lancer("analyse", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(len(self.moteur.requetes), 1)
        self.assertNotIn("zzinterdit", self.requetes().lower())
        self.assertIn("analysis done: 1 items", sortie)
        self.assertIn(LIGNE_EN, sortie + erreur)
        self.assertNotIn("SUPX", (sortie + erreur).upper())

    def test_analyse_en_francais(self):
        _, sortie, erreur = self.lancer("analyse", "--language", "fr")
        self.assertIn(LIGNE_FR, sortie + erreur)

    def test_analyse_a_blanc_ne_compte_pas_l_element_interdit_dans_l_estimation(self):
        code, sortie, erreur = self.lancer("analyse", "--dry-run", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(self.moteur.requetes, [])
        self.assertNotIn("SUPX", (sortie + erreur).upper())
        self.assertIn(LIGNE_EN, sortie + erreur)
        self.assertNotRegex(sortie + erreur, r"\b2 items\b")

    def test_coach_par_cles_tapees_ecarte_et_compte_la_cle_interdite(self):
        code, sortie, erreur = self.lancer("coach", "--keys", "SUPX-001", "ZZA-001", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(len(self.moteur.requetes), 1)
        self.assertNotIn("zzinterdit", self.requetes().lower())
        self.assertNotIn("SUPX", (sortie + erreur).upper())
        self.assertIn("--- ZZA-001 ---", sortie)
        self.assertIn(LIGNE_EN, sortie + erreur)
        self.assertNotIn("SUPX-001", sorted(self.analyse.coaching))

    def test_coach_par_equipe_ecarte_l_element_interdit(self):
        code, sortie, erreur = self.lancer("coach", "--team", EQUIPE_A, "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertEqual(len(self.moteur.requetes), 1)
        self.assertNotIn("SUPX", (sortie + erreur).upper())
        self.assertIn(LIGNE_EN, sortie + erreur)

    def test_une_cle_interdite_seule_n_atteint_pas_le_moteur(self):
        code, sortie, erreur = self.lancer("coach", "--keys", "SUPX-001", "--language", "en")
        self.assertEqual(self.moteur.requetes, [])
        self.assertNotIn("SUPX", (sortie + erreur).upper())
        self.assertNotIn("zzinterdit", (sortie + erreur).lower())


class SansElementInterdit(EspaceAnalyse):
    def test_aucune_ligne_de_decompte_quand_rien_n_est_ecarte(self):
        self.remplir(1)
        code, sortie, erreur = self.lancer("analyse", "--language", "en")
        self.assertEqual(code, 0, erreur)
        self.assertNotIn("forbidden project", sortie + erreur)


if __name__ == "__main__":
    unittest.main()
