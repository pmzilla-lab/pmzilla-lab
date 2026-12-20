"""
Oracle de la correction de D2, variante a1n (change masking-sums, groupe 25, tâche 25.2 ; conception D19, « Oracle » ; décisions R-20261122-08, -12, -14).

    bash tests/run_all.sh oracle_masquage          (jamais `discover -p`, jamais un appel direct à unittest : conception D8)

Pur, sans base : `masquer_vue` est appliquée à chaque monde d'une famille, les mondes sont groupés par IMAGE publiée (ce que l'attaquant lit),
et le critère de D1 est jugé sur chaque groupe, avec pour seule exemption la cellule redondante de D19 (aux trois conditions, `seulement_redondant`) : une cellule masquée qui n'a qu'une valeur parmi les mondes du groupe, ou une somme
de 2 à 5 cellules masquées qui n'a qu'une valeur sous le seuil, est un groupe fautif. Chaque test échoue sur un groupe fautif.

Familles (conception D19) :
  - F1, la ligne du retard : une équipe, un trimestre, items de 1 à 25, cinq tranches, toutes les compositions (142 505 mondes, entière) ;
  - les identifiants : un nom, de un à cinq identifiants de compte au moins 1, compte jusqu'à 25 (v_teams et v_team_jira_ids ensemble) ;
  - une ligne de qualité : audité jusqu'à 25, quatre verdicts (quality_by_team) ;
  - deux équipes de qualité et la ligne du produit (quality_by_product lit les lignes d'équipe de quality_by_team, `liees`) : couples d'images tirés avec
    une graine fixe, le groupe de chaque couple énuméré en entier ; les bornes sont écrites dans la sortie ;
  - F2, la part et le retard joints d'une équipe et d'un trimestre (D5-c) : la part sur sa première règle D2, le retard sur a1n ; énumérée en entier
    jusqu'à F2_NMAX, la plage écrite dans la sortie ;
  - la part seule, témoin à 0.
Un groupe fautif dont un monde touche le bord de la plage et dont le total (compte d'un nom, items de la part) est masqué n'est pas borné : il est
compté « au bord » et écrit dans la sortie, jamais jugé sur une plage tronquée.
Rouge contre main : la règle de main (D2 du plus petit terme, complément) fuit dans les trois premières familles. Chiffres inventés.
"""
import itertools
import random
import sys
import time
import unittest
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

T = fv.PLANCHER
S = list(fv.SEAUX_RETARD)
NOMS_RETARD = ["team", "quarter_start", "items", *S]
NOMS_PART = ["team", "quarter_start", "items", "with_fix_version", "share_percent", "with_fix_version_min"]
NOMS_TEAMS = ["team", "team_type", "tickets"]
NOMS_IDS = ["team", "jira_team_id", "tickets"]
COLONNES_Q = ["audited", "met", "not_met", "not_applicable", "undetermined"]
NOMS_Q_EQUIPE = ["team", "item_kind", "criterion_code", *COLONNES_Q]
NOMS_Q_PRODUIT = NOMS_Q_EQUIPE[1:]
NMAX = 25                    # items du retard, compte d'un nom, audité d'une ligne : 1 à 25 (D19)
KMAX = 5                     # identifiants d'un nom : de un à cinq
F2_NMAX = 30                 # F2 : items de la part jusqu'à 30, énumérée en entier (1 947 791 mondes, quelques secondes : elle tient dans le budget de 120 s)
Q2_NMAX = 12                 # deux équipes de qualité : audité de 1 à 12 par équipe
Q2_COUPLES = 150             # couples d'images tirés (graine fixe), chaque groupe de couple énuméré en entier
GRAINE = 20261122


def valeur(cellule):
    return None if "masked" in cellule else cellule["value"]


def compositions(total, k, mini=0):
    """Toutes les suites de k entiers au moins égaux à `mini` et de somme `total`."""
    if k == 1:
        if total >= mini:
            yield (total,)
        return
    for a in range(mini, total - mini * (k - 1) + 1):
        for reste in compositions(total - a, k - 1, mini):
            yield (a, *reste)


