"""
Porte d'avant-poussée, ordre fixe (décision de l'auteur, 16/12 13:23, répond à R-20261216-34) :
  1) les suites exigées par select_suites (touchées par la branche) et les gardes tournent d'abord, en entier, jamais coupées ;
  2) aucune autre suite du produit n'est lancée, hors protectrices et plancher (test-strategy-fill-removal) ;
  3) oracle_masquage reste hors de la porte par défaut (voie masquage et nuit seulement) ;
  la porte est rouge (et n'écrit pas de relevé vert) si une suite exigée n'a pas tourné en entier.

    python3 -m unittest discover -s tests/run_all -v

Faux : le sélecteur, tools/ci_local.sh, la doublure de la porte du masquage ; suites jetables à durées estimées par RUN_ALL_DURATIONS, plafond court.
Jamais la vraie base ni le vrai dossier de données. Constat de Janus du 16/12 : la porte verte alors que 77 suites étaient coupées, dont trois exigées.
"""
import json
import re
import unittest

from aide_avant_poussee import (DepotFaux, LIGNE_RELEVE_VERT, TOUJOURS, selecteur, suite_tracee)

EXIGEES = ("alpha", "beta")          # nommées par le sélecteur : exigées
RESTE = ("gamma", "delta")           # non nommées : le reste, seul coupable
ORACLE = "oracle_masquage"


def coupees(sortie):
    m = re.search(r"suites produit coupées au plafond : (\d+) \(([^)]*)\)", sortie)
    return set(m.group(2).split(", ")) if m else set()


class OrdreFixe(DepotFaux):
    def setUp(self):
        super().setUp()
        for nom in EXIGEES + RESTE:   # pause courte : un chevauchement des suites serait visible sur le journal
            self.ecrire(f"tests/{nom}/test_{nom}.py", suite_tracee(nom, self.journal, pause=0.3))
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels") + EXIGEES))
        self.valider("exigées : alpha et beta ; le reste : gamma et delta")
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 40, "delta": 30})

    def fins(self):
        return {s for (e, s) in self.evenements() if e == "fin"}

    def test_a_les_suites_exigees_ne_sont_jamais_coupees_meme_quand_elles_depassent_seules_le_plafond(self):
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")   # 100 + 60 > 110
        self.assertTrue(set(EXIGEES) <= self.fins(), f"suites exigées non terminées : {set(EXIGEES) - self.fins()}\n{resultat.stdout}")
        self.assertFalse(coupees(resultat.stdout) & set(EXIGEES), resultat.stdout)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    def test_a_gardes_lentes_et_plafond_atteint_les_suites_exigees_tournent_quand_meme(self):
        self.ecrire("tests/secret_scan/test_secret_scan.py", suite_tracee("secret_scan", self.journal, pause=1.5))
        self.valider("garde lente")
        self.ecrire_durees({"secret_scan": 5, "identifiants_personnels": 5, "alpha": 100, "beta": 60, "gamma": 40, "delta": 30})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertTrue((set(TOUJOURS) | set(EXIGEES)) <= self.fins(), f"{self.fins()}\n{resultat.stdout}")
        self.assertEqual(self.suites_lancees() & set(RESTE), set(), "le reste, lui, est coupé")

    def test_c_une_suite_exigee_qui_n_a_pas_tourne_en_entier_rend_la_porte_rouge_sans_releve_vert(self):
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, pause=5))
        self.valider("alpha dépasse le délai de suite")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480", RUN_ALL_SUITE_TIMEOUT="2")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertNotRegex(resultat.stdout, LIGNE_RELEVE_VERT)
        releve = self.releve()
        self.assertTrue(releve is None or releve["verdict"] != "vert", releve)

    def test_c_la_porte_n_est_pas_verte_quand_une_suite_exigee_est_absente_de_ce_qui_a_tourne(self):
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        exigees_tournees = set(EXIGEES) & self.fins()
        verte = resultat.returncode == 0 and re.search(LIGNE_RELEVE_VERT, resultat.stdout) is not None
        self.assertFalse(verte and exigees_tournees != set(EXIGEES), f"porte verte, suites exigées non tournées : {set(EXIGEES) - exigees_tournees}\n{resultat.stdout}")

    def test_e_execution_complete_toutes_les_suites_produit_sont_exigees_jamais_coupees(self):
        # Repli complet de D3 (test-strategy-code3-touched-first, R-20261220-27 ; tâche 0) : ce faux sélecteur sort 3 sans la ligne « exécution complète requise » ni aucune garde nommée,
        # donc la liste est douteuse et le lanceur garde l'exécution complète sans coupe (avant le change, R-20261216-41 : tout code 3 voulait dire tout exigé). Assertions inchangées.
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("exécution complète exigée")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        tout = set(EXIGEES) | set(RESTE)
        self.assertTrue(tout <= self.fins(), f"suites coupées : {tout - self.fins()}\n{resultat.stdout}")
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    def test_e_execution_complete_une_suite_en_echec_rend_la_porte_rouge(self):
        # repli complet de D3 (faux sélecteur sans garde nommée) ; tâche 0, assertions inchangées
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.ecrire("tests/gamma/test_gamma.py", suite_tracee("gamma", self.journal, ok=False))
        self.valider("exécution complète exigée, gamma rouge")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertNotRegex(resultat.stdout, LIGNE_RELEVE_VERT)

    def test_d_oracle_masquage_reste_hors_de_la_porte_plafond_court_et_execution_complete(self):
        # repli complet de D3 (faux sélecteur sans garde nommée) ; tâche 0, assertions inchangées
        self.ecrire("tools/clearance_masquage.py", "import json, sys\nprint(json.dumps({'format': 1, 'paths': []}))\nsys.exit(0)\n")
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("plage de masquage vide ; exécution complète exigée")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertNotIn(ORACLE, self.suites_lancees(), resultat.stdout)
        releve = self.releve()
        if releve is not None:
            self.assertNotIn(ORACLE, {g["suite"] for g in releve["gardes"]})


class SansRemplissage(DepotFaux):
    """test-strategy-fill-removal : seules les gardes, les suites exigées, les protectrices et le plancher sont lancées."""

    def produit_lance(self):
        return self.suites_lancees() - set(TOUJOURS)

    def test_scenario_les_suites_non_touchees_ne_sont_pas_lancees(self):
        self.ecrire_durees({"alpha": 5, "beta": 3, "gamma": 2})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.produit_lance(), {"alpha"}, resultat.stdout)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)
        self.assertEqual(self.releve()["produit"], {"lancees": ["alpha"], "coupees": []})

    def test_scenario_plafond_plus_court_que_les_suites_exigees(self):
        self.ecrire("tools/select_suites.py", selecteur(TOUJOURS + ("alpha", "beta")))
        self.valider("alpha et beta exigées")
        self.ecrire_durees({"alpha": 100, "beta": 60})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"alpha", "beta"} <= {s for (e, s) in self.evenements() if e == "fin"}, resultat.stdout)

    def test_scenario_sans_fichier_des_durees(self):
        self.assertFalse(self.durees.exists())
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.produit_lance(), {"alpha"}, resultat.stdout)

    def test_scenario_un_nom_de_suite_voisin_n_est_pas_lance(self):
        self.ecrire("tests/alpha_extra/test_alpha_extra.py", suite_tracee("alpha_extra", self.journal))
        self.valider("une suite au nom voisin")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("alpha", self.suites_lancees())
        self.assertNotIn("alpha_extra", self.suites_lancees(), resultat.stdout)


if __name__ == "__main__":
    unittest.main()
