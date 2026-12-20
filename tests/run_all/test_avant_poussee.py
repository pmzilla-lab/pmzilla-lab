"""
test-strategy-simple-push, tâche 1.3 (design D2 ; R-20261216-14, -16) : le lancement avant poussée, `bash tests/run_all.sh --avant-poussee` : les gardes des données réelles
d'abord et jamais coupées, puis les suites exigées par le sélecteur (toutes, en exécution complète), jamais coupées elles non plus ; seul le reste des suites du produit est
coupé au plafond (RUN_ALL_PLAFOND_S) (ordre fixe, R-20261216-41) ; un worktree propre exigé, la session sans conteneur, le lancement complet nu
toujours refusé en session (code 6) et `--branch` refusé en code 2.

    python3 -m unittest discover -s tests/run_all -v

Vrais enfants : le lanceur copié, Git et unittest sur une fausse racine jetable (voir aide_avant_poussee.py). Faux : le sélecteur, tools/ci_local.sh (qui note ses appels), la
doublure de tools/porte_masquage.py. Les durées estimées viennent du fichier des durées du lanceur (RUN_ALL_DURATIONS), jamais d'une horloge à attendre.
Hypothèses de forme laissées à Amelia, à dire à Ulysse si elle choisit autrement : plafond en secondes entières dans RUN_ALL_PLAFOND_S ; ligne de coupe
`run_all : suites produit coupées au plafond : <n> (<noms séparés par ", ">) ; elles tournent la nuit`.
Non couvert ici : les gardes `voie_protegee` et `migrations_groupees` lancées quand la plage touche leurs chemins (chemins non fixés par la spec) ; l'absence de ces deux gardes quand
la plage ne les touche pas est couverte.
"""
import re
import unittest

from aide_avant_poussee import (AUTRES_GARDES, DepotFaux, GARDES, LIGNE_SALE, MASQUAGE, PRODUIT, TOUJOURS, selecteur, suite_tracee)


def _fin(evenements, suites):
    return max(evenements[("fin", s)] for s in suites)


def _debut(evenements, suites):
    return min(evenements[("debut", s)] for s in suites)


class GardesPuisProduit(DepotFaux):
    def test_les_deux_gardes_toujours_lancees_finissent_avant_la_premiere_suite_de_produit(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        evenements = self.evenements()
        self.assertTrue({"secret_scan", "identifiants_personnels", "alpha"} <= self.suites_lancees(), resultat.stdout)
        self.assertLess(_fin(evenements, TOUJOURS), _debut(evenements, ("alpha",)))

    def test_une_garde_nommee_par_le_selecteur_ne_tourne_qu_une_fois(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        lignes = [l for l in (self.journal.read_text().splitlines() if self.journal.exists() else []) if l.startswith("debut secret_scan ")]
        self.assertEqual(len(lignes), 1, "le sélecteur nomme secret_scan : elle ne repart pas dans la partie produit")

    def test_garde_jamais_coupee_au_plafond_exigee_lancee_et_reste_coupe(self):
        self.ecrire("tests/secret_scan/test_secret_scan.py", suite_tracee("secret_scan", self.journal, pause=1.5))   # le temps réel dépasse à lui seul le plafond
        self.git("add", "-A")
        self.valider("garde lente")
        self.ecrire_durees({"secret_scan": 5, "identifiants_personnels": 5, "alpha": 1})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels"} <= {s for (e, s) in self.evenements() if e == "fin"}, "chaque garde va à son terme")
        self.assertIn("alpha", {s for (e, s) in self.evenements() if e == "fin"}, "alpha, nommée par le sélecteur, est exigée : jamais coupée")
        self.assertEqual(self.suites_lancees() & {"beta", "gamma"}, set(), "le reste, non exigé, est coupé quand les gardes seules dépassent le plafond")

    def test_les_trois_gardes_de_masquage_sont_lancees_quand_la_plage_touche_la_liste_de_masquage(self):
        self.ecrire("mothra/masquage/regle.py", "x = 1\n")
        self.valider("un chemin du masquage")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(MASQUAGE) <= self.suites_lancees(), resultat.stdout)
        evenements = self.evenements()
        self.assertLess(_fin(evenements, MASQUAGE), _debut(evenements, ("alpha",)))

    def test_aucune_garde_de_masquage_ni_autre_garde_quand_la_plage_ne_touche_aucun_de_leurs_chemins(self):
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.suites_lancees() & (set(MASQUAGE) | set(AUTRES_GARDES)), set())


