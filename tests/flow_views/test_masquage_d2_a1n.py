"""
Tests fixes de la correction de D2, variante a1n, contre `masquer_vue` et le lecteur (change masking-sums, groupe 25, tâche 25.3 ; conception D19 ; décisions
R-20261122-08, -12, -14, -15, -16).

    bash tests/run_all.sh flow_views

Sans base : la connexion est remplacée, les vues sont des lignes synthétiques (équipes A à C, identifiants id1 à id5), chaque attendu est calculé à la main
sous la règle de D19 puis relu contre l'oracle (tests/oracle_masquage/test_oracle_d2_a1n.py) ; rien du Jira réel.

Règle a1n sur chaque relation « total publié = somme de ses termes » : un terme sous le seuil, ou nul, est masqué (primaire) ; A1 : avec k termes masqués,
S le total moins les termes publiés, Σlo des bornes basses de BORNES et Σhi la somme des bornes hautes publiques (T - 1 pour un terme primaire), la relation
passe quand k >= 2, S >= T, S != Σlo et S != Σhi ; sinon tous les termes publiés de la relation sont masqués ; D2 ne masque jamais le total.

Rouge contre main, sauf les gardes dont le nom le dit (`_garde`, X45a et X45b des cas, la connexion en erreur). Les tests de refus des six vues (verts sur main par
construction) sont dans tests/flow_views/test_masquage_d2_a1n_refus.py. Remplace : rien. Retrait : le reste est permanent, la garde et son empreinte tombent avec
la dernière vue levée.
"""
import contextlib
import io
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import db  # noqa: E402
import flow_views as fv  # noqa: E402
from flow_views_messages import CATALOGS  # noqa: E402
from messages import Messages  # noqa: E402
from test_masked_cells import COLONNES, lignes_de  # noqa: E402  (les colonnes de chaque vue, sans toucher à ce fichier)

T = fv.PLANCHER
S = list(fv.SEAUX_RETARD)
NOMS_RETARD = ["team", "quarter_start", "items", *S]
NOMS_TEAMS = ["team", "team_type", "tickets"]
NOMS_IDS = ["team", "jira_team_id", "tickets"]
NOMS_Q_EQUIPE = ["team", "item_kind", "criterion_code", "audited", "met", "not_met", "not_applicable", "undetermined"]
NOMS_Q_PRODUIT = NOMS_Q_EQUIPE[1:]
QUALITE = NOMS_Q_EQUIPE[3:]
TRIMESTRE = "2026-04-01"


def masquees(cellules: list[dict], colonnes) -> set:
    return {(i, c) for i, ligne in enumerate(cellules) for c in colonnes if "masked" in ligne[c]}


def retard(lignes, seuil=T):
    """Cellules de la vue du retard : lignes (équipe, items, tranches)."""
    return fv.masquer_vue(fv.VUE_RETARD, NOMS_RETARD, [(e, TRIMESTRE, items, *b) for e, items, b in lignes], seuil)


def tranches(rang, *indices):
    return {(rang, S[i]) for i in indices}


# ---------------------------------------------------------------------------------------------------------------------------------------
# A1 sur une relation : la ligne du retard (items = cinq tranches)
# ---------------------------------------------------------------------------------------------------------------------------------------

