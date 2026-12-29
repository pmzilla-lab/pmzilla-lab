"""
Refus fermé des sept vues refusées aux sessions : cinq de D2 (R-20261116-35, -40 ; correction de D2 : change à venir, R-20261116-36) et deux fermées par
masking-optional (R-20261222-147).

    bash tests/run_all.sh flow_views

Le refus est décidé dans la couche de service au-dessus de `masquer_vue` (`refuser_si_non_garanti`, R-20261116-43), qui reste pure et inchangée ; il n'est jamais décidé
dans la mise en forme de `show` ni de `masked-cells` : aucune cellule d'une vue refusée n'est servie, quel que soit le seuil. `show` sort au code 5 avec la phrase du catalogue (français ou anglais), `masked-cells` donne une ligne de refus par vue refusée,
compte les autres vues comme avant et sort au code 5. La liste déclarée est en un seul endroit et se lit sans toucher au reste. Les vues du cycle et le plancher
ne changent pas. Sans base : la lecture des vues est simulée ; données synthétiques seulement.
"""
import ast
import contextlib
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_masked_cells import COLONNES, GROS, PETIT, NOM_DISTINCTIF, lignes_de  # noqa: E402  (les colonnes et les lignes de test, sans toucher à ce fichier)

REFUSEES = ("v_team_fix_version_lag", "v_team_jira_ids", "v_teams", "quality_by_product", "v_version_quality_photo",
            "v_team_blocked_share", "v_team_open_age")      # fermées aux sessions seules (masking-optional, D9, R-20261222-147)
SERVIES = tuple(v for v in fv.VUES if v not in REFUSEES)


def lire(vue, *args, **kwargs):
    return COLONNES[vue], lignes_de(vue)


def lancer(argv: list[str], configure: int = fv.PLANCHER):
    sortie, erreur = io.StringIO(), io.StringIO()
    with mock.patch.object(fv, "seuil_configure", return_value=configure), mock.patch.object(fv, "lire", side_effect=lire), \
            contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
        code = fv.main(argv)
    return code, sortie.getvalue(), erreur.getvalue()


def phrase_show(langue: str, vue: str) -> str:
    return {"fr": f"vue {vue} : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié",
            "en": f"view {vue}: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published"}[langue]


def phrase_ligne(langue: str, vue: str) -> str:
    return {"fr": f"{vue} : refusée, masquage non garanti", "en": f"{vue}: refused, masking not guaranteed"}[langue]


class LaListeDeclaree(unittest.TestCase):
    def test_la_liste_declaree_est_exactement_les_sept_vues(self):
        self.assertEqual(set(fv.VUES_MASQUAGE_NON_GARANTI), set(REFUSEES))
        self.assertEqual(len(fv.VUES_MASQUAGE_NON_GARANTI), 7)

    def test_les_deux_refus_de_masking_optional_portent_la_cause_d2_la_decision_et_leur_signature(self):
        entrees = {e["view"]: e for e in json.loads((RACINE / "contrats" / "vues-refusees.json").read_text(encoding="utf-8"))["refused"]}
        for vue, signature in (("v_team_blocked_share", ["blocked_n", "blocked", "share_percent"]),
                               ("v_team_open_age", ["team", "status_category", "age_bucket"])):
            with self.subTest(vue=vue):
                self.assertEqual((entrees[vue]["cause"], entrees[vue]["decisions"], entrees[vue]["signature"]), ("d2", ["R-20261222-147"], signature))

    def test_chaque_vue_de_la_liste_est_une_vue_de_la_liste_fermee(self):
        for vue in fv.VUES_MASQUAGE_NON_GARANTI:
            self.assertIn(vue, fv.VUES)

    def test_la_part_de_depart_ne_fuit_pas_et_n_est_pas_dans_la_liste(self):
        self.assertNotIn("v_team_fix_version_share", fv.VUES_MASQUAGE_NON_GARANTI)

    def test_le_code_5_est_libre_dans_le_lecteur(self):
        pris = {0, 1, 2, 3, fv.CODE_MASQUAGE_INSTABLE, fv.CODE_REGLAGES_ILLISIBLES}        # 2 : l'analyseur d'arguments
        self.assertEqual(fv.CODE_MASQUAGE_NON_GARANTI, 5)
        self.assertNotIn(fv.CODE_MASQUAGE_NON_GARANTI, pris)

    def test_les_deux_phrases_sont_dans_le_catalogue_de_chaque_langue(self):
        for langue in ("fr", "en"):
            for cle in ("masking_not_guaranteed", "masked_cells_not_guaranteed"):
                self.assertIn(cle, CATALOGS[langue])
        self.assertEqual(CATALOGS["fr"]["masked_cells_not_guaranteed"].format(view="V"), "V : refusée, masquage non garanti")
        self.assertEqual(CATALOGS["en"]["masked_cells_not_guaranteed"].format(view="V"), "V: refused, masking not guaranteed")


