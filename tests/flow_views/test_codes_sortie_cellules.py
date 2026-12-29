"""
Codes de sortie de masked-cells et masked-cell-keys de tools/flow_views.py (change masking-code-six-remnants, tâche 1.2 ; spec jira-flow-views, exigence « The masked-cells
commands end a completed read on exit 0 or 5 only »).

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -v

Sans base : la lecture des vues est simulée. Une vue refusée : toutes les lignes, puis exactement 5. Aucune vue refusée (liste vidée par le test) : exactement 0. Jamais 6.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from test_cles_masquees import BASE_JETABLE, lancer as lancer_cles  # noqa: E402
from test_masked_cells import lancer as lancer_cellules  # noqa: E402


class CodesDeSortie(unittest.TestCase):
    def liste_videe(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / "vues-refusees.json"
        chemin.write_text(json.dumps({"version": 1, "refused": [], "migrationGuard": []}), encoding="utf-8")
        fv.appliquer_liste_refusee(chemin)
        self.addCleanup(fv.appliquer_liste_refusee)          # rétablit la liste du dépôt

    def lancer_les_deux(self):
        code_cellules, sortie_cellules, _ = lancer_cellules(["masked-cells"])
        code_cles, sortie_cles, _, _ = lancer_cles(["masked-cell-keys"], env=BASE_JETABLE)
        return (code_cellules, sortie_cellules), (code_cles, sortie_cles)

    def test_une_vue_refusee_les_deux_commandes_impriment_tout_puis_sortent_5(self):
        self.assertTrue(fv.VUES_MASQUAGE_NON_GARANTI)
        (code_cellules, sortie_cellules), (code_cles, sortie_cles) = self.lancer_les_deux()
        self.assertEqual((code_cellules, code_cles), (5, 5))
        for vue in fv.VUES_MASQUAGE_NON_GARANTI:
            self.assertIn(vue, sortie_cellules)
        self.assertTrue([l for l in sortie_cles.splitlines() if l.startswith("cle ")])

    def test_aucune_vue_refusee_les_deux_commandes_sortent_0(self):
        self.liste_videe()
        self.assertEqual(fv.VUES_MASQUAGE_NON_GARANTI, ())
        (code_cellules, _), (code_cles, sortie_cles) = self.lancer_les_deux()
        self.assertEqual((code_cellules, code_cles), (0, 0))
        self.assertTrue([l for l in sortie_cles.splitlines() if l.startswith("cle ")])


if __name__ == "__main__":
    unittest.main()