class A1SurUneRelation(unittest.TestCase):
    COLONNES = ["items", *S]

    def verifier(self, items, b, attendu, seuil=T):
        cellules = retard([("A", items, b)], seuil)
        self.assertEqual(masquees(cellules, self.COLONNES), attendu, f"items {items}, tranches {b}, seuil {seuil}")
        self.assertNotIn("masked", cellules[0]["items"], "D2 ne masque jamais le total")
        return cellules

    def test_un_seul_terme_masque_echoue_et_tous_les_termes_publies_sont_masques(self):
        self.verifier(24, (4, 5, 5, 5, 5), tranches(0, 0, 1, 2, 3, 4))          # k = 1 < 2 : main masquait deux tranches et publiait trois fois 5

    def test_somme_masquee_sous_le_seuil_echoue(self):
        self.verifier(18, (1, 2, 5, 5, 5), tranches(0, 0, 1, 2, 3, 4))          # k = 2, S = 3 < 5

    def test_somme_masquee_egale_a_la_somme_des_bornes_basses_echoue(self):
        self.verifier(18, (0, 0, 6, 6, 6), tranches(0, 0, 1, 2, 3, 4))          # k = 2, S = 0 = Σlo (lo = 0 pour les tranches)

    def test_somme_masquee_egale_a_la_somme_des_bornes_hautes_echoue(self):
        self.verifier(26, (4, 4, 6, 6, 6), tranches(0, 0, 1, 2, 3, 4))          # k = 2, S = 8 = 2 x 4 : chaque terme se lirait 4

    def test_un_controle_reussi_ne_masque_que_les_termes_sous_le_seuil(self):
        self.verifier(23, (3, 4, 5, 5, 6), tranches(0, 0, 1))                   # k = 2, S = 7 : ni 0, ni 8 ; main publiait la même image
        self.verifier(27, (2, 3, 4, 8, 10), tranches(0, 0, 1, 2))               # k = 3, S = 9 : ni 0, ni 12

    def test_le_controle_se_lit_au_seuil_releve(self):
        self.verifier(40, (9, 3, 12, 8, 8), tranches(0, 0, 1, 3, 4), 10)        # seuil 10 : k = 4, S = 28, Σhi = 36 : réussi
        self.verifier(50, (9, 9, 11, 11, 10), tranches(0, 0, 1, 2, 3, 4), 10)   # k = 2, S = 18 = 2 x 9 : échoue, tous masqués

    def test_aucune_tranche_n_est_designee_par_sa_valeur(self):
        """Pas de « plus petit terme » : la même ligne en ordre inverse donne l'image inverse, la même ligne à valeurs égales donne l'égalité."""
        a = self.verifier(26, (4, 4, 6, 6, 6), tranches(0, 0, 1, 2, 3, 4))
        b = self.verifier(26, (6, 6, 6, 4, 4), tranches(0, 0, 1, 2, 3, 4))
        self.assertEqual(masquees(a, self.COLONNES) & {(0, c) for c in S}, masquees(b, self.COLONNES) & {(0, c) for c in S})
        # une ligne qui réussit : les termes publiés restent publiés quelle que soit leur taille (le plus petit visible n'est jamais choisi)
        c = self.verifier(23, (6, 5, 5, 4, 3), tranches(0, 3, 4))
        self.assertEqual([c[0][b]["value"] for b in S[:3]], [6, 5, 5])


# ---------------------------------------------------------------------------------------------------------------------------------------
# Lag : ligne du produit, intervalles publics (conception D19, trois cas)
# ---------------------------------------------------------------------------------------------------------------------------------------

def deux_equipes_et_produit(a, b):
    produit = tuple(x + y for x, y in zip(a, b))
    return [("A", sum(a), a), ("B", sum(b), b), ("(produit)", sum(produit), produit)]


class LigneDuProduitDuRetard(unittest.TestCase):
    COLONNES = ["items", *S]

    def test_cas_1_items_et_une_tranche_publies_l_intervalle_public_est_la_projection_de_la_boite(self):
        """Équipe B : items 25, tranches (3, 7, 4, 6, 5) : tranches masquées 3 et 4, S = 7, chacune dans [max(0, 7 - 4), min(4, 7)] = [3, 4]. Le produit
        (58 ; 10, 14, 12, 11, 11) masque les colonnes b1 et b3 (D3) ; ses deux cellules masquées sont dans [10, 11] et [11, 12], leur somme S = 22 n'est
        ni Σlo = 21 ni Σhi = 23 : le contrôle réussit et b4 et b5 restent publiées. Main les masquait aussi par la borne du complément."""
        cellules = retard(deux_equipes_et_produit((7, 7, 8, 5, 6), (3, 7, 4, 6, 5)))
        attendu = tranches(1, 0, 2) | tranches(2, 0, 2)
        self.assertEqual(masquees(cellules, self.COLONNES), attendu)
        self.assertEqual([cellules[2][c]["value"] for c in ("items", "within_7_days", "later", "no_history")], [58, 14, 11, 11])

    def test_cas_2_toutes_les_tranches_masquees_aucune_borne_haute_le_produit_est_masque(self):
        """Équipe A : X43 (items 21 ; 4, 4, 4, 4, 5) : les cinq tranches masquées, items publié, intervalle de chaque cellule [0, +infini). La colonne de
        chaque tranche du produit a une cellule d'équipe masquée : le produit est masqué partout, items publié. Main publiait la tranche 5 du produit."""
        cellules = retard(deux_equipes_et_produit((4, 4, 4, 4, 5), (6, 6, 6, 6, 6)))
        attendu = tranches(0, 0, 1, 2, 3, 4) | tranches(2, 0, 1, 2, 3, 4)
        self.assertEqual(masquees(cellules, self.COLONNES), attendu)
        self.assertEqual((cellules[0]["items"]["value"], cellules[2]["items"]["value"]), (21, 51))

    def test_cas_3_items_d_equipe_masque_la_ligne_du_produit_entiere_garde(self):
        """Items d'une équipe sous le seuil : la ligne de l'équipe est masquée en entier, items compris, et la ligne du produit aussi (D3 sur items) ;
        l'intervalle d'une équipe à items masqué n'est jamais lu. Garde : main fait de même."""
        cellules = retard(deux_equipes_et_produit((1, 1, 1, 1, 0), (6, 6, 6, 6, 6)))
        self.assertEqual(masquees(cellules, self.COLONNES), {(r, c) for r in (0, 2) for c in self.COLONNES})


