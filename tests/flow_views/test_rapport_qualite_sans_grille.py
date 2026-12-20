"""
Refus de masquage du rapport de qualité quand le socle de la grille est absent (édition publique : tools/story_quality_grid.json est exclu à dessein ; décision R-20261208-54).

    bash tests/run_all.sh flow_views

Le chemin du socle est remplacé dans le test seulement, par un fichier qui n'existe pas dans un dossier jetable. Pour chaque vue de qualité refusée, le rapport sort au code 5 avec la
phrase du catalogue de flow_views (français et anglais), sans rien sur la sortie standard et sans aucune lecture de vue : jamais GridError, jamais KeyError (la clé grid_missing n'est pas
dans ce catalogue), jamais le code 3 du socle absent. Le refus de masquage passe avant la lecture du socle. Sans base ; données synthétiques.

Remplace : rien. Retrait : jamais.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402


def phrase_show(langue: str, vue: str) -> str:
    return {"fr": f"vue {vue} : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié",
            "en": f"view {vue}: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published"}[langue]


class LeRapportRefuseAvantLeSocle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sans_grille = Path(self.tmp.name) / "story_quality_grid.json"      # n'existe pas : l'édition publique n'a pas le socle

    def lancer(self, langue: str):
        import story_quality_report as rapport
        sortie, erreur = io.StringIO(), io.StringIO()
        args = mock.Mock(name="args")
        args.name, args.json, args.language = "serie", True, langue
        lire = mock.Mock(side_effect=AssertionError("aucune lecture avant le refus"))
        with mock.patch.object(rapport, "CORE_GRID_FILE", self.sans_grille), mock.patch.object(rapport, "lire_vue", lire), \
                mock.patch.object(rapport, "reglages_rapport", return_value=(0.45, 5)), mock.patch.object(rapport, "lire_surcouche", return_value=None), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            try:
                code = rapport.lancer(args, {}, fv.Messages(CATALOGS, langue))
            except Exception as exception:      # GridError ou KeyError : l'échec attendu du code actuel, dit clairement
                self.fail(f"le rapport a levé {type(exception).__name__}({exception}) au lieu du refus de masquage (code 5)")
        return code, sortie.getvalue(), erreur.getvalue(), lire

    def test_le_socle_est_bien_absent(self):
        self.assertFalse(self.sans_grille.exists())

    def test_la_liste_declaree_refuse_le_rapport_au_code_5_sans_le_socle(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                code, sortie, erreur, lire = self.lancer(langue)
                self.assertEqual((code, sortie, lire.call_count), (5, "", 0))
                self.assertIn(phrase_show(langue, "quality_by_product"), erreur.splitlines())

    def test_chaque_vue_de_qualite_refusee_seule_arrete_le_rapport_au_code_5_sans_le_socle(self):
        for langue in ("fr", "en"):
            for vue in ("quality_by_team", "quality_by_product"):
                with self.subTest(langue=langue, vue=vue), mock.patch.object(fv, "VUES_MASQUAGE_NON_GARANTI", (vue,)):
                    code, sortie, erreur, lire = self.lancer(langue)
                    self.assertEqual((code, sortie, lire.call_count), (5, "", 0))
                    self.assertEqual(erreur.splitlines(), [phrase_show(langue, vue)])


if __name__ == "__main__":
    unittest.main()
