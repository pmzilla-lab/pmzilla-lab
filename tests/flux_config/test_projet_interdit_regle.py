"""Verrou du projet interdit (change jira-flow-forbidden-project-lock, tâche 1.1, design D1 et D2) : la règle partagée et les phrases.

    bash tests/run_all.sh flux_config

Le change ne nomme pas les fonctions : ce test fixe leurs noms dans flux_config (module commun des outils de flux) pour Amelia :
  - flux_config.is_forbidden(valeur, interdits) : vrai si le projet, ou le préfixe d'une clé avant le dernier « - » et ses chiffres,
    égale une clé interdite, casse ignorée ;
  - flux_config.forbidden_line(tickets, references, language) : la ligne de D2 (décision de l'auteur Q28 b : aucun nombre) ; chaîne vide quand les deux sont 0, présente sinon ;
  - flux_config.forbidden_missing_phrase(language) : la phrase de la liste absente, vide ou illisible de D2 (aucune valeur).
Seule la clé fictive SUPX ; aucune donnée réelle.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import flux_config  # noqa: E402

INTERDITS = ["SUPX"]


class RegleDuProjetInterdit(unittest.TestCase):
    def test_un_projet_interdit_ou_une_cle_de_ce_projet_est_interdit(self):
        for valeur in ("SUPX", "SUPX-1", "SUPX-12", "supx-12", "Supx", "sUpX-7"):
            with self.subTest(valeur=valeur):
                self.assertTrue(flux_config.is_forbidden(valeur, INTERDITS))

    def test_un_projet_declare_ou_un_prefixe_voisin_n_est_pas_interdit(self):
        for valeur in ("PRJA", "PRJA-1", "SUPXY-1", "XSUPX-1", "SUPX2-3", "PRJA-SUPX-3"):
            with self.subTest(valeur=valeur):
                self.assertFalse(flux_config.is_forbidden(valeur, INTERDITS))

    def test_la_casse_de_la_liste_est_ignoree(self):
        self.assertTrue(flux_config.is_forbidden("SUPX-3", ["supx"]))

    def test_une_valeur_vide_ou_absente_n_est_pas_interdite(self):
        for valeur in ("", None):
            with self.subTest(valeur=valeur):
                self.assertFalse(flux_config.is_forbidden(valeur, INTERDITS))

    def test_aucune_liste_par_defaut(self):
        self.assertFalse(flux_config.is_forbidden("SUPX-1", []))

    def test_la_ligne_de_decompte_en_anglais(self):
        self.assertEqual(flux_config.forbidden_line(1, 2, "en"), "forbidden project: tickets or references set aside")

    def test_la_ligne_de_decompte_en_francais(self):
        self.assertEqual(flux_config.forbidden_line(1, 2, "fr"), "projet interdit : tickets ou références écartés")

    def test_la_ligne_de_decompte_est_absente_a_zero_et_presente_des_qu_un_nombre_n_est_pas_nul(self):
        for langue in ("en", "fr"):
            with self.subTest(langue=langue):
                self.assertEqual(flux_config.forbidden_line(0, 0, langue), "")
                self.assertNotEqual(flux_config.forbidden_line(0, 2, langue), "")
                self.assertNotEqual(flux_config.forbidden_line(3, 0, langue), "")

    def test_la_ligne_ne_porte_aucun_chiffre(self):
        for langue in ("en", "fr"):
            for tickets, references in ((1, 2), (7, 0), (0, 9), (12, 34)):
                with self.subTest(langue=langue, tickets=tickets, references=references):
                    ligne = flux_config.forbidden_line(tickets, references, langue)
                    self.assertTrue(ligne)
                    self.assertFalse(any(c.isdigit() for c in ligne), ligne)

    def test_une_reference_seule_donne_la_ligne_et_c_est_la_meme_que_pour_un_ticket(self):
        for langue in ("en", "fr"):
            with self.subTest(langue=langue):
                self.assertEqual(flux_config.forbidden_line(0, 1, langue), flux_config.forbidden_line(5, 0, langue))
                self.assertNotEqual(flux_config.forbidden_line(0, 1, langue), "")

    def test_la_ligne_de_decompte_ne_porte_ni_cle_ni_projet(self):
        for langue in ("en", "fr"):
            self.assertNotIn("SUPX", flux_config.forbidden_line(1, 2, langue).upper())

    def test_les_phrases_de_la_liste_absente_dans_les_deux_langues(self):
        self.assertEqual(flux_config.forbidden_missing_phrase("en"),
                         "forbidden project list missing, empty or unreadable (forbidden_projects): nothing written")
        self.assertEqual(flux_config.forbidden_missing_phrase("fr"),
                         "liste des projets interdits absente, vide ou illisible (forbidden_projects) : rien n'est écrit")


if __name__ == "__main__":
    unittest.main()
