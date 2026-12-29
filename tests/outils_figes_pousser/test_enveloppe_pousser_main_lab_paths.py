"""
Stratégie de tests, lot 1 (change test-strategy-trunk-push, design D10 ; revue d'Argus tour 4, H3 ; arbitrage d'Ulysse du 10/12) : L'ENVELOPPE EXIGE L'EMPREINTE DE copie/tools/lab_paths.sh.

Contrat posé par ce test (tools/outils_figes/pousser_main.sh) : la copie figée de run_worktree.sh source lab_paths.sh de son propre dossier ; l'enveloppe l'exige donc de fige_verifier (même liste que celle de la
ligne des copies, ci_local.sh la tient déjà) : un lab_paths.sh modifié ou absent du relevé donne 97 avant toute action, rien n'est poussé, rien n'est lancé. Le banc est celui de test_enveloppe_pousser_main.py.

    uv run python tests/outils_figes_pousser/test_enveloppe_pousser_main_lab_paths.py
"""
import re
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
from test_enveloppe_pousser_main import BRANCHE, ENVELOPPE, SOURCE, Banc  # noqa: E402

LAB_PATHS = "copie/tools/lab_paths.sh"


class EmpreinteLabPaths(Banc):
    def poser_lab_paths(self):
        self.ecrire(self.figes / "copie" / "tools" / "lab_paths.sh", "# faux lab_paths.sh de la copie figée\n")
        self.releve()
        self.prets()

    def rien_n_a_bouge(self, r):
        self.assertEqual(r.returncode, 97, self.sortie(r))
        self.assertTrue(r.stderr.strip(), "un refus s'explique")
        self.assertEqual(self.main(), self.main_avant)
        self.assertEqual(self.origine(), self.main_avant)
        self.assertEqual(self.appels(), [], "un contrôle a été lancé avant le refus")
        self.assertEqual(self.appels_run(), [])
        self.assertEqual(self.ligne_poussees(), [])

    def test_un_lab_paths_de_la_copie_modifie_donne_97_et_rien_ne_bouge(self):
        self.poser_lab_paths()
        chemin = self.figes / LAB_PATHS
        chemin.write_text(chemin.read_text(encoding="utf-8") + "\n# modifié\n", encoding="utf-8")
        self.rien_n_a_bouge(self.va(BRANCHE))

    def test_un_releve_sans_la_ligne_de_lab_paths_donne_97_et_rien_ne_bouge(self):
        self.poser_lab_paths()
        releve = self.figes / "empreintes.sha256"
        lignes = [l for l in releve.read_text(encoding="utf-8").splitlines() if not l.endswith("  " + LAB_PATHS)]
        self.ecrire(releve, "\n".join(lignes) + "\n")
        self.rien_n_a_bouge(self.va(BRANCHE))

    def test_la_ligne_de_verification_nomme_lab_paths(self):
        texte = (SOURCE / ENVELOPPE).read_text(encoding="utf-8")
        lignes = [l for l in texte.splitlines() if l.startswith("fige_verifier ")]
        self.assertEqual(len(lignes), 1, lignes)
        self.assertIn(LAB_PATHS, lignes[0].split())


if __name__ == "__main__":
    unittest.main()
