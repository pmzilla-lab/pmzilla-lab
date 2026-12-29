"""
Oracle des deux vues de la tranche 2 (change mothra-slice-2, tâches 26.1 et 65.1 ; bloquant de la revue Argus de 1cae7b2a6). Pur, sans base : des mondes de comptes bruts sont
passés à `masquer_vue` et groupés par IMAGE publiée (ce que l'attaquant lit) ; une cellule masquée qui n'a qu'une valeur dans son groupe est un monde découvert.

    bash tests/run_all.sh oracle_masquage          (jamais `discover -p`)

Familles : (1) deux équipes, terminés planifiés et non planifiés, chacun de 0 à 9 sans trou, sans reste sans équipe, lues avec v_team_blocked_share (mêmes stories et tâches terminées) ;
(2) une ligne de v_team_backlog_age, éléments de 1 à 24, plus d'un an de 0 aux éléments, âges du côté où est la part ;
(3) une grande équipe et dix petites (1 ou 2 terminés), sans reste sans équipe ;
(4) les contre-exemples croisés avec v_team_blocked_share ; (5) trois équipes dont une sans planifié, avec un terme sans équipe.
Chiffres inventés. Remplace : rien. Retrait : avec les vues.
"""
import itertools
import sys
import unittest
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

T = fv.PLANCHER
Q = "2026-07-01"
NP, BLOQUE, AGE = "v_team_unplanned_share", "v_team_blocked_share", "v_team_backlog_age"
COLS_NP = ["team", "quarter_start", "done", "unplanned", "share_percent", "coverage_percent"]
COLS_BLOQUE = ["team", "quarter_start", "blocked_n", "blocked", "share_percent"]
COLS_AGE = ["team", "kind", "quarter_start", "items", "age_mean_days", "age_median_days", "items_over_year", "share_percent"]
VALEURS = tuple(range(10))     # toutes les valeurs : des trous dans la plage font paraître découverte une cellule que l'attaquant ne peut pas fixer


def lu(cellule):
    return None if "masked" in cellule else cellule["value"]


def part(p, t):
    return round(100 * p / t, 1) if t else None


def image_non_planifie(monde):
    """monde : ((planifiés, non planifiés) de a, de b)."""
    equipes = [(nom, p + u, p, u) for nom, (p, u) in zip("ab", monde)]
    fait, nonp = sum(e[1] for e in equipes), sum(e[3] for e in equipes)
    lignes = [(nom, Q, n, u, part(u, n), None) for nom, n, _, u in equipes] + [(None, Q, fait, nonp, part(nonp, fait), 90.0)]
    np_ = fv.masquer_vue(NP, COLS_NP, lignes, T)
    bloque = fv.masquer_vue(BLOQUE, COLS_BLOQUE, [(nom, Q, p, 0, 0.0) for nom, _, p, _ in equipes], T)
    image = tuple(lu(c[k]) for c in np_ for k in ("done", "unplanned", "share_percent")) + tuple(lu(c["blocked_n"]) for c in bloque)
    caches = tuple("masked" in np_[i]["unplanned"] for i in range(2))
    return image, caches


class NonPlanifie(unittest.TestCase):
    def test_no_hidden_unplanned_count_is_pinned(self):
        equipe = [(p, u) for p, u in itertools.product(VALEURS, repeat=2) if p + u]
        groupes, caches = defaultdict(list), {}
        for monde in itertools.product(equipe, repeat=2):
            image, c = image_non_planifie(monde)
            groupes[image].append(monde)
            caches[image] = c
        # un groupe dont un monde de l'équipe touche le bord de la plage n'est pas jugé (la plage est tronquée)
        fautifs = [(image, mondes[:2], i) for image, mondes in groupes.items() for i in (0, 1)
                   if caches[image][i] and max(VALEURS) not in {x for m in mondes for x in m[i]} and len({m[i][1] for m in mondes}) < 2]
        sys.stderr.write(f"oracle {NP} : images={len(groupes)} cellules découvertes={len(fautifs)}\n")
        self.assertEqual(fautifs[:3], [], f"{len(fautifs)} cellules découvertes")


# Family (3), Argus review of ba34f1297: one large team (10 planned, 10 unplanned) and ten small ones of 1 or 2 done items, nothing without a team.
# Teams are interchangeable: worlds are multisets and the image is order-free. A hidden done count of 2 may be a truncation of the range; a hidden
# done count of 1 in every world of an image is the lower bound of a published row, so it is a disclosure.
SMALL = ((1, 0), (0, 1), (2, 0), (1, 1), (0, 2))     # (planned, unplanned)