class LaCoucheDeService(unittest.TestCase):
    """R-20261116-43 : le refus est décidé dans la couche qui sert les cellules, au-dessus de masquer_vue, qui reste pure et inchangée."""

    def test_la_couche_refuse_chaque_vue_refusee_par_son_nom(self):
        for vue in REFUSEES:
            with self.subTest(vue=vue), self.assertRaises(fv.MasquageNonGaranti) as ctx:
                fv.refuser_si_non_garanti(vue)
            self.assertEqual(ctx.exception.vue, vue)

    def test_la_couche_refuse_une_vue_refusee_deduite_des_colonnes_meme_sans_nom(self):
        for vue in REFUSEES:
            for nom_recu in (None, "v_team_status"):
                with self.subTest(vue=vue, nom_recu=nom_recu), self.assertRaises(fv.MasquageNonGaranti):
                    fv.refuser_si_non_garanti(nom_recu, COLONNES[vue])

    def test_la_couche_ne_refuse_aucune_vue_servie_ni_par_son_nom_ni_par_ses_colonnes(self):
        for vue in SERVIES:
            with self.subTest(vue=vue):
                self.assertIsNone(fv.refuser_si_non_garanti(vue))
                self.assertIsNone(fv.refuser_si_non_garanti(None, COLONNES[vue]))

    def test_chaque_vue_refusee_a_sa_signature_de_colonnes(self):
        self.assertEqual(set(fv.SIGNATURES_REFUSEES), set(fv.VUES_MASQUAGE_NON_GARANTI))
        for vue, signature in fv.SIGNATURES_REFUSEES.items():
            for colonne in signature:
                self.assertIn(colonne, COLONNES[vue], vue)

    def test_masquer_vue_reste_inchangee_elle_ne_decide_aucun_refus(self):
        cellules = fv.masquer_vue("v_teams", COLONNES["v_teams"], [(NOM_DISTINCTIF, "team", GROS)], fv.PLANCHER)
        self.assertEqual(cellules[0]["tickets"], {"value": GROS})
        cellules = fv.masquer_vue("v_team_status", COLONNES["v_team_status"], lignes_de("v_team_status"), 10)
        self.assertEqual(cellules[0]["tickets"], {"value": GROS})


