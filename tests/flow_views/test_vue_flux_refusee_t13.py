"""
`v_team_flow_inout` dans `contrats/vues-refusees.json` (fuite T13 : sa colonne `done` redonne un débit trimestriel masqué ailleurs ; R-20261126-118, refus tout de suite,
levée au groupe 7 avec la correction ; refus des vues fermées, tâche 15.4a).

    bash tests/run_all.sh flow_views

Même forme que le refus de `v_team_lead_time_throughput` (R-20261116-41), avec la cause nouvelle `t13` (la fuite est une relation entre vues, autre que D2 et T3). Ce test vérifie le
contenu du fichier pour cette vue, la cause admise par le schéma et par le lecteur, son refus par `show` et `masked-cells` et par ses colonnes quand le nom reçu est celui d'une vue
servie, et sa levée par `mock.patch` (retrait de l'entrée, comme à la levée de la vue) : le masquage propre de la vue, lui, ne change pas. Sans base : la lecture est simulée.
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
from test_masked_cells import COLONNES, lignes_de  # noqa: E402

FICHIER = RACINE / "contrats" / "vues-refusees.json"
SCHEMA = RACINE / "contrats" / "schemas" / "vues-refusees.schema.json"
VUE = "v_team_flow_inout"


def entrees() -> dict:
    return {e["view"]: e for e in json.loads(FICHIER.read_text(encoding="utf-8"))["refused"]}


def lancer(argv: list[str]):
    sortie, erreur = io.StringIO(), io.StringIO()
    with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), mock.patch.object(fv, "lire", side_effect=lambda vue, *a, **k: (COLONNES[vue], lignes_de(vue))), \
            contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(argv)
    return code, sortie.getvalue(), erreur.getvalue()


def phrase_show(langue: str, vue: str) -> str:
    return {"fr": f"vue {vue} : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié",
            "en": f"view {vue}: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published"}[langue]


def phrase_ligne(langue: str, vue: str) -> str:
    return {"fr": f"{vue} : refusée, masquage non garanti", "en": f"{vue}: refused, masking not guaranteed"}[langue]


def levee():
    """La vue levée en test : son entrée retirée de la liste et des signatures (patron de la levée d'une vue refusée)."""
    restantes = tuple(v for v in fv.VUES_MASQUAGE_NON_GARANTI if v != VUE)
    signatures = {v: s for v, s in fv.SIGNATURES_REFUSEES.items() if v != VUE}
    return mock.patch.object(fv, "VUES_MASQUAGE_NON_GARANTI", restantes), mock.patch.object(fv, "SIGNATURES_REFUSEES", signatures)


class LEntreeDuFichier(unittest.TestCase):
    def test_l_entree_porte_la_cause_t13_la_decision_et_la_signature(self):
        entree = entrees()[VUE]
        self.assertEqual(entree["cause"], "t13")
        self.assertEqual(entree["decisions"], ["R-20261126-118"])
        self.assertEqual(entree["signature"], ["type_group", "created", "done"])
        self.assertNotIn("signatureExclusions", entree)

    def test_le_schema_et_le_lecteur_admettent_la_cause_t13(self):
        self.assertIn("t13", fv.CAUSES_DE_REFUS)
        motif = json.loads(SCHEMA.read_text(encoding="utf-8"))["properties"]["refused"]["items"]["properties"]["cause"]["pattern"]
        self.assertEqual(motif, "^(d2|t3|t13)$")

    def test_le_lecteur_la_lit_sans_echec_ferme_et_aucune_autre_vue_ne_porte_sa_signature(self):
        self.assertFalse(fv.LISTE_ILLISIBLE)
        self.assertIn(VUE, fv.VUES_MASQUAGE_NON_GARANTI)
        for autre, colonnes in COLONNES.items():
            if autre != VUE:
                self.assertFalse(set(fv.SIGNATURES_REFUSEES[VUE]) <= set(colonnes), autre)


class LeRefus(unittest.TestCase):
    def test_la_couche_refuse_la_vue_par_son_nom_et_par_ses_colonnes(self):
        with self.assertRaises(fv.MasquageNonGaranti):
            fv.refuser_si_non_garanti(VUE)
        for nom_recu in (None, "v_team_status"):
            with self.assertRaises(fv.MasquageNonGaranti):
                fv.refuser_si_non_garanti(nom_recu, COLONNES[VUE])

    def test_show_refuse_la_vue_au_code_5_avec_la_phrase_de_chaque_langue(self):
        for langue in ("fr", "en"):
            for options in ([], ["--min-cell", "10"]):
                with self.subTest(langue=langue, options=options):
                    code, sortie, erreur = lancer(["--language", langue, "show", VUE, *options])
                    self.assertEqual(code, 5)
                    self.assertEqual(sortie, "")
                    self.assertEqual(erreur.splitlines(), [phrase_show(langue, VUE)])

    def test_masked_cells_donne_une_ligne_de_refus_pour_la_vue_et_le_code_5(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                code, sortie, erreur = lancer(["--language", langue, "masked-cells"])
                self.assertEqual((code, erreur), (5, ""))
                self.assertEqual([ligne for ligne in sortie.splitlines() if VUE in ligne], [phrase_ligne(langue, VUE)])


class LaLevee(unittest.TestCase):
    def test_vue_levee_en_test_show_la_sert_de_nouveau(self):
        liste, signatures = levee()
        with liste, signatures:
            code, sortie, _ = lancer(["--language", "en", "show", VUE])
        self.assertEqual(code, 0)
        self.assertNotEqual(sortie, "")


if __name__ == "__main__":
    unittest.main()