# ---------------------------------------------------------------------------------------------------------------------------------------
# A1e et les identifiants
# ---------------------------------------------------------------------------------------------------------------------------------------

def identifiants(ids, compte=None):
    """(cellules du compte, cellules des identifiants) d'un nom N dont les identifiants valent `ids` ; le compte vaut leur somme, sauf `compte`."""
    n = sum(ids) if compte is None else compte
    nom = [("N", "delivery", n)]
    lignes = [("N", f"id{j + 1}", v) for j, v in enumerate(ids)]
    c = fv.masquer_vue("v_teams", NOMS_TEAMS, nom, T, {"v_team_jira_ids": (NOMS_IDS, lignes)})
    i = fv.masquer_vue("v_team_jira_ids", NOMS_IDS, lignes, T, {"v_teams": (NOMS_TEAMS, nom)})
    return c, i


class A1eEtIdentifiants(unittest.TestCase):
    def test_x44_le_compte_n_est_pas_masque_par_d2_et_les_trois_identifiants_le_sont(self):
        compte, ids = identifiants((5, 4, 4))
        self.assertEqual(masquees(compte, ["tickets"]), set(), "D2 ne masque jamais le compte")
        self.assertEqual(masquees(ids, ["tickets"]), {(0, "tickets"), (1, "tickets"), (2, "tickets")})

    def test_a1e_le_compte_moins_la_somme_des_bornes_basses_sous_le_seuil_masque_le_compte(self):
        """Quatre identifiants de 1 et un de 5, compte 9 : 9 - 5 x 1 = 4 < 5. Main publiait le compte (le contrôle de D2 réussissait à sa dernière passe)."""
        compte, ids = identifiants((1, 1, 1, 1, 5))
        self.assertEqual(masquees(compte, ["tickets"]), {(0, "tickets")})
        self.assertEqual(masquees(ids, ["tickets"]), {(j, "tickets") for j in range(5)})

    def test_a1e_au_seuil_exactement_le_compte_reste_publie_garde(self):
        """Compte 10, identifiants 1, 1, 1, 1 et 6 : 10 - 5 = 5, pas sous le seuil ; A1 échoue (S = 4) et masque l'identifiant publié. Garde : vert sur main."""
        compte, ids = identifiants((1, 1, 1, 1, 6))
        self.assertEqual(masquees(compte, ["tickets"]), set())
        self.assertEqual(masquees(ids, ["tickets"]), {(j, "tickets") for j in range(5)})

    def test_a1e_n_ajoute_rien_quand_le_compte_est_deja_masque_par_la_primaire(self):
        compte, ids = identifiants((1, 1, 1, 1))
        self.assertEqual(masquees(compte, ["tickets"]), {(0, "tickets")})
        self.assertEqual(masquees(ids, ["tickets"]), {(j, "tickets") for j in range(4)})

    def test_un_controle_reussi_ne_masque_que_les_identifiants_sous_le_seuil(self):
        compte, ids = identifiants((3, 4, 12, 9))          # k = 2, S = 7, Σlo = 2, Σhi = 8 : réussi ; compte 28, 28 - 4 = 24 >= 5
        self.assertEqual(masquees(compte, ["tickets"]), set())
        self.assertEqual(masquees(ids, ["tickets"]), {(0, "tickets"), (1, "tickets")})

    def test_aucun_identifiant_n_est_designe_par_sa_valeur(self):
        """Échec de A1 : tous les identifiants publiés sont masqués, jamais le plus petit visible seul, quel que soit l'ordre des lignes."""
        _, ids = identifiants((4, 4, 6, 6, 9))             # k = 2, S = 8 = 2 x 4
        self.assertEqual(masquees(ids, ["tickets"]), {(j, "tickets") for j in range(5)})
        _, ids = identifiants((9, 6, 6, 4, 4))
        self.assertEqual(masquees(ids, ["tickets"]), {(j, "tickets") for j in range(5)})