class LesCheminsDeService(unittest.TestCase):
    """Condition 1 de R-20261116-43 : tout chemin qui livre des cellules hors des tests passe par la couche (analyse statique des sources)."""
    OUTILS = RACINE / "tools"
    LECTEURS = {"masquer_vue", "rendre", "lire", "lire_avec_liees", "cellules_masquees"}

    @staticmethod
    def fonctions(arbre):
        """Pour chaque fonction : l'ensemble des noms qu'elle appelle (nom simple ou attribut)."""
        sortie = {}
        for noeud in ast.walk(arbre):
            if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)):
                appels = set()
                for sous in ast.walk(noeud):
                    if isinstance(sous, ast.Call):
                        f = sous.func
                        appels.add(f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else "")
                sortie[noeud.name] = appels
        return sortie

    def test_dans_flow_views_seuls_main_rendre_et_cellules_masquees_appellent_les_lecteurs_de_cellules(self):
        fonctions = self.fonctions(ast.parse((self.OUTILS / "flow_views.py").read_text(encoding="utf-8")))
        appelants = {nom for nom, appels in fonctions.items() if appels & {"masquer_vue", "rendre", "lire_avec_liees", "cellules_masquees"}}
        # `verdict_part` et `_masque_retard` ne sont pas des chemins de service : helpers internes de la part de départ, ils appellent masquer_vue sur
        # VUE_PART (v_team_fix_version_share, vue servie, hors de la liste refusée) pour calculer un verdict ou un masque, et ne livrent aucune cellule à
        # l'utilisateur (la vue est servie par `rendre`, atteint seulement depuis `main`, après la couche). La liste est fermée : une nouvelle fonction qui
        # appelle un lecteur de cellules fait rougir ce test.
        helpers_internes = {"verdict_part", "_masque_retard"}
        self.assertEqual(appelants - helpers_internes, {"main", "rendre", "cellules_masquees"})
        for helper in helpers_internes:
            self.assertEqual(fonctions[helper] & {"rendre", "lire_avec_liees", "cellules_masquees"}, set(), helper)       # masquer_vue seul, jamais un lecteur de service

    def test_main_et_cellules_masquees_appellent_la_couche(self):
        fonctions = self.fonctions(ast.parse((self.OUTILS / "flow_views.py").read_text(encoding="utf-8")))
        for nom in ("main", "cellules_masquees"):
            self.assertIn("refuser_si_non_garanti", fonctions[nom], nom)
        source = (self.OUTILS / "flow_views.py").read_text(encoding="utf-8")
        main = source[source.index("def main("):]
        self.assertGreaterEqual(main.count("refuser_si_non_garanti("), 2)      # par le nom avant la lecture, par les colonnes après

    def test_hors_de_flow_views_le_seul_lecteur_de_vues_est_le_rapport_de_qualite_et_il_appelle_la_couche(self):
        lecteurs = {}
        for chemin in sorted(self.OUTILS.glob("*.py")):
            if chemin.name in ("flow_views.py", "flow_views_messages.py"):
                continue
            arbre = ast.parse(chemin.read_text(encoding="utf-8"))
            for noeud in ast.walk(arbre):
                if isinstance(noeud, ast.Attribute) and noeud.attr in self.LECTEURS and isinstance(noeud.value, ast.Name) and noeud.value.id in ("flow_views", "fv"):
                    lecteurs.setdefault(chemin.name, set()).add(noeud.attr)
                if isinstance(noeud, ast.ImportFrom) and noeud.module == "flow_views":
                    for alias in noeud.names:
                        if alias.name in self.LECTEURS:
                            lecteurs.setdefault(chemin.name, set()).add(alias.name)
        self.assertEqual(lecteurs, {"story_quality_report.py": {"lire"}})
        fonctions = self.fonctions(ast.parse((self.OUTILS / "story_quality_report.py").read_text(encoding="utf-8")))
        self.assertIn("refuser_si_non_garanti", fonctions["lancer"])

    def test_aucun_outil_ne_lit_une_vue_refusee_par_une_requete_directe(self):
        motif = re.compile(r"\b(?:flow|quality)\.(" + "|".join(fv.VUES_MASQUAGE_NON_GARANTI) + r")\b")
        for chemin in sorted(self.OUTILS.iterdir()):
            if chemin.suffix in (".py", ".sh") and chemin.name != "flow_views.py":
                with self.subTest(outil=chemin.name):
                    self.assertIsNone(motif.search(chemin.read_text(encoding="utf-8")))