def _parties_sous_seuil(masquees, monde, seuil, taille_max):
    """Parties de 2 à `taille_max` cellules masquées, de somme sous le seuil au premier monde : seules candidates d'une somme unique sous le seuil."""
    ordre = sorted(masquees, key=lambda i: monde[i])
    sorties = []

    def poser(depart, courant, somme):
        if len(courant) >= 2:
            sorties.append(tuple(courant))
        if len(courant) == taille_max:
            return
        for j in range(depart, len(ordre)):
            v = monde[ordre[j]]
            if somme + v >= seuil:
                break
            courant.append(ordre[j])
            poser(j + 1, courant, somme + v)
            courant.pop()
    poser(0, [], 0)
    return sorties


def constats(masquees, mondes, noms, seuil=T, pseudo=(), taille_max=5):
    """Critère de D1 sur un groupe : les cellules masquées qui n'ont qu'une valeur parmi `mondes` (les `pseudo` sont des quantités dérivées protégées
    comme une cellule masquée), et les sommes de 2 à 5 cellules masquées qui n'ont qu'une valeur sous le seuil. Élimination de candidats."""
    masquees = list(masquees)
    if not mondes or not (masquees or pseudo):
        return []
    premier = mondes[0]
    seuls = masquees + list(pseudo)
    parties = _parties_sous_seuil(masquees, premier, seuil, taille_max)
    base = {p: sum(premier[i] for i in p) for p in parties}
    for monde in mondes[1:]:
        if seuls:
            seuls = [i for i in seuls if monde[i] == premier[i]]
        if parties:
            parties = [p for p in parties if sum(monde[i] for i in p) == base[p]]
        if not seuls and not parties:
            return []
    return [f"{noms[i]} = {premier[i]}" for i in seuls] + [f"somme {[noms[i] for i in p]} = {base[p]}" for p in parties]


class Bilan:
    """Résultat d'une famille : mondes, images, groupes fautifs (avec le premier exemple), groupes au bord, cellules masquées."""

    def __init__(self, famille: str):
        self.famille, self.mondes, self.images = famille, 0, 0
        self.fautifs, self.au_bord, self.masquees, self.cellules = 0, 0, 0, 0
        self.exemple = None
        self.duree = 0.0

    def fautif(self, image, mondes, constat):
        self.fautifs += 1
        if self.exemple is None:
            self.exemple = (image, len(mondes), mondes[:3], constat[:4])

    def ligne(self) -> str:
        return (f"oracle {self.famille} : mondes={self.mondes} images={self.images} groupes fautifs={self.fautifs} au bord={self.au_bord} "
                f"cellules masquées={self.masquees}/{self.cellules} durée={self.duree:.1f} s")


def ecrire(bilan: Bilan, plage: str) -> None:
    sys.stderr.write(f"{bilan.ligne()} ; plage : {plage}\n")


class FamilleF1(unittest.TestCase):
    """F1, la ligne du retard seule : les 142 505 mondes d'une équipe, d'un trimestre, items de 1 à 25."""

    @classmethod
    def setUpClass(cls):
        debut = time.perf_counter()
        bilan = Bilan("F1 ligne du retard")
        groupes = defaultdict(list)
        for n in range(1, NMAX + 1):
            for s in compositions(n, 5):
                cs = fv.masquer_vue(fv.VUE_RETARD, NOMS_RETARD, [("A", "2026-04-01", n, *s)], T)[0]
                image = tuple(valeur(cs[c]) for c in ["items", *S])
                groupes[image].append((n, *s))
                bilan.mondes += 1
                bilan.masquees += sum(v is None for v in image)
                bilan.cellules += 6
        cls.items_masques_au_dela_du_seuil = []
        noms = ["items", *S]
        for image, mondes in groupes.items():
            masquees = [i for i in range(6) if image[i] is None]
            if image[0] is not None and image[0] != mondes[0][0]:
                raise AssertionError("items publié : il fixe n")
            if image[0] is None and max(m[0] for m in mondes) >= T:
                # items masqué par autre chose que la primaire : D2 ne masque jamais le total (D19) ; le groupe n'est pas borné, il est écrit à part
                cls.items_masques_au_dela_du_seuil.append((image, len(mondes), max(m[0] for m in mondes)))
                continue
            constat = constats(masquees, mondes, noms)
            if constat:
                bilan.fautif(image, mondes, constat)
        bilan.images = len(groupes)
        bilan.duree = time.perf_counter() - debut
        cls.bilan = bilan
        ecrire(bilan, f"items 1 à {NMAX}, cinq tranches, toutes les compositions (entière)")

    def test_aucun_groupe_fautif(self):
        self.assertEqual(self.bilan.fautifs, 0, f"{self.bilan.ligne()} ; premier : {self.bilan.exemple}")

    def test_items_n_est_masque_que_par_la_primaire(self):
        """D2 ne masque jamais le total (D19) : un items masqué est sous le seuil, le groupe de son image est borné."""
        self.assertEqual(self.items_masques_au_dela_du_seuil, [], "items masqué avec un monde à n >= seuil : le total n'est masqué que par une règle publique")


