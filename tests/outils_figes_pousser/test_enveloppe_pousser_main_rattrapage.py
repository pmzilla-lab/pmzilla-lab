"""
Stratégie de tests, lot 1 (change test-strategy-trunk-push, design D10 ; décision d'Ulysse du 10/12 ; revue d'Argus tour 2, F3 ; tâche 1.7) : LE RATTRAPAGE DU DOSSIER D'EXÉCUTION à l'appel suivant.

Contrat posé par ce test (tools/outils_figes/pousser_main.sh, produit seulement) :
  - après l'étape 4 (aucun verrou de fin vivant, dépôt sur main) et AVANT la suspension, quand le dossier d'exécution est en retard sur main par avance rapide, l'enveloppe lance
    « tools/run_worktree.sh update » UNE fois et imprime « dossier d'exécution : code <n> » ; ce code ne refuse jamais l'appel, qui continue à l'étape 5 (le refus qui suit garde son code) ;
  - le retard se lit par « tools/run_worktree.sh status » (code 8 : en retard sur main, cf. l'en-tête de run_worktree.sh) : HYPOTHÈSE de ce test, la spec ne nomme pas le détecteur ; à confirmer par Amelia ;
  - un dossier d'exécution à jour (status 0) : aucun update ; un refus avant l'étape 4 (arguments, dépôt hors main) : aucun update.

    uv run python tests/outils_figes_pousser/test_enveloppe_pousser_main_rattrapage.py
"""
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
from test_enveloppe_pousser_main import BRANCHE, Banc  # noqa: E402

class Rattrapage(Banc):
    def en_retard(self, code_update=None):
        (self.aux / "derriere").write_text("1\n", encoding="utf-8")
        if code_update is not None:
            (self.aux / "code-run.txt").write_text(f"{code_update}\n", encoding="utf-8")

    def mises_a_jour(self):
        return self.appels_run().count("update")

    def test_en_retard_un_refus_95_met_a_jour_une_fois_et_garde_son_code(self):
        self.en_retard()   # [16/12, D4] aucun relevé avant poussée : l'appel est refusé (95, relevé manquant) après le rattrapage
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertEqual(self.mises_a_jour(), 1, self.appels_run())
        self.assertIn("dossier d'exécution : code 0", self.sortie(r))
        self.assertEqual(self.main(), self.main_avant)
        self.assertEqual(self.origine(), self.main_avant)
        self.assertEqual([l.split("\t")[5] for l in self.ligne_poussees()], ["releve-manquant"])   # [16/12] une ligne de journal par cause de refus (D4) ; jamais « poussee »

    def test_un_update_reporte_code_7_ne_refuse_pas_et_n_change_pas_le_code(self):
        self.en_retard(code_update=7)
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertEqual(self.mises_a_jour(), 1, self.appels_run())
        self.assertIn("dossier d'exécution : code 7", self.sortie(r))

    def test_une_marque_de_nuit_restee_n_empeche_ni_le_rattrapage_ni_la_poussee(self):
        # voie 1 (change test-strategy-night-without-freeze, spec tooling-frozen-envelopes, « The frozen envelopes know no night mark ») : la suspension n'existe plus, jamais 93
        self.en_retard()
        self.prets()
        self.marque_nuit()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 0, self.sortie(r))
        self.assertEqual(self.main(), self.sommet)
        self.assertEqual(self.mises_a_jour(), 2, self.appels_run())   # le rattrapage, puis la mise à jour qui suit la poussée
        self.assertIn("dossier d'exécution : code 0", self.sortie(r))

    def test_un_update_reporte_puis_l_appel_suivant_pousse(self):
        self.prets()
        self.en_retard(code_update=7)
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 0, self.sortie(r))
        self.assertEqual(self.main(), self.sommet)
        self.assertEqual(self.origine(), self.sommet)
        self.assertEqual(self.mises_a_jour(), 2, self.appels_run())   # le rattrapage, puis la mise à jour qui suit la poussée (D2 étape 12)
        self.assertIn("dossier d'exécution : code 7", self.sortie(r))

    def test_a_jour_aucun_update_a_un_refus(self):
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertEqual(self.mises_a_jour(), 0, self.appels_run())
        self.assertNotIn("dossier d'exécution", self.sortie(r))

    def test_avant_l_etape_4_aucun_rattrapage(self):
        self.en_retard()
        r = self.va("a", "b", "c")
        self.assertEqual(r.returncode, 96, self.sortie(r))
        self.git("checkout", "-q", "-b", "ailleurs")   # dépôt hors de main : 95 à l'étape 4
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertEqual(self.mises_a_jour(), 0, self.appels_run())


if __name__ == "__main__":
    unittest.main()
