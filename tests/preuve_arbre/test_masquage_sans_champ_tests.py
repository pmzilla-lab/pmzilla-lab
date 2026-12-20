"""
tools/preuve_arbre.py, preuve courte (change train-proof-time-tooling-family, DN5, R-20261207-111) : avec `exiger_tests`, le champ `tests` de la sortie de `finish_checks.py masking-range --tests` est exigé
(liste de textes), que `paths` soit vide ou non ; un champ absent est un calcul impossible, jamais « aucune suite de masquage ». La porte légère ne lit pas `tests` (MASQUAGE_VIDE reste admis).

    bash tests/run_all.sh preuve_arbre
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_courte import AvecDepotCourt, sortie  # noqa: E402
from test_legere import MASQUAGE_VIDE  # noqa: E402

import preuve_arbre  # noqa: E402


class ChampTestsExige(AvecDepotCourt):
    def test_chemins_vides_et_champ_tests_absent_est_un_calcul_impossible(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 0), masquage=(MASQUAGE_VIDE, 0)), (None, "calcul impossible"))

    def test_chemins_listes_et_champ_tests_absent_est_un_calcul_impossible(self):
        sommet = self.branche({"db/m.sql": "SELECT 1;\n"})
        masquage = (json.dumps({"format": 1, "paths": ["db/m.sql"]}), 0)
        self.assertEqual(self.court(sommet, plage=(sortie("zeta"), 0), masquage=masquage), (None, "calcul impossible"))

    def test_chemins_vides_et_champ_tests_vide_donne_un_ensemble(self):
        sommet = self.branche({"tools/x.py": "y\n"})
        court, raison = self.court(sommet, plage=(sortie("zeta"), 0), masquage=('{"format": 1, "paths": [], "tests": []}', 0))
        self.assertIsNone(raison)
        self.assertIn("zeta", court.conteneur)

    def test_la_porte_legere_ne_lit_pas_le_champ_tests(self):
        sommet = self.branche({"openspec/changes/a/proposal.md": "z\n"})
        outils = self.outils_doubles(masquage=(MASQUAGE_VIDE, 0))
        ensemble, raison = preuve_arbre.documentaire(self.depot, self.base, sommet, outils=outils)
        self.assertIsNone(raison)
        self.assertIsNotNone(ensemble)


if __name__ == "__main__":
    unittest.main()