def image_identifiants(ids):
    """Un nom A de compte somme des identifiants (données propres, le cas le plus défavorable), sans vue des statuts : (compte, identifiants...)."""
    n = sum(ids)
    lignes_nom = [("A", "delivery", n)]
    lignes_ids = [("A", f"id{j}", v) for j, v in enumerate(ids)]
    compte = fv.masquer_vue("v_teams", NOMS_TEAMS, lignes_nom, T, {"v_team_jira_ids": (NOMS_IDS, lignes_ids)})[0]["tickets"]
    cellules = fv.masquer_vue("v_team_jira_ids", NOMS_IDS, lignes_ids, T, {"v_teams": (NOMS_TEAMS, lignes_nom)})
    return (valeur(compte),) + tuple(valeur(c["tickets"]) for c in cellules)


class FamilleIdentifiants(unittest.TestCase):
    """Un nom, de un à cinq identifiants (comptes au moins 1, lo = 1), compte jusqu'à 25."""

    @classmethod
    def setUpClass(cls):
        debut = time.perf_counter()
        bilan = Bilan("identifiants")
        cls.incomplets = []
        for k in range(1, KMAX + 1):
            groupes = defaultdict(list)
            for n in range(k, NMAX + 1):
                for ids in compositions(n, k, 1):
                    image = image_identifiants(ids)
                    groupes[image].append((n, *ids))
                    bilan.mondes += 1
                    bilan.masquees += sum(v is None for v in image)
                    bilan.cellules += k + 1
            noms = ["compte"] + [f"id{j}" for j in range(k)]
            for image, mondes in groupes.items():
                if image[0] is None and any(m[0] == NMAX for m in mondes):
                    cls.incomplets.append((k, image, len(mondes)))     # compte masqué avec un monde au bord : le groupe n'est pas borné
                    bilan.au_bord += 1
                    continue
                masquees = [i for i in range(k + 1) if image[i] is None]
                constat = constats(masquees, mondes, noms)
                if constat:
                    bilan.fautif(image, mondes, constat)
            bilan.images += len(groupes)
        bilan.duree = time.perf_counter() - debut
        cls.bilan = bilan
        ecrire(bilan, f"un nom, {KMAX} identifiants au plus de compte au moins 1, compte jusqu'à {NMAX} (entière)")

    def test_aucun_groupe_fautif(self):
        self.assertEqual(self.bilan.fautifs, 0, f"{self.bilan.ligne()} ; premier : {self.bilan.exemple}")

    def test_le_compte_masque_est_borne(self):
        """A1e : le compte d'un nom n'est masqué que par une règle publique (sous le seuil, ou compte moins Σlo sous le seuil) : jamais un groupe
        de compte masqué qui atteint le bord de la plage."""
        self.assertEqual(self.incomplets, [], "groupe à compte masqué non borné")


def image_equipe_qualite(equipe, w):
    ligne = (equipe, "story", "c1", *w)
    cs = fv.masquer_vue("quality_by_team", NOMS_Q_EQUIPE, [ligne], T)[0]
    return tuple(valeur(cs[c]) for c in COLONNES_Q)


class FamilleQualiteUneLigne(unittest.TestCase):
    """Une ligne de qualité : audité de 1 à 25 (la somme des quatre verdicts), toutes les répartitions en quatre verdicts."""

    @classmethod
    def setUpClass(cls):
        debut = time.perf_counter()
        bilan = Bilan("qualité une ligne")
        groupes = defaultdict(list)
        for n in range(1, NMAX + 1):
            for v in compositions(n, 4):
                image = image_equipe_qualite("A", (n, *v))
                groupes[image].append((n, *v))
                bilan.mondes += 1
                bilan.masquees += sum(x is None for x in image)
                bilan.cellules += 5
        for image, mondes in groupes.items():
            masquees = [i for i in range(5) if image[i] is None]
            constat = constats(masquees, mondes, COLONNES_Q)
            if constat:
                bilan.fautif(image, mondes, constat)
        bilan.images = len(groupes)
        bilan.duree = time.perf_counter() - debut
        cls.bilan = bilan
        ecrire(bilan, f"audité 1 à {NMAX}, quatre verdicts, toutes les répartitions (entière)")

    def test_aucun_groupe_fautif(self):
        self.assertEqual(self.bilan.fautifs, 0, f"{self.bilan.ligne()} ; premier : {self.bilan.exemple}")


