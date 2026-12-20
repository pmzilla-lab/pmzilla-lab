"""
Les six refus de D2 restent en place pendant la correction (change masking-sums, groupe 25, tâche 25.3 ; conception D19, « Refusals kept »).

    bash tests/run_all.sh flow_views

Les six vues de D2 (v_team_fix_version_lag, v_team_jira_ids, v_teams, quality_by_team, quality_by_product, v_version_quality_photo) ne sont levées qu'à la tâche 26.7,
vue par vue, après la migration appliquée sur la vraie base (tâche 29.3) et la revue Opus de la tâche 28.3. Ces tests sont VERTS SUR MAIN PAR CONSTRUCTION (règle de tête du
groupe 24) : ils gardent contre une levée anticipée, ils ne sont pas rouges avant du code. Ils s'ajoutent à tests/flow_views/test_refus_vues_d2.py sans le toucher : `show`
refuse chacune des six vues, dans les deux langues, au code 5 avec la phrase du catalogue et rien sur la sortie standard, sans aucune connexion.
Remplace : rien. Retrait : un test tombe vue par vue avec la levée de sa vue (tâche 26.7), le fichier avec la dernière.
"""
import contextlib
import io
import sys
import unittest
from unittest import mock
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_masked_cells import COLONNES, lignes_de  # noqa: E402  (les colonnes de chaque vue, sans toucher à ce fichier)

SIX_VUES = ("v_team_fix_version_lag", "v_team_jira_ids", "v_teams", "quality_by_product", "v_version_quality_photo")      # quality_by_team levée (tâche 26.7, R-20261124-48) : le nom reste, la liste a perdu une vue


def lire(vue, *args, **kwargs):
    return COLONNES[vue], lignes_de(vue)


def lancer(argv, configure=fv.PLANCHER):
    sortie, erreur = io.StringIO(), io.StringIO()
    with mock.patch.object(fv, "seuil_configure", return_value=configure), mock.patch.object(fv, "lire", side_effect=lire), \
            contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(argv)
    return code, sortie.getvalue(), erreur.getvalue()


def phrase(vue, langue="fr"):
    return CATALOGS[langue]["masking_not_guaranteed"].format(view=vue)


class RefusEnPlace(unittest.TestCase):
    def test_les_six_vues_sont_dans_les_deux_listes(self):
        for vue in SIX_VUES:
            self.assertIn(vue, fv.VUES_MASQUAGE_NON_GARANTI, vue)
            self.assertIn(vue, fv.SIGNATURES_REFUSEES, vue)

    def test_show_refuse_chaque_vue_avec_le_code_5_et_la_phrase(self):
        for vue in SIX_VUES:
            for langue in ("fr", "en"):
                with self.subTest(vue=vue, langue=langue):
                    code, sortie, erreur = lancer(["--language", langue, "show", vue])
                    self.assertEqual((code, sortie), (5, ""))
                    self.assertEqual(erreur.splitlines(), [phrase(vue, langue)])

    def test_la_phrase_de_refus_est_celle_de_d19(self):
        self.assertEqual(phrase("v_teams"), "vue v_teams : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié")
        self.assertEqual(phrase("v_teams", "en"), "view v_teams: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published")


if __name__ == "__main__":
    unittest.main()
