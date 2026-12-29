"""
Audit de nuit d'Argus du 17/12, constat H1 (masquage) : pousser_main.sh lance le lecteur de la plage du masquage sur le NOM « main », qu'une étiquette ou un fichier .git/main peut détourner
(plage vide, donc exigence du champ masquage sautée). Toutes les autres étapes utilisent la plage « $main_avant...$sommet », le SHA lu par rev-parse refs/heads/main.

Exigence : `clearance_masquage.py masking-range` reçoit la plage `<main lu au départ, 40 car.>...<sommet, 40 car.>`, jamais un nom de référence.
NB : test_enveloppe_pousser_main_releve_masquage.py::test_la_plage_est_lue_par_le_lecteur_unique_de_la_copie_figee exige encore `^main\\.\\.\\.` : il contredit cette exigence, à traiter par Ulysse et Argus (non modifié ici).

    uv run --with pyyaml python tests/outils_figes_pousser/test_enveloppe_pousser_main_plage_masquage_sur_sha.py
"""
import sys
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
import test_enveloppe_pousser_main_releve_masquage as rm  # noqa: E402

BRANCHE = rm.BRANCHE


class PlageSurLesSha(rm.Banc):
    def test_la_plage_du_masquage_est_main_avant_sommet_pas_le_nom_main(self):
        self.releve_avec(self.conforme())
        self.pousse(self.va(BRANCHE))
        a = [x for x in self.appels() if x["outil"] == "clearance_masquage"]
        self.assertEqual(len(a), 1, a)
        self.assertEqual(a[0]["argv"][1], f"{self.main_avant}...{self.sommet}")


if __name__ == "__main__":
    unittest.main()