def seulement_redondant(image, constat) -> bool:
    """Ligne du produit de la qualité (D19, « Redundant cell », décision de l'auteur R-20261123-09 (2)) : un constat est une cellule redondante, jamais une fuite, aux trois
    conditions, toutes requises : (1) sa valeur unique atteint le seuil ; (2) cette valeur est fixée par les cellules publiées seules (une cellule seule du produit dont les deux
    cellules d'équipe de la colonne sont publiées : la valeur est leur somme) ; (3) son groupe ne contient aucune somme dérivable sous le seuil (un constat « somme », qui est
    toujours sous le seuil). La valeur ne révèle alors rien sous le seuil et n'ajoute aucune relation. Tout autre constat est un groupe fautif ; `constat` est la liste entière
    du groupe, la condition (3) regarde donc aussi les autres constats. Remplace : « aucune exemption » de « Oracle » et la classe « redondant » non écrite. Retrait : si un
    constat de l'oracle remplit les trois conditions et révèle pourtant une valeur sous le seuil, ou si D1 est redéfini ; l'exemption tombe alors et la question revient à
    l'auteur (décision de l'auteur R-20261123-15 (2))."""
    for x in constat:
        nom, _, v = x.rpartition(" = ")
        if x.startswith("somme"):                                      # condition 3 : une somme dérivable sous le seuil dans le groupe
            return False
        if int(v) < T or not nom.startswith("P."):                     # condition 1 : la valeur unique atteint le seuil ; seule une cellule du produit est redondante
            return False
        colonne = COLONNES_Q.index(nom[2:])
        if image[colonne] is None or image[5 + colonne] is None:       # condition 2 : fixée par les cellules publiées seules (les deux équipes de la colonne)
            return False
    return True


class FamilleQualiteDeuxEquipesEtProduit(unittest.TestCase):
    """Deux équipes de qualité et la ligne du produit (A1q) : chaque équipe a un audité de 1 à Q2_NMAX ; des couples d'images d'équipe sont tirés
    avec une graine fixe et le groupe de chaque couple (toutes les paires de mondes) est énuméré en entier ; l'image est (équipe A, équipe B, produit)."""

    @classmethod
    def setUpClass(cls):
        debut = time.perf_counter()
        bilan = Bilan("qualité deux équipes et produit")
        par_image = defaultdict(list)
        for n in range(1, Q2_NMAX + 1):
            for v in compositions(n, 4):
                par_image[image_equipe_qualite("A", (n, *v))].append((n, *v))
        images = sorted(par_image, key=lambda im: tuple(-1 if x is None else x for x in im))
        hasard = random.Random(GRAINE)
        couples = [(hasard.choice(images), hasard.choice(images)) for _ in range(Q2_COUPLES)]
        noms = [f"{e}.{c}" for e in "ABP" for c in COLONNES_Q]
        for ia, ib in dict.fromkeys(couples):
            bloc = defaultdict(list)
            for wa in par_image[ia]:
                for wb in par_image[ib]:
                    produit = tuple(a + b for a, b in zip(wa, wb))
                    lignes_equipes = [("A", "story", "c1", *wa), ("B", "story", "c1", *wb)]
                    cp = fv.masquer_vue("quality_by_product", NOMS_Q_PRODUIT, [("story", "c1", *produit)], T,
                                        {"quality_by_team": (NOMS_Q_EQUIPE, lignes_equipes)})[0]
                    bloc[tuple(valeur(cp[c]) for c in COLONNES_Q)].append((*wa, *wb, *produit))
                    bilan.mondes += 1
            for ip, mondes in bloc.items():
                image = (*ia, *ib, *ip)
                bilan.masquees += sum(x is None for x in image) * len(mondes)
                bilan.cellules += 15 * len(mondes)
                masquees = [i for i in range(15) if image[i] is None]
                constat = constats(masquees, mondes, noms)
                if constat and not seulement_redondant(image, constat):
                    bilan.fautif(image, mondes, constat)
            bilan.images += len(bloc)
        bilan.duree = time.perf_counter() - debut
        cls.bilan = bilan
        ecrire(bilan, f"audité par équipe 1 à {Q2_NMAX}, {len(set(couples))} couples d'images tirés (graine {GRAINE}), groupes de couple entiers")

    def test_aucun_groupe_fautif(self):
        self.assertEqual(self.bilan.fautifs, 0, f"{self.bilan.ligne()} ; premier : {self.bilan.exemple}")


