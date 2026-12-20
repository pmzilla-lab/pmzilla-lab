"""
Garde d'unicité d'A1q, côté rapport de qualité (tâche 30.1 ; conception D19, « Uniqueness guard of A1q » ; décisions de l'auteur R-20261123-05 (1) et R-20261123-09).

    bash tests/run_all.sh story_quality

`story_quality.py report` lit les vues de qualité par `tools/flow_views.lire` ; quand un (genre, critère) porte plus d'un couple (origin, link) dans les lignes lues de
`quality_by_team` ou de `quality_by_product`, le rapport s'arrête au code 5 avec la phrase du catalogue (jamais le code 1), n'écrit aucun fichier et n'imprime rien sur la sortie
standard, `--json` compris. Les lignes sont celles du scénario S5 du rejeu du 2026-11-23 (c1 éclaté sur (core, ticket_template) et (core, definition_of_ready), c2 sur (core, refinement)),
équipes synthétiques Zz… Les deux vues sortent des listes de refus dans le test seul ; la connexion est simulée ; aucune base, aucun Jira. Aucun test existant de cette suite ne change.
Rouge contre main : aucune garde d'unicité, le rapport est écrit. Remplace : rien (les vues servaient plusieurs couples par critère sans contrôle). Retrait : quand une règle couvre
les relations entre les couples d'un même critère (option (b) de R-20261123-05 (1)), prouvée par une énumération de la forme du rejeu du 2026-11-23 et relue par Opus ; ou quand
le schéma interdit lui-même plus d'un couple par (paire de grille, genre, critère) ; sur décision de l'auteur.
"""
from __future__ import annotations

import copy
import sys
import types
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_rapport import EspaceRapport  # noqa: E402  (pose aussi tools/ dans sys.path)
import flow_views as fv  # noqa: E402
import story_quality_report as sr  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_donnees_rapport import VUE_COUVERTURE, ligne_equipe, ligne_produit  # noqa: E402

LIRE_VUE_REELLE = sr.lire_vue          # lu à l'import, avant que l'aide ne la remplace : le rapport lit les vues par la vraie fonction, sur la connexion remplacée
VUES_DE_LA_GARDE = ("quality_by_team", "quality_by_product")
K1 = ("core", "ticket_template")
K2 = ("core", "definition_of_ready")
C2 = ("core", "refinement")
S5_EQUIPES = [      # (équipe, code, couple, audités, satisfaits, non satisfaits, sans objet, indéterminés) : comptes bruts du scénario S5, la vue masque ensuite
    ("Equipe Zzalpha", "c1", K1, 10, 0, 4, 6, 0), ("Equipe Zzbeta", "c1", K1, 3, 3, 0, 0, 0), ("Equipe Zzdelta", "c1", K1, 2, 2, 0, 0, 0),
    ("Equipe Zzalpha", "c1", K2, 3, 0, 2, 1, 0), ("Equipe Zzdelta", "c1", K2, 2, 2, 0, 0, 0),
    ("Equipe Zzalpha", "c2", C2, 13, 0, 3, 10, 0), ("Equipe Zzbeta", "c2", C2, 3, 3, 0, 0, 0), ("Equipe Zzdelta", "c2", C2, 4, 4, 0, 0, 0),
]
S5_PRODUIT = [("c1", K1, 15, 5, 4, 6, 0), ("c1", K2, 5, 2, 2, 1, 0), ("c2", C2, 20, 7, 3, 10, 0)]


def vue_equipe():
    return [ligne_equipe(e, "story", code, couple[1], *comptes, origine=couple[0]) for e, code, couple, *comptes in S5_EQUIPES]


def vue_produit():
    return [ligne_produit("story", code, couple[1], *comptes, origine=couple[0]) for code, couple, *comptes in S5_PRODUIT]


def phrase(vue: str, langue: str = "fr") -> str:
    return CATALOGS[langue]["masking_not_guaranteed"].format(view=vue)


