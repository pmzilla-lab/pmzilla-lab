"""
Échec fermé du lecteur quand la liste des vues refusées est illisible (tâche 15.4a du refus des vues fermées ; conception V1, « Fail closed, the reader » ; R-20261123-29).

    bash tests/run_all.sh flow_views

Le chemin du fichier est remplacé dans le test seulement : fichier absent, pas du JSON, entrée invalide, vue hors de la liste fermée `VUES`. Dans chaque cas, toute vue de la liste
fermée est refusée par son nom, quelles que soient ses colonnes, aussi quand la couche ne reçoit aucun nom : `show` d'une vue servie sort au code 5 avec la phrase
`refusal_list_unreadable` une seule fois puis la phrase de refus de la vue, sans cellule ; `masked-cells` donne la ligne de refus de chaque vue et sort au code 5 ; le rapport de
qualité sort au code 5, sans fichier et sans rien sur la sortie standard avec `--json`. Jamais un repli sur une liste intégrée, jamais une liste vide. Sans base ; données synthétiques.

Remplace : rien (le lecteur n'avait pas de fichier à lire). Retrait : avec le fichier, quand les deux listes sont vides (conception V1).
"""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_masked_cells import COLONNES, lignes_de  # noqa: E402  (les colonnes et les lignes de test, sans toucher à ce fichier)

FICHIER_REEL = RACINE / "contrats" / "vues-refusees.json"
PHRASE = {"fr": "liste des vues refusées illisible : toutes les vues sont refusées", "en": "list of refused views unreadable: every view is refused"}
SERVIE = "v_team_status"


def lire(vue, *args, **kwargs):
    return COLONNES[vue], lignes_de(vue)


def phrase_show(langue: str, vue: str) -> str:
    return {"fr": f"vue {vue} : masquage non garanti, vue refusée jusqu'à la correction du masquage (R-20261116-36, -41) ; rien n'est publié",
            "en": f"view {vue}: masking not guaranteed, view refused until the masking is corrected (R-20261116-36, -41); nothing is published"}[langue]


def phrase_ligne(langue: str, vue: str) -> str:
    return {"fr": f"{vue} : refusée, masquage non garanti", "en": f"{vue}: refused, masking not guaranteed"}[langue]


def contenu_valide() -> dict:
    return copy.deepcopy(json.loads(FICHIER_REEL.read_text(encoding="utf-8")))


def fichiers_illisibles(dossier: Path) -> dict:
    """Un fichier par cas d'illisibilité ; le contenu valide d'origine est celui du fichier du dépôt, modifié d'un seul point."""
    cas = {}

    def ecrire(nom: str, valeur) -> None:
        chemin = dossier / f"{nom}.json"
        chemin.write_text(valeur if isinstance(valeur, str) else json.dumps(valeur), encoding="utf-8")
        cas[nom] = chemin

    cas["absent"] = dossier / "absent.json"
    ecrire("pas-du-json", "{ ceci n'est pas du JSON")
    ecrire("vide", "")
    base = contenu_valide()
    mauvaise_version = copy.deepcopy(base)
    mauvaise_version["version"] = 2
    ecrire("version-inconnue", mauvaise_version)
    cle = copy.deepcopy(base)
    cle["autre"] = []
    ecrire("cle-inconnue", cle)
    signature_vide = copy.deepcopy(base)
    signature_vide["refused"][0]["signature"] = []
    ecrire("signature-vide", signature_vide)
    cause = copy.deepcopy(base)
    cause["refused"][0]["cause"] = "inconnue"
    ecrire("cause-inconnue", cause)
    doublon = copy.deepcopy(base)
    doublon["refused"].append(copy.deepcopy(doublon["refused"][0]))
    ecrire("vue-en-double", doublon)
    schema = copy.deepcopy(base)
    schema["migrationGuard"][0]["schema"] = "autre"
    ecrire("schema-inconnu", schema)
    identifiant = copy.deepcopy(base)
    identifiant["refused"][0]["signature"][0] = "Colonne Invalide"
    ecrire("identifiant-invalide", identifiant)
    hors_liste = copy.deepcopy(base)
    hors_liste["refused"][0]["view"] = "v_vue_hors_de_la_liste_fermee"
    ecrire("vue-hors-de-VUES", hors_liste)
    return cas


class AvecListeIllisible(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fichiers = fichiers_illisibles(Path(self.tmp.name))
        self.addCleanup(fv.appliquer_liste_refusee)           # le vrai fichier est relu à la fin de chaque test : les autres tests ne voient rien

    def avec(self, nom: str):
        patch = mock.patch.object(fv, "FICHIER_VUES_REFUSEES", self.fichiers[nom])
        patch.start()
        self.addCleanup(patch.stop)
        fv.appliquer_liste_refusee()

    def lancer(self, argv: list[str]):
        sortie, erreur = io.StringIO(), io.StringIO()
        with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), mock.patch.object(fv, "lire", side_effect=lire), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = fv.main(argv)
        return code, sortie.getvalue(), erreur.getvalue()


