"""
La vue de l'attente de gouvernance des epics, refusée par le lecteur dès sa création (conviction 2, tranche 0, tâche 3.1 ; conception D19 ; exigence « Epic conviction views
refused by the reader from their creation »).

    bash tests/run_all.sh flow_views

La vue entre dans la liste fermée VUES, dans le fichier des vues refusées avec sa signature, et dans le contrat de Mothra, dans le même état de l'arbre : `show` au plancher et
avec `--min-cell 10`, et `masked-cells`, sortent au code 5 avec la phrase existante et n'impriment aucune cellule ; `refuser_si_non_garanti` la refuse par ses colonnes sans nom.
Sans base : la lecture des vues est simulée. La levée du refus est une autre branche, après le passage vert de l'oracle exhaustif (D19).
Remplace : rien. Retrait : avec la levée du refus de la vue.
"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_masked_cells import COLONNES, lignes_de  # noqa: E402

FICHIER = RACINE / "contrats" / "vues-refusees.json"
CONTRAT = RACINE / "contrats" / "vues.json"
VUE = "v_epic_governance_wait"
SIGNATURE = ["skipped_governance_n", "median_share_pct", "p85_share_pct"]       # D19 : les colonnes qu'aucune autre vue ne porte ensemble
COLONNES_DE_LA_VUE = ["period", "epics_n", "skipped_governance_n", "truncated_history_n", "median_days", "p85_days", "median_share_pct", "p85_share_pct"]


def entrees() -> dict:
    return {e["view"]: e for e in json.loads(FICHIER.read_text(encoding="utf-8"))["refused"]}


def lancer(argv: list[str]):
    sortie, erreur = io.StringIO(), io.StringIO()
    with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), mock.patch.object(fv, "lire", side_effect=lambda vue, *a, **k: (COLONNES[vue], lignes_de(vue))), \
            contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(argv)
    return code, sortie.getvalue(), erreur.getvalue()


def phrase_show(langue: str) -> str:
    return {"fr": f"vue {VUE} : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié",
            "en": f"view {VUE}: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published"}[langue]


def phrase_ligne(langue: str) -> str:
    return {"fr": f"{VUE} : refusée, masquage non garanti", "en": f"{VUE}: refused, masking not guaranteed"}[langue]


class LaVueEstDansLesListes(unittest.TestCase):
    def test_elle_est_dans_la_liste_fermee_du_lecteur_et_dans_le_contrat(self):
        self.assertIn(VUE, fv.VUES)
        self.assertEqual(COLONNES[VUE], COLONNES_DE_LA_VUE)
        contrat = {v["name"] for v in json.loads(CONTRAT.read_text(encoding="utf-8"))["views"]}
        self.assertIn(VUE, contrat)

    def test_elle_est_dans_le_fichier_des_vues_refusees_avec_sa_signature_de_d19(self):
        self.assertIn(VUE, entrees())
        self.assertEqual(entrees()[VUE]["signature"], SIGNATURE)
        self.assertIn(entrees()[VUE]["cause"], ("d2", "t3"))
        self.assertFalse(fv.LISTE_ILLISIBLE)
        self.assertIn(VUE, fv.VUES_MASQUAGE_NON_GARANTI)
        self.assertEqual(list(fv.SIGNATURES_REFUSEES[VUE]), SIGNATURE)

    def test_elle_n_est_pas_dans_la_garde_des_migrations_ni_levee_dans_la_branche_de_sa_creation(self):
        garde = {g["view"] for g in json.loads(FICHIER.read_text(encoding="utf-8"))["migrationGuard"]}
        self.assertNotIn(VUE, garde)
        self.assertIn(VUE, fv.VUES_MASQUAGE_NON_GARANTI)

    def test_chaque_vue_refusee_a_sa_signature_et_la_signature_est_distinctive(self):
        for vue in fv.VUES_MASQUAGE_NON_GARANTI:
            self.assertIn(vue, fv.SIGNATURES_REFUSEES, vue)
        autres = [vue for vue in fv.VUES if vue != VUE]
        for vue in autres:
            self.assertFalse(all(c in COLONNES[vue] for c in SIGNATURE), f"la signature de {VUE} est portée par {vue}")


class LeRefus(unittest.TestCase):
    def test_la_couche_refuse_la_vue_par_son_nom_et_par_ses_colonnes_sans_nom(self):
        with self.assertRaises(fv.MasquageNonGaranti):
            fv.refuser_si_non_garanti(VUE)
        for nom_recu in (None, "v_team_status"):
            with self.subTest(nom_recu=nom_recu):
                with self.assertRaises(fv.MasquageNonGaranti) as refus:
                    fv.refuser_si_non_garanti(nom_recu, COLONNES[VUE])
                self.assertEqual(refus.exception.vue, VUE)

    def test_show_refuse_au_plancher_et_a_un_seuil_releve_au_code_5_sans_aucune_cellule(self):
        for langue in ("fr", "en"):
            for options in ([], ["--min-cell", "10"]):
                with self.subTest(langue=langue, options=options):
                    code, sortie, erreur = lancer(["--language", langue, "show", VUE, *options])
                    self.assertEqual(code, 5)
                    self.assertEqual(sortie, "")
                    self.assertEqual(erreur.splitlines(), [phrase_show(langue)])

    def test_masked_cells_donne_la_ligne_de_refus_de_la_vue_et_sort_au_code_5_apres_toutes_les_lignes(self):
        for langue in ("fr", "en"):
            for options in ([], ["--min-cell", "10"]):
                with self.subTest(langue=langue, options=options):
                    code, sortie, erreur = lancer(["--language", langue, "masked-cells", *options])
                    self.assertEqual((code, erreur), (5, ""))
                    self.assertEqual([ligne for ligne in sortie.splitlines() if VUE in ligne], [phrase_ligne(langue)])

    def test_list_nomme_la_vue_dans_les_deux_langues(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                code, sortie, _ = lancer(["--language", langue, "list"])
                self.assertEqual(code, 0)
                self.assertTrue(any(ligne.strip().startswith(VUE) for ligne in sortie.splitlines()))
                self.assertIn(f"desc_{VUE}", CATALOGS[langue])


if __name__ == "__main__":
    unittest.main()