def image_small_teams(world):
    teams = [("big", 10, 10)] + [(f"t{i}", p, u) for i, (p, u) in enumerate(world)]
    done, unplanned = sum(p + u for _, p, u in teams), sum(u for _, _, u in teams)
    rows = [(name, Q, p + u, u, part(u, p + u), None) for name, p, u in teams] + [(None, Q, done, unplanned, part(unplanned, done), 90.0)]
    out = fv.masquer_vue(NP, COLS_NP, rows, T)
    blocked = fv.masquer_vue(BLOQUE, COLS_BLOQUE, [(name, Q, p, 0, 0.0) for name, p, _ in teams], T)
    cells = [(lu(c["done"]), lu(c["unplanned"]), lu(c["share_percent"]), lu(b["blocked_n"])) for c, b in zip(out, blocked)]
    image = tuple(sorted(map(repr, cells))) + (lu(out[-1]["done"]), lu(out[-1]["unplanned"]))
    hidden = [p + u for (_, p, u), c in zip(teams, out) if "masked" in c["done"]]
    return image, hidden


class TenHiddenTeams(unittest.TestCase):
    def test_no_hidden_done_count_of_ten_small_teams_is_pinned_to_one(self):
        groups = defaultdict(set)
        largest = 0
        for world in itertools.combinations_with_replacement(SMALL, 10):
            image, hidden = image_small_teams(world)
            largest = max(largest, len(hidden))
            groups[image].update(hidden)
        disclosed = [image for image, values in groups.items() if values == {1}]
        sys.stderr.write(f"oracle {NP}, ten small teams: images={len(groups)} disclosures={len(disclosed)}\n")
        self.assertGreaterEqual(largest, 10)
        self.assertEqual(disclosed[:1], [], f"{len(disclosed)} disclosures")


# Family (4), Argus review of 563d82c51: the blocked share view gives the planned items of a team from 5 and no row to a team with none. Teams keep their
# identity. For each counter-example the worlds with the same publication are enumerated: every team but the large one must keep at least two possible
# unplanned counts. Publication of 0060: when every team cell of the quarter is hidden, no team row is published (model of the view, held by the database tests).
def publication(world):
    """world: {team: (planned, unplanned)}, nothing without a team. A team with no done item has no row."""
    teams = [(name, p, u) for name, (p, u) in world.items() if p + u]
    done, unplanned = sum(p + u for _, p, u in teams), sum(u for _, _, u in teams)
    rows = [(name, Q, p + u, u, part(u, p + u), None) for name, p, u in teams] + [(None, Q, done, unplanned, part(unplanned, done), 90.0)]
    blocked_rows = [(name, Q, p if p >= T else None, None, None) for name, p, _ in teams if p]
    out = fv.masquer_vue(NP, COLS_NP, rows, T, liees={BLOQUE: (COLS_BLOQUE, blocked_rows)})
    cells = tuple((name, lu(c["done"]), lu(c["unplanned"]), lu(c["share_percent"])) for (name, _, _), c in zip(teams, out))
    if all(c[1] is None and c[2] is None for c in cells):
        cells = ()
    return cells, tuple((r[0], r[2]) for r in blocked_rows), lu(out[-1]["done"]), lu(out[-1]["unplanned"])


def pinned_teams(target):
    """Teams other than G whose unplanned count is the same in every world that reads like the target."""
    image = publication(target)
    blocked, done, unplanned = dict(image[1]), image[2], image[3]
    options = []
    for name, (p, u) in target.items():
        planned = (0,) if name not in blocked else (range(1, T) if blocked[name] is None else (blocked[name],))
        options.append([(q, v) for q in planned for v in (range(15) if name == "G" else range(3))])
    seen = {name: set() for name in target if name != "G"}
    open_teams = set(seen)
    for values in itertools.product(*options):
        if done is not None and sum(p + u for p, u in values) != done:
            continue
        if unplanned is not None and sum(u for _, u in values) != unplanned:
            continue
        world = dict(zip(target, values))
        if all(world[name][1] in seen[name] for name in open_teams) or publication(world) != image:
            continue
        for name in seen:
            seen[name].add(world[name][1])
        open_teams = {name for name in open_teams if len(seen[name]) < 2}
        if not open_teams:
            break
    return sorted(open_teams)