class CelluleRedondante(unittest.TestCase):
    """Tâche 30.1 (D19, « Redundant cell » ; R-20261123-09 (2)) : l'exemption aux trois conditions, et un cas qui n'en remplit qu'une partie est compté comme fuite, un cas par
    condition manquante. Image : (équipe A, équipe B, produit), cinq colonnes chacune. VERT SUR MAIN : `seulement_redondant` (commit eb1fd129) applique déjà les trois conditions
    sans qu'un test le prouve ; ces tests écrivent la règle et la gardent. Scénario S4 du rejeu : audité du produit masqué par A1q, 38 = 15 + 23 (audités d'équipe publiés)."""

    PUBLIEE = (15, None, None, None, None)
    AUTRE = (23, None, None, None, None)
    MASQUEE = (None, None, None, None, None)
    PRODUIT_MASQUE = (None, None, None, None, None)

    def test_la_cellule_redondante_aux_trois_conditions_n_est_pas_une_fuite(self):
        image = (*self.PUBLIEE, *self.AUTRE, *self.PRODUIT_MASQUE)
        self.assertTrue(seulement_redondant(image, ["P.audited = 38"]))

    def test_une_valeur_unique_sous_le_seuil_fixee_par_des_cellules_publiees_est_une_fuite(self):
        """Condition 1 manquante : 3 + 0 publiés, la valeur 3 est sous le seuil."""
        image = (3, None, None, None, None, 0, None, None, None, None, *self.PRODUIT_MASQUE)
        self.assertFalse(seulement_redondant(image, ["P.audited = 3"]))

    def test_une_valeur_unique_au_moins_au_seuil_fixee_par_une_cellule_masquee_est_une_fuite(self):
        """Condition 2 manquante : la cellule de la seconde équipe est masquée, la valeur 38 n'est pas fixée par les cellules publiées seules."""
        image = (*self.PUBLIEE, *self.MASQUEE, *self.PRODUIT_MASQUE)
        self.assertFalse(seulement_redondant(image, ["P.audited = 38"]))

    def test_une_valeur_unique_au_moins_au_seuil_avec_une_somme_sous_le_seuil_dans_le_groupe_est_une_fuite(self):
        """Condition 3 manquante : le groupe contient une somme dérivable de 4, sous le seuil."""
        image = (*self.PUBLIEE, *self.AUTRE, *self.PRODUIT_MASQUE)
        self.assertFalse(seulement_redondant(image, ["P.audited = 38", "somme ['A.met', 'B.met'] = 4"]))
        self.assertFalse(seulement_redondant(image, ["somme ['A.met', 'B.met'] = 4", "P.audited = 38"]), "l'ordre des constats ne change rien")

    def test_une_cellule_d_equipe_a_valeur_unique_n_est_jamais_redondante(self):
        image = (*self.PUBLIEE, *self.AUTRE, *self.PRODUIT_MASQUE)
        self.assertFalse(seulement_redondant(image, ["A.met = 38"]))

    def test_un_groupe_dont_un_seul_constat_echoue_est_fautif(self):
        image = (*self.PUBLIEE, *self.AUTRE, *self.PRODUIT_MASQUE)
        self.assertFalse(seulement_redondant(image, ["P.audited = 38", "A.met = 12"]))


def ligne_part(equipe, n, a):
    """Ligne brute de la vue de la part au plancher : la borne publiée with_fix_version_min n'existe que lorsque les items sont visibles et que le
    compte sans fix version est sous le seuil."""
    items_ok = n >= T and not (n == T and a == 0)
    borne = None if not items_ok or n - a >= T else n - 4
    return (equipe, "q", n, a, round(100.0 * a / n, 1) if n else None, borne)


def image_part(n, a):
    lp = ligne_part("A", n, a)
    cp = fv.masquer_vue(fv.VUE_PART, NOMS_PART, [lp], T)[0]
    return lp, (valeur(cp["items"]), valeur(cp["with_fix_version"]), cp["with_fix_version_min"]["value"])