# ---------------------------------------------------------------------------------------------------------------------------------------
# Qualité : A1 sur les verdicts, A1q sur la ligne du produit
# ---------------------------------------------------------------------------------------------------------------------------------------

def equipe_qualite(equipe, audited, v):
    return (equipe, "story", "c1", audited, *v)


def qualite_equipe(lignes):
    return fv.masquer_vue("quality_by_team", NOMS_Q_EQUIPE, lignes, T)


def qualite_produit(produit, equipes):
    return fv.masquer_vue("quality_by_product", NOMS_Q_PRODUIT, [("story", "c1", *produit)], T, {"quality_by_team": (NOMS_Q_EQUIPE, equipes)})


class A1SurLesVerdicts(unittest.TestCase):
    def verifier(self, audited, v, attendu):
        cellules = qualite_equipe([equipe_qualite("A", audited, v)])
        self.assertEqual(masquees(cellules, QUALITE), attendu, f"audité {audited}, verdicts {v}")
        self.assertNotIn("masked", cellules[0]["audited"] if audited >= T else {}, "audité n'est jamais masqué par D2")

    def test_x46_trois_verdicts_masques_somme_egale_aux_bornes_hautes_tout_est_masque(self):
        self.verifier(17, (4, 4, 4, 5), {(0, c) for c in QUALITE[1:]})            # S = 12 = 3 x 4 ; audité publié

    def test_un_seul_verdict_masque_echoue(self):
        self.verifier(22, (4, 6, 6, 6), {(0, c) for c in QUALITE[1:]})

    def test_somme_masquee_sous_le_seuil_echoue(self):
        self.verifier(20, (1, 2, 8, 9), {(0, c) for c in QUALITE[1:]})

    def test_un_controle_reussi_ne_masque_que_les_verdicts_sous_le_seuil(self):
        self.verifier(40, (3, 4, 15, 18), {(0, "met"), (0, "not_met")})            # k = 2, S = 7 : réussi ; garde, main publiait la même image

    def test_audite_n_est_masque_que_par_la_primaire(self):
        cellules = qualite_equipe([equipe_qualite("A", 4, (4, 0, 0, 0))])
        self.assertIn("masked", cellules[0]["audited"])


class A1qSurLaLigneDuProduit(unittest.TestCase):
    def test_x22_deux_equipes_a_4_audites_et_une_a_30_la_ligne_du_produit_est_masquee(self):
        equipes = [equipe_qualite("A", 4, (4, 0, 0, 0)), equipe_qualite("B", 4, (4, 0, 0, 0)), equipe_qualite("C", 30, (10, 10, 5, 5))]
        produit = qualite_produit((38, 18, 10, 5, 5), equipes)
        self.assertEqual(masquees(produit, QUALITE), {(0, c) for c in QUALITE})    # S = 8 = Σhi : chaque audité d'équipe se lirait 4

    def test_une_seule_cellule_d_equipe_masquee_dans_une_colonne_masque_la_ligne_du_produit(self):
        equipes = [equipe_qualite("A", 3, (3, 0, 0, 0)), equipe_qualite("B", 30, (10, 10, 5, 5))]
        produit = qualite_produit((33, 13, 10, 5, 5), equipes)
        self.assertEqual(masquees(produit, QUALITE), {(0, c) for c in QUALITE})    # k = 1 < 2 sur la colonne audité

    def test_deux_couples_origine_maillon_distincts_la_cle_du_groupe_suit_la_migration_0045(self):
        # Parité avec le SQL (groupe : genre, critère, origine, maillon) : les cellules masquées du couple (o2, l2) ne comptent pas pour la ligne du couple (o1, l1).
        noms_e = NOMS_Q_EQUIPE[:3] + ["origin", "link"] + NOMS_Q_EQUIPE[3:]
        noms_p = noms_e[1:]

        def ligne(equipe, origin, link, audited, v):
            return (equipe, "story", "c1", origin, link, audited, *v)

        equipes = [ligne("A", "o1", "l1", 20, (5, 5, 5, 5)), ligne("B", "o1", "l1", 30, (10, 10, 5, 5)),
                   ligne("C", "o2", "l2", 4, (4, 0, 0, 0)), ligne("D", "o2", "l2", 4, (4, 0, 0, 0))]
        produit = fv.masquer_vue("quality_by_product", noms_p, [("story", "c1", "o1", "l1", 50, 15, 15, 10, 10)], T, {"quality_by_team": (noms_e, equipes)})
        self.assertEqual(masquees(produit, QUALITE), set())

    def test_sans_cellule_d_equipe_masquee_la_ligne_du_produit_reste_publiee(self):
        equipes = [equipe_qualite("A", 20, (5, 5, 5, 5)), equipe_qualite("B", 30, (10, 10, 5, 5))]
        produit = qualite_produit((50, 15, 15, 10, 10), equipes)
        self.assertEqual(masquees(produit, QUALITE), set())