class LeRapportDeQualite(unittest.TestCase):
    """Le rapport de qualité livre des cellules des vues quality_by_team et quality_by_product : il est refusé avant toute lecture, code 5."""

    def lancer(self, langue: str):
        import story_quality_report as rapport
        sortie, erreur = io.StringIO(), io.StringIO()
        args = mock.Mock(name="args")
        args.name, args.json, args.language = "serie", True, langue
        lire = mock.Mock(side_effect=AssertionError("aucune lecture avant le refus"))
        # le refus est juste avant la lecture des vues, après les réglages, le socle et la surcouche : ceux-ci sont remplacés (aucune lecture de fichier utilisateur)
        with mock.patch.object(rapport, "lire_vue", lire), mock.patch.object(rapport, "reglages_rapport", return_value=(0.45, 5)), \
                mock.patch.object(rapport, "lire_surcouche", return_value=None), contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = rapport.lancer(args, {}, fv.Messages(CATALOGS, langue))
        return code, sortie.getvalue(), erreur.getvalue(), lire

    def test_le_rapport_est_refuse_au_code_5_avec_la_phrase_de_chaque_langue_sans_aucune_lecture(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                code, sortie, erreur, lire = self.lancer(langue)
                self.assertEqual(code, 5)
                self.assertEqual(sortie, "")
                self.assertEqual(lire.call_count, 0)
                self.assertIn(phrase_show(langue, "quality_by_product"), erreur.splitlines())      # la première des vues de qualité encore refusées, dans l'ordre de VIEWS

    def test_chaque_vue_de_qualite_refusee_arrete_le_rapport_seule_au_code_5_avec_sa_phrase(self):
        """Vue par vue : la liste est réduite à une seule vue de qualité, le rapport sort au code 5 avec la phrase de cette vue-là."""
        for langue in ("fr", "en"):
            for vue in ("quality_by_team", "quality_by_product"):
                with self.subTest(langue=langue, vue=vue), mock.patch.object(fv, "VUES_MASQUAGE_NON_GARANTI", (vue,)):
                    code, sortie, erreur, lire = self.lancer(langue)
                    self.assertEqual((code, sortie, lire.call_count), (5, "", 0))
                    self.assertEqual(erreur.splitlines(), [phrase_show(langue, vue)])


class LaCommandeShow(unittest.TestCase):
    def test_show_d_une_vue_refusee_sort_au_code_5_sans_aucune_ligne(self):
        for langue in ("fr", "en"):
            for vue in REFUSEES:
                with self.subTest(langue=langue, vue=vue):
                    code, sortie, erreur = lancer(["--language", langue, "show", vue])
                    self.assertEqual(code, 5)
                    self.assertEqual(sortie, "")
                    self.assertIn(phrase_show(langue, vue), erreur.splitlines())

    def test_show_est_refuse_aussi_a_un_seuil_releve(self):
        for vue in REFUSEES:
            with self.subTest(vue=vue):
                code, sortie, erreur = lancer(["--language", "en", "show", vue, "--min-cell", "10"])
                self.assertEqual(code, 5)
                self.assertEqual(sortie, "")
                self.assertIn(phrase_show("en", vue), erreur.splitlines())

    def test_la_phrase_ne_dit_aucune_valeur_de_cellule(self):
        code, sortie, erreur = lancer(["show", "v_teams"])
        self.assertEqual(code, 5)
        for interdit in (NOM_DISTINCTIF, str(GROS)):
            self.assertNotIn(interdit, sortie + erreur)

    def test_les_autres_vues_sont_servies_comme_avant(self):
        for vue in SERVIES:
            if vue in ("v_team_backlog_age", "v_team_unplanned_share", "v_unplanned_share"):      # author's decisions of 23/12 and 26/12: refused by show on real data, served on the throwaway database (next test, test_show_real_data_unplanned.py)
                continue
            with self.subTest(vue=vue):
                code, sortie, erreur = lancer(["--language", "en", "show", vue])
                self.assertEqual((code, erreur), (0, ""))
                self.assertTrue(sortie.strip())

    def test_v_team_backlog_age_is_refused_by_show_on_real_data_only(self):
        with mock.patch.object(fv, "base_de_test_seulement", return_value=False):
            code, sortie, erreur = lancer(["--language", "en", "show", "v_team_backlog_age"])
        self.assertEqual((code, sortie), (fv.CODE_CLES_HORS_BASE_DE_TEST, ""))
        self.assertIn("v_team_backlog_age", erreur)
        with mock.patch.object(fv, "base_de_test_seulement", return_value=True):
            code, sortie, erreur = lancer(["--language", "en", "show", "v_team_backlog_age"])
        self.assertEqual((code, erreur), (0, ""))
        self.assertTrue(sortie.strip())

    def test_show_refuse_par_les_colonnes_une_vue_servie_dont_les_colonnes_sont_celles_d_une_vue_refusee(self):
        """Condition de R-20261116-43 (revue, point 4) : la déduction par les colonnes de la ligne qui suit la lecture, dans `main`, de bout en bout."""
        for vue_refusee in REFUSEES:
            with self.subTest(vue=vue_refusee):
                sortie, erreur = io.StringIO(), io.StringIO()
                with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), \
                        mock.patch.object(fv, "lire", side_effect=lambda *_a, **_k: (COLONNES[vue_refusee], lignes_de(vue_refusee))), \
                        contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
                    code = fv.main(["--language", "en", "show", "v_team_status"])
                self.assertEqual(code, 5)
                self.assertEqual(sortie.getvalue(), "")
                self.assertEqual(erreur.getvalue().splitlines(), [phrase_show("en", vue_refusee)])

    def test_show_d_une_vue_servie_montre_ses_cellules(self):
        code, sortie, erreur = lancer(["show", "v_team_status"])
        self.assertEqual((code, erreur), (0, ""))
        self.assertIn(str(GROS), sortie)