class LeFichierIllisibleRefuseToutes(AvecListeIllisible):
    def test_chaque_cas_d_illisibilite_est_refuse(self):
        for nom in ("absent", "pas-du-json", "vide", "version-inconnue", "cle-inconnue", "signature-vide", "cause-inconnue", "vue-en-double", "schema-inconnu",
                    "identifiant-invalide", "vue-hors-de-VUES"):
            with self.subTest(cas=nom):
                self.avec(nom)
                self.assertTrue(fv.LISTE_ILLISIBLE)
                self.assertEqual(set(fv.VUES_MASQUAGE_NON_GARANTI), set(fv.VUES))        # jamais une liste vide, jamais un repli sur une liste intégrée

    def test_show_d_une_vue_servie_sort_au_code_5_avec_la_phrase_une_fois_puis_la_phrase_de_la_vue_sans_cellule(self):
        for nom in self.fichiers:
            for langue in ("fr", "en"):
                with self.subTest(cas=nom, langue=langue):
                    self.avec(nom)
                    code, sortie, erreur = self.lancer(["--language", langue, "show", SERVIE])
                    self.assertEqual(code, 5)
                    self.assertEqual(sortie, "")
                    self.assertEqual(erreur.splitlines(), [PHRASE[langue], phrase_show(langue, SERVIE)])

    def test_masked_cells_donne_la_ligne_de_refus_de_chaque_vue_et_sort_au_code_5(self):
        for nom in self.fichiers:
            for langue in ("fr", "en"):
                with self.subTest(cas=nom, langue=langue):
                    self.avec(nom)
                    code, sortie, erreur = self.lancer(["--language", langue, "masked-cells"])
                    self.assertEqual(code, 5)
                    self.assertEqual(sortie.splitlines(), [phrase_ligne(langue, vue) for vue in fv.VUES])
                    self.assertEqual(erreur.splitlines(), [PHRASE[langue]])

    def test_la_couche_appelee_sans_nom_refuse(self):
        for nom in self.fichiers:
            with self.subTest(cas=nom):
                self.avec(nom)
                with self.assertRaises(fv.MasquageNonGaranti):
                    fv.refuser_si_non_garanti(None)
                with self.assertRaises(fv.MasquageNonGaranti):
                    fv.refuser_si_non_garanti(None, ["team", "tickets"])

    def test_avec_le_fichier_valide_la_couche_n_a_aucun_effet_de_plus(self):
        fv.appliquer_liste_refusee()
        self.assertFalse(fv.LISTE_ILLISIBLE)
        fv.refuser_si_non_garanti(SERVIE, ["team", "type", "status_category", "status", "tickets"])
        with self.assertRaises(fv.MasquageNonGaranti):
            fv.refuser_si_non_garanti("v_teams")


class LeRapportDeQualite(AvecListeIllisible):
    def lancer_rapport(self, langue: str):
        import story_quality_report as rapport
        sortie, erreur = io.StringIO(), io.StringIO()
        args = mock.Mock(name="args")
        args.name, args.json, args.language = "serie", True, langue
        lire_vue = mock.Mock(side_effect=AssertionError("aucune lecture avant le refus"))
        with mock.patch.object(rapport, "lire_vue", lire_vue), mock.patch.object(rapport, "reglages_rapport", return_value=(0.45, 5)), \
                mock.patch.object(rapport, "lire_surcouche", return_value=None), contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = rapport.lancer(args, {}, fv.Messages(CATALOGS, langue))
        return code, sortie.getvalue(), erreur.getvalue(), lire_vue

    def test_le_rapport_sort_au_code_5_sans_rien_sur_la_sortie_standard_avec_json_et_sans_lecture(self):
        for nom in self.fichiers:
            for langue in ("fr", "en"):
                with self.subTest(cas=nom, langue=langue):
                    self.avec(nom)
                    code, sortie, erreur, lire_vue = self.lancer_rapport(langue)
                    self.assertEqual((code, sortie, lire_vue.call_count), (5, "", 0))
                    self.assertEqual(erreur.splitlines(), [PHRASE[langue], phrase_show(langue, "quality_by_team")])


class LaPhraseEstDansLesDeuxCatalogues(unittest.TestCase):
    def test_la_cle_refusal_list_unreadable_est_dans_chaque_langue(self):
        for langue in ("fr", "en"):
            with self.subTest(langue=langue):
                self.assertEqual(CATALOGS[langue]["refusal_list_unreadable"], PHRASE[langue])


if __name__ == "__main__":
    unittest.main()