# ---------------------------------------------------------------------------------------------------------------------------------------
# Photo : voisine de D15 par position, règle n de B15, clé de `rendre`
# ---------------------------------------------------------------------------------------------------------------------------------------

class VoisineParPosition(unittest.TestCase):
    @staticmethod
    def unite_fictive():
        unite = fv._UnitePhoto.__new__(fv._UnitePhoto)
        unite.seuil = T
        return unite

    def test_la_premiere_candidate_de_l_ordre_des_cles_est_choisie_sans_borne_haute_enregistree(self):
        u = {"relations": [("eq", 0, ((0, 1), (1, -1), (2, -1), (3, -1)))], "cellule": [True] * 4, "publiee": [False, True, True, True],
             "valeur": [None, 12, 3, 9]}
        self.assertEqual(self.unite_fictive()._voisine(u, 0), (1, None))       # main : (2, 9), la plus petite valeur et son bord

    def test_la_valeur_ne_change_pas_le_choix(self):
        u = {"relations": [("eq", 0, ((0, 1), (1, -1), (2, -1)))], "cellule": [True] * 3, "publiee": [False, True, True], "valeur": [None, 7, 7]}
        for valeurs in ([None, 7, 7], [None, 1, 99], [None, 99, 1]):
            u["valeur"] = valeurs
            self.assertEqual(self.unite_fictive()._voisine(u, 0), (1, None), valeurs)

    def test_une_candidate_masquee_n_est_jamais_choisie_et_l_anneau_suivant_garde_la_position(self):
        u = {"relations": [("eq", 0, ((0, 1), (1, -1))), ("eq", 0, ((1, 1), (2, -1), (3, -1)))], "cellule": [True] * 4,
             "publiee": [False, False, True, True], "valeur": [None, None, 11, 6]}
        self.assertEqual(self.unite_fictive()._voisine(u, 0), (2, None))       # anneau 2 : 2 et 3, la première par position ; main : 3 (la plus petite)


class ExempleDeLaFiche(unittest.TestCase):
    """Exemple de la fiche d'encadrement (photo, deux semaines, une version par semaine ; essai f4_exemple.py de diag-q9) : semaine 1 sans affects 0, trouvé 7,
    créés 7 ; semaine 2 sans affects 6, trouvé 5, créés 11. Main publie « sans affects 6 » de la semaine 2 et masque son trouvé (la voisine choisie par valeur
    lit un ordre entre cellules masquée et publiées) ; la voisine par position masque « sans affects » de la semaine 2 et publie le trouvé 5."""
    NOMS = ["week_start", "n_adopted", "team", "version_no", "found", "defects_created", "defects_without_affects", "resolved_week", "resolved_week_defects"]
    LIGNES = [("2026-03-02", True, "A", None, None, 7, 0, 20, 10), ("2026-03-02", True, "A", 1, 7, None, None, None, None),
              ("2026-03-09", True, "A", None, None, 11, 6, 20, 10), ("2026-03-09", True, "A", 11, 5, None, None, None, None)]

    def test_la_voisine_par_position_masque_sans_affects_de_la_semaine_deux(self):
        cellules = fv.masquer_vue(fv.VUE_PHOTO, self.NOMS, self.LIGNES, T)
        attendu = {(0, "defects_created"), (0, "defects_without_affects"), (2, "defects_created"), (2, "defects_without_affects")}
        self.assertEqual(masquees(cellules, ["found", "defects_created", "defects_without_affects"]), attendu)
        self.assertEqual(cellules[3]["found"], {"value": 5})
        self.assertEqual(cellules[1]["found"], {"value": 7})