class LaCommandeMaskedCells(unittest.TestCase):
    def test_une_ligne_de_refus_par_vue_refusee_les_autres_vues_comme_avant_puis_code_5(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                code, sortie, erreur = lancer(["--language", langue, "masked-cells"])
                lignes = sortie.splitlines()
                self.assertEqual(code, 5)
                self.assertEqual(erreur, "")
                refus = [phrase_ligne(langue, vue) for vue in fv.VUES if vue in REFUSEES]
                self.assertEqual([l for l in lignes if l in refus], refus)               # une seule ligne par vue refusée, dans l'ordre de la liste fermée
                autre = {"fr": "vue v_team_status, colonne tickets : 1 cellules masquées sur 2", "en": "view v_team_status, column tickets: 1 masked cells out of 2"}
                self.assertIn(autre[langue], lignes)

    def test_aucune_cellule_ni_colonne_ni_compte_pour_une_vue_refusee(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                _, sortie, _ = lancer(["--language", langue, "masked-cells"])
                lignes = sortie.splitlines()
                for vue in REFUSEES:
                    self.assertEqual([l for l in lignes if vue in l], [phrase_ligne(langue, vue)], vue)

    def test_les_vues_servies_gardent_leur_ligne_de_vue(self):
        _, sortie, _ = lancer(["--language", "en", "masked-cells"])
        lignes = sortie.splitlines()
        for vue in SERVIES:
            self.assertTrue([l for l in lignes if l.startswith(f"view {vue}: ")], vue)

    def test_masked_cells_refuse_par_les_colonnes_une_vue_servie_dont_les_colonnes_sont_celles_d_une_vue_refusee(self):
        """Condition de R-20261116-43 (revue, point 4) : la déduction par les colonnes de `cellules_masquees`, de bout en bout : la vue servie lue avec les
        colonnes d'une vue refusée donne une ligne de refus, jamais un compte."""
        def lire_croisee(vue, *args, **kwargs):
            return (COLONNES["v_teams"], lignes_de("v_teams")) if vue == "v_team_status" else (COLONNES[vue], lignes_de(vue))

        sortie, erreur = io.StringIO(), io.StringIO()
        with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), mock.patch.object(fv, "lire", side_effect=lire_croisee), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = fv.main(["--language", "en", "masked-cells"])
        lignes = sortie.getvalue().splitlines()
        self.assertEqual(code, 5)
        self.assertEqual([l for l in lignes if "v_team_status" in l], [phrase_ligne("en", "v_team_status")])

    def test_a_un_seuil_releve_le_refus_est_le_meme(self):
        code, sortie, _ = lancer(["--language", "en", "masked-cells", "--min-cell", "10"])
        lignes = sortie.splitlines()
        self.assertEqual(code, 5)
        for vue in REFUSEES:
            self.assertIn(phrase_ligne("en", vue), lignes)

    def test_aucun_nom_aucune_valeur_dans_la_sortie(self):
        _, sortie, erreur = lancer(["masked-cells"])
        self.assertNotIn(NOM_DISTINCTIF, sortie + erreur)
        self.assertNotIn(str(GROS), sortie + erreur)


if __name__ == "__main__":
    unittest.main()