class FamilleF2(unittest.TestCase):
    """F2 : la part et le retard joints d'une équipe et d'un trimestre (D5-c) : N items de la part, a avec fix version, les cinq tranches du retard (une
    composition de a). La part suit sa première règle D2, le retard suit a1n, et le retard suit la part par D5-c : la composition de l'ancienne règle de
    la part et de a1n est jugée ici, le témoin « part seule » ne la couvre pas. Cellules jugées : items et avec de la part, sans (dérivé, protégé sous le
    seuil), items et tranches du retard ; les items du retard valent « avec » de la part (X19) : un items du retard masqué alors que « avec » est
    publié est la même quantité et n'est pas un constat."""

    @classmethod
    def setUpClass(cls):
        debut = time.perf_counter()
        bilan = Bilan("F2 part et retard joints")
        noms = ["P.items", "P.avec", "P.sans", "R.items", *[f"R.{b}" for b in S]]
        groupes = defaultdict(list)
        for n in range(1, F2_NMAX + 1):
            for a in range(n + 1):
                lp, img_p = image_part(n, a)
                liees = {fv.VUE_PART: (NOMS_PART, [lp])}
                for s in compositions(a, 5):
                    cr = fv.masquer_vue(fv.VUE_RETARD, NOMS_RETARD, [("A", "q", a, *s)], T, liees)[0]
                    img_r = tuple(valeur(cr[c]) for c in ["items", *S])
                    groupes[img_p + img_r].append((n, a, n - a, a, *s))
                    bilan.mondes += 1
                    bilan.masquees += sum(x is None for x in img_p[:2]) + sum(x is None for x in img_r)
                    bilan.cellules += 8
        for image, mondes in groupes.items():
            publiees = [image[0], image[1], None, *image[3:]]
            complet = image[0] is not None or all(m[0] < F2_NMAX for m in mondes)
            masquees = [i for i in (0, 1, 3, 4, 5, 6, 7, 8) if publiees[i] is None]
            constat = constats(masquees, mondes, noms, pseudo=[2])
            constat = [x for x in constat if not (x.startswith("P.sans") and image[0] is not None and image[1] is not None)]
            constat = [x for x in constat if not (x.startswith("P.sans = ") and int(x.split(" = ")[1]) >= T)]
            constat = [x for x in constat if not (x.startswith("R.items = ") and image[1] is not None)]
            if not constat:
                continue
            if not complet:
                bilan.au_bord += 1
                continue
            bilan.fautif(image, mondes, constat)
        bilan.images = len(groupes)
        bilan.duree = time.perf_counter() - debut
        cls.bilan = bilan
        ecrire(bilan, f"items de la part 1 à {F2_NMAX}, avec fix version de 0 à N, toutes les compositions (entière)")

    def test_aucun_groupe_fautif(self):
        """Un groupe fautif de F2 arrête le travail et revient à l'auteur avant tout code (D19) : la part reste publiée."""
        self.assertEqual(self.bilan.fautifs, 0, f"{self.bilan.ligne()} ; premier : {self.bilan.exemple}")


class TemoinPartSeule(unittest.TestCase):
    """La part seule, témoin à 0 : D2 de la part (premier énoncé) ne fuit pas seule (Q8) ; elle reste publiée."""

    def test_zero_groupe_fautif(self):
        groupes = defaultdict(list)
        for n in range(1, F2_NMAX + 1):
            for a in range(n + 1):
                _, image = image_part(n, a)
                groupes[image].append((n, a, n - a))
        fautifs = []
        for image, mondes in groupes.items():
            publiees = [image[0], image[1], None]
            complet = image[0] is not None or all(m[0] < F2_NMAX for m in mondes)
            masquees = [i for i in (0, 1) if publiees[i] is None]
            constat = constats(masquees, mondes, ["items", "avec", "sans"], pseudo=[2])
            constat = [x for x in constat if not (x.startswith("sans") and image[0] is not None and image[1] is not None)]
            constat = [x for x in constat if not (x.startswith("sans = ") and int(x.split(" = ")[1]) >= T)]
            if constat and complet:
                fautifs.append((image, constat[:3]))
        self.assertEqual(fautifs, [], "la part seule ne doit pas fuir (témoin)")


if __name__ == "__main__":
    unittest.main()