class RegleNDeB15(unittest.TestCase):
    """B15, règle n (D19, point 5) : une cellule masquée par la primaire dont une relation d'égalité n'a plus aucun terme publié part sans borne haute ;
    sinon sa borne de départ reste seuil - 1. Fonction pure `fv._haut_depart_primaire(seuil, relations)`, où `relations` donne, pour chaque relation d'égalité
    dont la cellule est un terme, la liste des états publié (True) ou masqué (False) de ses autres termes ; elle sert les unités bâties sur D2 corrigé
    (la photo garde ses bornes). Nom proposé par les tests : une précision de spec à confirmer (rapport de la tâche 25.3)."""

    def test_sans_relation_la_borne_reste_seuil_moins_un(self):
        self.assertEqual(fv._haut_depart_primaire(T, []), T - 1)

    def test_une_relation_avec_un_terme_publie_garde_la_borne(self):
        self.assertEqual(fv._haut_depart_primaire(T, [[False, True, False]]), T - 1)

    def test_une_relation_sans_terme_publie_part_sans_borne_haute(self):
        self.assertIsNone(fv._haut_depart_primaire(T, [[False, False]]))

    def test_une_seule_relation_sans_terme_publie_suffit(self):
        self.assertIsNone(fv._haut_depart_primaire(T, [[True], [False, False, False]]))
        self.assertEqual(fv._haut_depart_primaire(T + 5, [[True], [False, True]]), T + 4)


class CleDeLaPhotoDansRendre(unittest.TestCase):
    """Une équipe nommée '' a la clé de la ligne de couverture (équipe absente) : sans départage par position, la sortie dépend de l'ordre reçu. La clé devient
    (week_start, 0 pour la ligne sans équipe et 1 sinon, équipe, version_no) (D19, « Photo: tie-break by position and reserved name »)."""
    NOMS = ["week_start", "n_adopted", "team", "version_no", "found", "defects_created", "defects_without_affects", "resolved_week", "resolved_week_defects"]
    COUVERTURE = ("2026-03-02", False, None, None, None, None, None, None, None)
    EQUIPE_VIDE = ("2026-03-02", True, "", None, None, 30, 22, 20, 10)

    def sortie(self, lignes):
        return fv.rendre(self.NOMS, lignes, T, Messages(CATALOGS, "fr"), vue=fv.VUE_PHOTO)

    def test_la_meme_sortie_pour_les_deux_ordres_recus(self):
        self.assertEqual(self.sortie([self.COUVERTURE, self.EQUIPE_VIDE]), self.sortie([self.EQUIPE_VIDE, self.COUVERTURE]))

    def test_la_ligne_sans_equipe_vient_avant_l_equipe_nommee_vide(self):
        corps = self.sortie([self.EQUIPE_VIDE, self.COUVERTURE]).splitlines()[2:]
        self.assertIn("False", corps[0])
        self.assertIn("True", corps[1])


# ---------------------------------------------------------------------------------------------------------------------------------------
# Les six refus en place (verts sur main par construction) et la garde des migrations appliquées
# ---------------------------------------------------------------------------------------------------------------------------------------

def phrase(vue, langue="fr"):
    return CATALOGS[langue]["masking_not_guaranteed"].format(view=vue)


# Les six refus en place (verts sur main par construction) sont dans tests/flow_views/test_masquage_d2_a1n_refus.py : seul fichier de cette tâche
# qui se commite avant le code, la règle de tête du groupe 24 (« the commit says so »).


class FausseConnexion:
    """Connexion simulée : la lecture du catalogue (la garde) et le SELECT des vues ; chaque requête et chaque rôle sont gardés."""

    def __init__(self, journal, empreintes, vues):
        self.journal, self.empreintes, self.vues = journal, empreintes, vues

    def execute(self, sql, *args):
        self.journal.append(("sql", sql))
        if "pg_proc" in sql:
            schema = "quality" if "quality.d2_a1n" in sql else "flow"
            resultat = self.empreintes.get(schema, "absente")
            if isinstance(resultat, Exception):
                raise resultat
            lignes = [] if resultat == "absente" else [(resultat,)]
            return Curseur(["md5"], lignes)
        correspondance = re.search(r"FROM (\w+)\.(\w+)", sql)
        vue = correspondance.group(2)
        return Curseur(self.vues[vue][0], self.vues[vue][1])

    def close(self):
        self.journal.append(("close", None))


class Curseur:
    def __init__(self, noms, lignes):
        self.description = [types.SimpleNamespace(name=n) for n in noms]
        self._lignes = lignes

    def fetchall(self):
        return list(self._lignes)

    def fetchone(self):
        return self._lignes[0] if self._lignes else None