class Curseur:
    def __init__(self, noms, lignes):
        self.description = [types.SimpleNamespace(name=n) for n in noms]
        self._lignes = lignes

    def fetchall(self):
        return list(self._lignes)

    def fetchone(self):
        return self._lignes[0] if self._lignes else None


class FausseConnexion:
    def __init__(self, vues):
        self.vues = vues

    def execute(self, sql, *args):
        if "pg_proc" in sql:
            return Curseur(["md5"], [(fv.EMPREINTES_D2_A1N["quality"],)])      # la garde des migrations appliquées satisfaite : seule la garde d'unicité est en jeu
        lignes = copy.deepcopy(self.vues[sql.split("FROM quality.")[1].split()[0]])
        noms = list(lignes[0].keys())
        return Curseur(noms, [tuple(ligne[n] for n in noms) for ligne in lignes])

    def close(self):
        pass


class GardeDUniciteDuRapport(EspaceRapport):
    """Le rapport lit les trois vues par la vraie `lire_vue` sur une connexion simulée ; les deux vues de résultats sortent des listes de refus, les lignes de S5."""

    def setUp(self):
        super().setUp()
        patch = mock.patch.object(sr, "lire_vue", LIRE_VUE_REELLE)
        patch.start()
        self.addCleanup(patch.stop)
        for cible, valeur in (("VUES_MASQUAGE_NON_GARANTI", tuple(v for v in fv.VUES_MASQUAGE_NON_GARANTI if v not in VUES_DE_LA_GARDE)),
                              ("SIGNATURES_REFUSEES", {v: s for v, s in fv.SIGNATURES_REFUSEES.items() if v not in VUES_DE_LA_GARDE})):
            patch = mock.patch.object(fv, cible, valeur)
            patch.start()
            self.addCleanup(patch.stop)
        self.deux_couples()

    def deux_couples(self):
        self.vues_base = {"quality_by_team": vue_equipe(), "quality_coverage_by_team": VUE_COUVERTURE, "quality_by_product": vue_produit()}

    def un_couple(self):
        self.vues_base = {"quality_by_team": [l for l in vue_equipe() if l["link"] != K2[1]], "quality_coverage_by_team": VUE_COUVERTURE,
                          "quality_by_product": [l for l in vue_produit() if l["link"] != K2[1]]}

    def avec_base(self):
        return mock.patch.object(fv.db, "connect", side_effect=lambda *a, role=None, **o: FausseConnexion(self.vues_base))

    def test_deux_couples_pour_un_critere_arretent_le_rapport_au_code_5_sans_fichier(self):
        with self.avec_base():
            code, sortie, erreur = self.lancer("report", "--name", "serie")
        self.assertEqual((code, sortie), (5, ""))
        self.assertEqual(erreur.splitlines(), [phrase("quality_by_team")])
        self.assertEqual(self.fichiers(), [])

    def test_avec_json_rien_n_est_imprime_sur_la_sortie_standard_et_le_code_n_est_jamais_1(self):
        with self.avec_base():
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--json")
        self.assertEqual((code, sortie), (5, ""))
        self.assertEqual(erreur.splitlines(), [phrase("quality_by_team")])
        self.assertEqual(self.fichiers(), [])

    def test_la_phrase_suit_la_langue_demandee(self):
        with self.avec_base():
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--language", "en")
        self.assertEqual((code, sortie, erreur.splitlines()), (5, "", [phrase("quality_by_team", "en")]))

    def test_les_deux_couples_dans_la_seule_vue_du_produit_arretent_aussi_le_rapport(self):
        self.vues_base["quality_by_team"] = [l for l in vue_equipe() if l["link"] != K2[1]]
        with self.avec_base():
            code, sortie, erreur = self.lancer("report", "--name", "serie")
        self.assertEqual((code, sortie), (5, ""))
        self.assertEqual(erreur.splitlines(), [phrase("quality_by_product")])
        self.assertEqual(self.fichiers(), [])

    def test_un_seul_couple_par_critere_le_rapport_est_ecrit(self):
        self.un_couple()
        with self.avec_base():
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--language", "en")
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(self.fichiers(), ["qualite-stories-serie-2026-10-20.md"])
