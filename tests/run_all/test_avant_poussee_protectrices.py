"""
Change test-strategy-fill-removal (R-818 ; design D1 ; spec tooling-simple-push, « The protective suites run at every push ») : sous le code 0 du sélecteur, le lancement avant poussée lance les suites
de tests/suites_protectrices.txt (union de main et du sommet), liées à la branche ou non ; liste absente au sommet ou nom sans suite : toutes les suites du produit.

    python3 -m unittest discover -s tests/run_all -p 'test_avant_poussee_protectrices.py' -v

Vrais enfants : le lanceur copié, Git et unittest sur une fausse racine jetable (aide_avant_poussee.py). Les durées estimées au-delà du plafond font qu'une protectrice non exigée ne tournerait pas
dans un remplissage : le test ne passe que si elle est exigée.
"""
import unittest

from aide_avant_poussee import DepotFaux, PRODUIT, TOUJOURS, selecteur, suite_tracee

PROTECTRICES = ("prot_a", "prot_b")
LISTE = "tests/suites_protectrices.txt"
INTROUVABLE = "run_all : suite protectrice introuvable : %s : exécution complète"


class ProtectricesSousLeCode0(DepotFaux):
    """La fausse racine, plus prot_a et prot_b, nommées par la liste à la base (main) ; le sélecteur par défaut (code 0) nomme alpha seule côté produit."""

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        for nom in PROTECTRICES:
            self.ecrire(f"tests/{nom}/test_{nom}.py", suite_tracee(nom, self.journal))
        self.ecrire(LISTE, "# suites protectrices de la fausse racine\n" + "".join(f"{n}\n" for n in PROTECTRICES))
        self.valider("les protectrices à la base")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "feat/x")
        self.git("-c", "user.email=t@example.org", "-c", "user.name=test", "rebase", "-q", "main")

    def fins(self):
        return {s for (e, s) in self.evenements() if e == "fin"}

    def debuts(self, suite):
        return len([l for l in self.journal.read_text().splitlines() if l.startswith(f"debut {suite} ")])

    def test_scenario_une_protectrice_non_liee_tourne_en_entier(self):
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue({"alpha", *PROTECTRICES} <= self.fins(), resultat.stdout)
        self.assertFalse({"beta", "gamma"} & self.suites_lancees(), resultat.stdout)
        self.assertEqual(sorted(self.releve()["produit"]["lancees"]), ["alpha", *PROTECTRICES])

    def test_scenario_une_protectrice_deja_exigee_ou_au_plancher_tourne_une_fois(self):
        self.ecrire("tools/select_suites.py", selecteur(TOUJOURS + ("alpha", "prot_a")))
        self.ecrire("tests/socle_poussee.txt", "prot_b\n")
        self.valider("prot_a exigée, prot_b au plancher")
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual([self.debuts(s) for s in ("alpha", *PROTECTRICES)], [1, 1, 1], resultat.stdout)

    def test_scenario_une_protectrice_rouge_rend_le_releve_rouge(self):
        self.ecrire("tests/prot_a/test_prot_a.py", suite_tracee("prot_a", self.journal, ok=False))
        self.valider("prot_a rouge sur la branche, verte à la base")
        self.ecrire_durees({"alpha": 5, "prot_a": 600, "prot_b": 5})
        resultat = self.lancer("--avant-poussee")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.releve()["verdict"], "rouge")

    def test_scenario_un_nom_retire_sur_la_branche_reste_exige(self):
        self.ecrire(LISTE, "prot_a\n")
        self.valider("la branche retire prot_b")
        self.ecrire_durees({"alpha": 5, "prot_a": 600, "prot_b": 600})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertTrue(set(PROTECTRICES) <= self.fins(), resultat.stdout)

    def test_scenario_la_liste_absente_au_sommet_donne_l_execution_complete(self):
        self.git("rm", "-q", LISTE)
        self.valider("la branche retire la liste")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn(INTROUVABLE % "suites_protectrices.txt", resultat.stdout)
        self.assertTrue(set(PRODUIT) <= self.fins(), resultat.stdout)

    def test_scenario_un_nom_sans_suite_donne_l_execution_complete(self):
        self.ecrire(LISTE, "fantome\n")
        self.valider("un nom sans suite")
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn(INTROUVABLE % "fantome", resultat.stdout)
        self.assertTrue(set(PRODUIT) <= self.fins(), resultat.stdout)


if __name__ == "__main__":
    unittest.main()