def ligne_servie(vue):
    """Une ligne synthétique dont tous les comptes valent 20 : aucune règle ne la masque, `show` imprime donc des chiffres."""
    return tuple(20 if c in fv.COLONNES_COMPTE else "x" for c in COLONNES[vue])


def toutes_les_vues():
    vues = {vue: (COLONNES[vue], lignes_de(vue)) for vue in COLONNES}
    for vue in ("v_team_fix_version_lag", "quality_by_team", "quality_by_product"):
        vues[vue] = (COLONNES[vue], [ligne_servie(vue)])
    return vues


def hors_des_listes(*vues):
    """La levée inscrite dans le test seul : les vues données sortent des deux listes de refus."""
    restantes = tuple(v for v in fv.VUES_MASQUAGE_NON_GARANTI if v not in vues)
    signatures = {v: s for v, s in fv.SIGNATURES_REFUSEES.items() if v not in vues}
    return mock.patch.object(fv, "VUES_MASQUAGE_NON_GARANTI", restantes), mock.patch.object(fv, "SIGNATURES_REFUSEES", signatures)


class GardeDesMigrationsAppliquees(unittest.TestCase):
    """Conception D19, « Refusals kept », condition 1 (b) : une vue de la correction qui n'est plus dans les listes n'est servie que si la lecture du
    catalogue (`SELECT md5(prosrc) FROM pg_catalog.pg_proc WHERE oid = to_regproc('<schéma>.d2_a1n')`) donne l'empreinte que le lecteur garde pour ce schéma
    (`fv.EMPREINTES_D2_A1N`, schéma -> md5 : nom proposé par les tests, précision de spec à confirmer) ; sans ligne, NULL ou autre empreinte : refusée comme une vue
    listée. La requête passe sur la connexion que `lire` ouvre sous le rôle des vues du schéma de la vue, avant le SELECT. Rouge contre main (aucune garde)."""

    def lancer_avec_base(self, argv, vue, empreintes, erreur_de_connexion=None, vues=None):
        journal: list = []
        connexions: list = []

        def connecter(*args, role=None, **options):
            if erreur_de_connexion is not None:
                raise erreur_de_connexion
            connexions.append(role)
            return FausseConnexion(journal, empreintes, vues or toutes_les_vues())

        sortie, erreur = io.StringIO(), io.StringIO()
        liste, signatures = hors_des_listes(vue)
        with liste, signatures, mock.patch.object(fv, "seuil_configure", return_value=T), mock.patch.object(fv.db, "connect", side_effect=connecter), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = fv.main(argv)
        return code, sortie.getvalue(), erreur.getvalue(), journal, connexions

    def attendu_refus(self, vue, empreintes):
        code, sortie, erreur, journal, _ = self.lancer_avec_base(["show", vue], vue, empreintes)
        self.assertEqual((code, sortie), (5, ""), (vue, empreintes))
        self.assertEqual(erreur.splitlines(), [phrase(vue)])
        selects = [s for genre, s in journal if genre == "sql" and "pg_proc" not in s and f".{vue}" in s]
        self.assertEqual(selects, [], "aucune cellule lue d'une vue refusée")

    def test_show_refuse_la_vue_du_retard_quand_le_catalogue_ne_repond_aucune_ligne(self):
        self.attendu_refus("v_team_fix_version_lag", {"flow": "absente"})

    def test_show_refuse_la_vue_du_retard_quand_le_catalogue_repond_null(self):
        self.attendu_refus("v_team_fix_version_lag", {"flow": None})

    def test_show_refuse_la_vue_du_retard_quand_l_empreinte_est_une_autre(self):
        self.attendu_refus("v_team_fix_version_lag", {"flow": "0" * 32})

    def test_show_refuse_chaque_vue_de_qualite_quand_la_fonction_du_schema_quality_manque(self):
        for vue in ("quality_by_team", "quality_by_product"):
            with self.subTest(vue=vue):
                self.attendu_refus(vue, {"quality": "absente", "flow": "1" * 32})      # une empreinte du schéma flow ne sert jamais une vue de qualité

    def test_la_requete_passe_sur_la_connexion_de_lire_sous_le_role_des_vues_du_schema(self):
        for vue, role in (("v_team_fix_version_lag", "pmzilla_flow_views"), ("quality_by_team", "pmzilla_quality_views")):
            with self.subTest(vue=vue):
                _, _, _, journal, connexions = self.lancer_avec_base(["show", vue], vue, {"flow": "absente", "quality": "absente"})
                self.assertEqual(set(connexions), {role})
                requetes = [s for genre, s in journal if genre == "sql"]
                self.assertIn("pg_catalog.pg_proc", requetes[0], "la lecture du catalogue passe avant le SELECT de la vue")
                schema = "quality" if vue.startswith("quality") else "flow"
                self.assertIn(f"to_regproc('{schema}.d2_a1n')", requetes[0])
                self.assertIn("md5(prosrc)", requetes[0])

    def test_l_empreinte_attendue_sert_la_vue(self):
        for vue, schema in (("v_team_fix_version_lag", "flow"), ("quality_by_team", "quality"), ("quality_by_product", "quality")):
            with self.subTest(vue=vue):
                empreintes = {schema: fv.EMPREINTES_D2_A1N[schema]}
                code, sortie, erreur, _, _ = self.lancer_avec_base(["show", vue], vue, empreintes)
                self.assertEqual((code, erreur), (0, ""))
                self.assertIn("20", sortie)

    def test_une_erreur_de_connexion_donne_le_code_1_et_la_ligne_d_erreur_sans_rien_publier(self):
        code, sortie, erreur, _, _ = self.lancer_avec_base(["show", "v_team_fix_version_lag"], "v_team_fix_version_lag", {},
                                                           erreur_de_connexion=db.ErreurBase("connexion refusée"))
        self.assertEqual((code, sortie), (1, ""))
        self.assertEqual(erreur.splitlines(), [Messages(CATALOGS, "fr")("error", message="connexion refusée")])

    def test_une_erreur_de_la_lecture_du_catalogue_donne_le_code_1_et_rien_n_est_publie(self):
        code, sortie, erreur, _, _ = self.lancer_avec_base(["show", "v_team_fix_version_lag"], "v_team_fix_version_lag",
                                                           {"flow": db.ErreurBase("catalogue illisible")})
        self.assertEqual((code, sortie), (1, ""))
        self.assertEqual(erreur.splitlines(), [Messages(CATALOGS, "fr")("error", message="catalogue illisible")])

    def test_masked_cells_donne_la_ligne_de_refus_de_la_vue_compte_les_autres_et_sort_au_code_5(self):
        code, sortie, erreur, _, _ = self.lancer_avec_base(["masked-cells"], "v_team_fix_version_lag", {"flow": "absente", "quality": "absente"})
        lignes = sortie.splitlines()
        self.assertEqual(code, 5)
        self.assertIn(CATALOGS["fr"]["masked_cells_not_guaranteed"].format(view="v_team_fix_version_lag"), lignes)
        self.assertTrue(any(l.startswith("vue v_team_status") for l in lignes), "les autres vues sont comptées")
        self.assertEqual(erreur, "")

    def test_masked_cells_sert_la_vue_avec_l_empreinte_attendue(self):
        empreintes = {"flow": fv.EMPREINTES_D2_A1N["flow"], "quality": fv.EMPREINTES_D2_A1N["quality"]}
        code, sortie, _, _, _ = self.lancer_avec_base(["masked-cells"], "v_team_fix_version_lag", empreintes)
        self.assertEqual(code, 5, "les autres vues refusées de la liste gardent le code 5")
        self.assertFalse(any("v_team_fix_version_lag : refusée" in l for l in sortie.splitlines()))

    def test_masked_cells_une_erreur_de_connexion_garde_le_code_1_et_aucune_ligne_imprimee(self):
        code, sortie, erreur, _, _ = self.lancer_avec_base(["masked-cells"], "v_team_fix_version_lag", {}, erreur_de_connexion=db.ErreurBase("connexion refusée"))
        self.assertEqual((code, sortie), (1, ""))
        self.assertEqual(erreur.splitlines(), [Messages(CATALOGS, "fr")("error", message="connexion refusée")])

    def test_une_vue_hors_de_la_correction_ne_lit_aucun_catalogue(self):
        journal: list = []

        def connecter(*args, role=None, **options):
            return FausseConnexion(journal, {}, toutes_les_vues())

        sortie, erreur = io.StringIO(), io.StringIO()
        with mock.patch.object(fv, "seuil_configure", return_value=T), mock.patch.object(fv.db, "connect", side_effect=connecter), \
                contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(erreur):
            code = fv.main(["show", "v_team_status"])
        self.assertEqual(code, 0)
        self.assertEqual([s for genre, s in journal if genre == "sql" and "pg_proc" in s], [])


if __name__ == "__main__":
    unittest.main()
