"""
Garde des migrations appliquées, côté rapport de qualité (change masking-sums, groupe 25, tâche 25.3 ; conception D19, « Refusals kept », condition 1 (b) ; tâche 26.9).

    bash tests/run_all.sh story_quality

`story_quality.py report` lit les vues de qualité par `tools/flow_views.lire` : la garde y est lue sur la connexion que `lire` ouvre sous le rôle des vues du
schéma quality, avant le SELECT. Une vue qui n'est plus dans les listes de refus (levée inscrite dans le test seul) n'est servie que si le catalogue donne
l'empreinte du lecteur pour `quality.d2_a1n` (`flow_views.EMPREINTES_D2_A1N`, nom proposé par les tests : précision de spec à confirmer) ; sinon, code 5 et la phrase
du catalogue, aucun fichier, rien sur la sortie standard avec --json, jamais le code 1. Une erreur de connexion ou de lecture du catalogue : code 1 et la ligne d'erreur
existante, rien n'est publié. La connexion est remplacée ; aucune base, aucun Jira. Rouge contre main (aucune garde). Remplace : rien. Retrait : avec la garde, quand la
dernière vue de la correction est levée.
"""
from __future__ import annotations

import copy
import sys
import types
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_rapport import EspaceRapport  # noqa: E402  (pose aussi tools/ dans sys.path)
import db  # noqa: E402
import flow_views as fv  # noqa: E402
import story_quality_report as sr  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from test_donnees_rapport import VUE_COUVERTURE, VUE_EQUIPE, VUE_PRODUIT  # noqa: E402

LIRE_VUE_REELLE = sr.lire_vue          # lu à l'import, avant que l'aide ne la remplace : le test lit les vues par la vraie fonction, sur la connexion remplacée
VUES_DE_LA_GARDE = ("quality_by_team", "quality_by_product")
TOUTES = {"quality_by_team": VUE_EQUIPE, "quality_coverage_by_team": VUE_COUVERTURE, "quality_by_product": VUE_PRODUIT}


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
    def __init__(self, journal, empreinte):
        self.journal, self.empreinte = journal, empreinte

    def execute(self, sql, *args):
        self.journal.append(sql)
        if "pg_proc" in sql:
            if isinstance(self.empreinte, Exception):
                raise self.empreinte
            return Curseur(["md5"], [] if self.empreinte == "absente" else [(self.empreinte,)])
        vue = sql.split("FROM quality.")[1].split()[0]
        lignes = copy.deepcopy(TOUTES[vue])
        noms = list(lignes[0].keys())
        return Curseur(noms, [tuple(ligne[n] for n in noms) for ligne in lignes])

    def close(self):
        self.journal.append("close")


class GardeDuRapport(EspaceRapport):
    """Le rapport lit les trois vues de qualité par la vraie `lire_vue`, sur une connexion simulée ; les deux vues de la garde sortent des listes de refus."""

    def setUp(self):
        super().setUp()
        for cible, valeur in (("lire_vue", LIRE_VUE_REELLE),
                              ):
            patch = mock.patch.object(sr, cible, valeur)
            patch.start()
            self.addCleanup(patch.stop)
        for cible, valeur in (("VUES_MASQUAGE_NON_GARANTI", tuple(v for v in fv.VUES_MASQUAGE_NON_GARANTI if v not in VUES_DE_LA_GARDE)),
                              ("SIGNATURES_REFUSEES", {v: s for v, s in fv.SIGNATURES_REFUSEES.items() if v not in VUES_DE_LA_GARDE})):
            patch = mock.patch.object(fv, cible, valeur)
            patch.start()
            self.addCleanup(patch.stop)
        self.journal: list = []
        self.roles: list = []

    def avec_base(self, empreinte=None, erreur_de_connexion=None):
        def connecter(*args, role=None, **options):
            if erreur_de_connexion is not None:
                raise erreur_de_connexion
            self.roles.append(role)
            return FausseConnexion(self.journal, empreinte)
        return mock.patch.object(fv.db, "connect", side_effect=connecter)

    def selects(self):
        return [s for s in self.journal if s not in ("close",) and "pg_proc" not in s]

    def test_une_vue_sans_fonction_dans_le_catalogue_arrete_le_rapport_au_code_5(self):
        for empreinte in ("absente", None, "0" * 32):
            with self.subTest(empreinte=empreinte), self.avec_base(empreinte):
                code, sortie, erreur = self.lancer("report", "--name", "serie")
            self.assertEqual((code, sortie), (5, ""))
            self.assertEqual(erreur.splitlines(), [phrase("quality_by_team")])
            self.assertEqual(self.fichiers(), [], "aucun fichier écrit")

    def test_avec_json_rien_n_est_imprime_sur_la_sortie_standard_et_le_code_n_est_jamais_1(self):
        with self.avec_base("absente"):
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--json")
        self.assertEqual((code, sortie), (5, ""))
        self.assertEqual(erreur.splitlines(), [phrase("quality_by_team")])
        self.assertEqual(self.fichiers(), [])

    def test_la_phrase_suit_la_langue_demandee(self):
        with self.avec_base("absente"):
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--language", "en")
        self.assertEqual((code, sortie, erreur.splitlines()), (5, "", [phrase("quality_by_team", "en")]))

    def test_la_requete_du_catalogue_passe_sur_la_connexion_de_lire_sous_le_role_des_vues_de_qualite_avant_le_select(self):
        with self.avec_base("absente"):
            self.lancer("report", "--name", "serie")
        self.assertEqual(set(self.roles), {"pmzilla_quality_views"})
        premiere = self.journal[0]
        self.assertIn("md5(prosrc)", premiere)
        self.assertIn("to_regproc('quality.d2_a1n')", premiere)
        self.assertEqual(self.selects(), [], "aucune cellule lue d'une vue refusée")

    def test_l_empreinte_attendue_sert_les_trois_vues_et_le_rapport_est_ecrit(self):
        with self.avec_base(fv.EMPREINTES_D2_A1N["quality"]):
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--language", "en")
        self.assertEqual((code, erreur), (0, ""))
        self.assertEqual(sortie.splitlines()[-1], "story quality report written")
        self.assertEqual(self.fichiers(), ["qualite-stories-serie-2026-10-20.md"])

    def test_une_erreur_de_connexion_garde_le_code_1_et_la_ligne_existante_sans_rien_publier(self):
        with self.avec_base(erreur_de_connexion=db.ErreurBase("connexion refusée zz")):
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--language", "en")
        self.assertEqual((code, sortie), (1, ""))
        self.assertIn("database unreachable or password missing", erreur)
        self.assertNotIn("zz", erreur)
        self.assertEqual(self.fichiers(), [])

    def test_une_erreur_de_la_lecture_du_catalogue_garde_le_code_1_et_rien_n_est_publie(self):
        with self.avec_base(db.ErreurBase("catalogue illisible zz")):
            code, sortie, erreur = self.lancer("report", "--name", "serie", "--language", "en")
        self.assertEqual((code, sortie), (1, ""))
        self.assertIn("database unreachable or password missing", erreur)
        self.assertEqual(self.fichiers(), [])