class ProduitCoupeAuPlafond(DepotFaux):
    def setUp(self):
        super().setUp()
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels", "alpha", "beta", "gamma")))
        self.valider("sélection de trois suites de produit")
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 40})

    def test_les_suites_non_exigees_qui_depasseraient_le_plafond_ne_sont_pas_lancees_et_sont_nommees(self):
        # Ordre fixe (R-20261216-41) : seul le reste, non nommé par le sélecteur, peut être coupé ; alpha est exigée.
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels", "alpha")))
        self.valider("sélecteur : alpha seule exigée")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 0, "une suite coupée n'est jamais rouge : " + resultat.stdout)
        self.assertEqual(self.suites_lancees() & set(PRODUIT), {"alpha"}, "l'exigée d'abord ; le reste dépasserait")
        m = re.search(r"run_all : suites produit coupées au plafond : (\d+) \(([^)]*)\) ; elles tournent la nuit", resultat.stdout)
        self.assertIsNotNone(m, resultat.stdout)
        self.assertEqual((int(m.group(1)), set(m.group(2).split(", "))), (2, {"beta", "gamma"}))

    def test_sans_depassement_aucune_ligne_de_coupe(self):
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.suites_lancees() & set(PRODUIT), set(PRODUIT))
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)

    def test_l_execution_complete_exigee_fait_de_toute_suite_de_produit_une_exigee_jamais_coupee(self):
        # R-20261216-41 : exécution complète (sélecteur code 3) = toutes les suites exigées, la porte peut dépasser le plafond.
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("sélecteur : exécution complète exigée")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="110")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        lancees = self.suites_lancees()
        self.assertTrue(set(PRODUIT) <= lancees, f"aucune suite coupée : {set(PRODUIT) - lancees}\n{resultat.stdout}")
        self.assertTrue(set(TOUJOURS) <= lancees)
        self.assertNotIn("suites produit coupées au plafond", resultat.stdout)

    def test_l_execution_complete_exigee_lance_tout_sous_un_plafond_large(self):
        self.ecrire("tools/select_suites.py", selecteur((), code=3))
        self.valider("sélecteur : exécution complète exigée")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="480")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(PRODUIT) <= self.suites_lancees(), resultat.stdout)


class RefusDeLaForme(DepotFaux):
    def test_un_fichier_suivi_modifie_donne_le_code_2_sans_suite_ni_releve(self):
        self.ecrire("notes.txt", "modifié\n")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 2, resultat.stdout)
        self.assertIn(LIGNE_SALE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())
        self.assertFalse(self.dossier_releves.exists() and list(self.dossier_releves.iterdir()))

    def test_main_et_tete_detachee_donnent_le_code_2_sans_suite(self):
        self.git("checkout", "-q", "main")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual((resultat.returncode, LIGNE_SALE in resultat.stdout), (2, True), resultat.stdout)
        self.git("checkout", "-q", "--detach", "feat/x")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual((resultat.returncode, LIGNE_SALE in resultat.stdout), (2, True), resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())

    def test_seule_la_forme_nue_est_admise(self):
        for arguments in (("--avant-poussee", "alpha"), ("--avant-poussee", "--staged"), ("--avant-poussee", "--mac"), ("--avant-poussee", "--portable"),
                          ("alpha", "--avant-poussee")):
            with self.subTest(arguments=arguments):
                resultat = self.lancer(*arguments)
                self.assertEqual(resultat.returncode, 2, resultat.stdout)
                self.assertEqual(self.suites_lancees(), set())

    def test_l_option_branche_retiree_donne_le_code_2_et_aucune_suite_en_session_comme_hors_session(self):
        for session in ("1", None):
            with self.subTest(session=session):
                resultat = self.lancer("--branch", session=session)
                self.assertEqual(resultat.returncode, 2, resultat.stdout)
                self.assertEqual(self.suites_lancees(), set())


class EnSession(DepotFaux):
    def test_le_lancement_avant_poussee_tourne_sur_le_mac_sans_appeler_le_conteneur(self):
        resultat = self.lancer("--avant-poussee", session="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"secret_scan", "identifiants_personnels", "alpha"} <= self.suites_lancees(), resultat.stdout)
        self.assertEqual(self.appels_ci(), [], "aucun appel de tools/ci_local.sh")

    def test_le_lancement_complet_nu_reste_refuse_en_session_code_6(self):
        resultat = self.lancer(session="1")
        self.assertEqual(resultat.returncode, 6, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())
        self.assertEqual(self.appels_ci(), [])


if __name__ == "__main__":
    unittest.main()