class BlockedShareCrossing(unittest.TestCase):
    def check(self, small):
        self.assertEqual(pinned_teams({"G": (10, 10), **small}), [])

    def test_done_minimums_read_in_the_blocked_share_view_pin_nothing(self):
        self.check({"A": (10, 0), **{name: (0, 1) for name in "BCDEF"}})

    def test_teams_with_no_row_in_the_blocked_share_view_are_not_pinned_to_one(self):
        self.check({"A": (4, 0), "B": (4, 0), **{name: (0, 1) for name in "CDEFN"}})


# Family (5), Argus review of 77d47e991: three teams, one with no planned item, and a term without a team. The zero of that team reads in the blocked share
# view (no row), so it is not one of the two hidden terms of the planned relation. Every world of the range is played; a hidden planned or unplanned count
# of a team must keep at least two values among the worlds with the same publication. Publication of 0060 as above (no team row when all cells are hidden).
def publication_with_no_team(world):
    """world: ((planned, unplanned) of G, B, C, then of the items without a team). Returns the image and the hidden team counts."""
    *teams, without = world
    teams = [(name, p, u) for name, (p, u) in zip("GBC", teams) if p + u]
    done = sum(p + u for _, p, u in teams) + sum(without)
    unplanned = sum(u for _, _, u in teams) + without[1]
    rows = [(name, Q, p + u, u, part(u, p + u), None) for name, p, u in teams] + [(None, Q, done, unplanned, part(unplanned, done), 90.0)]
    blocked_rows = [(name, Q, p if p >= T else None, None, None) for name, p, _ in teams if p]
    out = fv.masquer_vue(NP, COLS_NP, rows, T, liees={BLOQUE: (COLS_BLOQUE, blocked_rows)})
    cells = tuple((name, lu(c["done"]), lu(c["unplanned"]), lu(c["share_percent"])) for (name, _, _), c in zip(teams, out))
    if all(c[1] is None and c[2] is None for c in cells):
        cells = ()
    image = cells, tuple((r[0], r[2]) for r in blocked_rows), lu(out[-1]["done"]), lu(out[-1]["unplanned"])
    hidden = {}
    for name, (p, u) in zip("GBC", world):
        cell = next((c for c in cells if c[0] == name), None)
        if cell is None or cell[2] is None:
            hidden[(name, "unplanned")] = u
            if cell is None or cell[1] is None:
                hidden[(name, "planned")] = p
    return image, hidden


class TeamWithNoPlannedItem(unittest.TestCase):
    def test_no_hidden_team_count_is_pinned_with_items_without_a_team(self):
        counts = tuple(itertools.product(range(8), range(6)))     # (planned, unplanned)
        worlds = itertools.product(((5, 5),), tuple((0, u) for u in range(6)), counts, counts)
        groups = defaultdict(list)
        for world in worlds:
            image, hidden = publication_with_no_team(world)
            groups[image].append((world, hidden))
        # Only the images with team rows: without them the view says nothing per team. A count whose values touch the top of a range is not judged.
        tops = {"planned": 7, "unplanned": 5}
        pinned = []
        for image, members in groups.items():
            if not image[0]:
                continue
            for key in members[0][1]:
                values = {hidden.get(key) for _, hidden in members}
                if len(values) == 1 and None not in values and 0 < next(iter(values)) < tops[key[1]]:
                    pinned.append((key, next(iter(values)), members[0][0]))
        sys.stderr.write(f"oracle {NP}, team with no planned item: images={len(groups)} pinned={len(pinned)}\n")
        self.assertEqual(pinned[:3], [], f"{len(pinned)} pinned team counts")


def image_age(n, v):
    ages = (500.0, 480.0) if 2 * v > n else (100.0, 90.0)          # la médiane et la moyenne disent de quel côté d'un an est la part
    sortie = fv.masquer_vue(AGE, COLS_AGE, [("a", "backlog", Q, n, *ages, v, part(v, n))], T)[0]
    return tuple(lu(sortie[k]) for k in ("items", "age_mean_days", "age_median_days", "items_over_year", "share_percent"))


class Age(unittest.TestCase):
    def test_zero_full_and_under_the_floor_read_alike(self):
        for n in range(1, 25):
            caches = {v for v in range(n + 1) if v < T or n - v < T}
            images = {image_age(n, v) for v in caches}
            self.assertEqual(len(images), 1, (n, images))


if __name__ == "__main__":
    unittest.main()
