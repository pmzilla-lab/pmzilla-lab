"""Change mothra-slice-2, bloquants de la revue Argus de 1cae7b2a6 : masquage des deux vues de la tranche 2 dans le lecteur (sans base, chiffres inventés).
Remplace : rien. Retrait : avec les vues.
"""
import pathlib
import sys
import unittest

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

NP = "v_team_unplanned_share"
COLS_NP = ["team", "quarter_start", "done", "unplanned", "share_percent", "coverage_percent"]
AGE = "v_team_backlog_age"
COLS_AGE = ["team", "kind", "quarter_start", "items", "age_mean_days", "age_median_days", "items_over_year", "share_percent"]
Q = "2026-07-01"


def masquee(cellule):
    return "masked" in cellule


def non_planifie(equipes, produit_fait, produit_np, seuil=fv.PLANCHER):
    lignes = [(nom, Q, fait, np_, round(100 * np_ / fait, 1), None) for nom, (fait, np_) in equipes.items()]
    lignes.append((None, Q, produit_fait, produit_np, round(100 * produit_np / produit_fait, 1), 90.0))
    return fv.masquer_vue(NP, COLS_NP, lignes, seuil)


class TerminesMasquesAvecLesNonPlanifies(unittest.TestCase):
    def test_done_is_masked_whenever_unplanned_is(self):
        for np_ in (0, 4, 16, 20):                 # nul, sous le plancher, reste sous le plancher, plein
            sortie = non_planifie({"a": (20, np_), "b": (30, 10)}, 50, np_ + 10)
            for i in range(2):
                if masquee(sortie[i]["unplanned"]):
                    self.assertTrue(masquee(sortie[i]["done"]), (np_, i, sortie[i]))
            self.assertTrue(masquee(sortie[0]["unplanned"]), np_)


class ResteSansEquipeAuSeuilReleve(unittest.TestCase):
    def test_a_remainder_under_the_raised_threshold_is_not_readable(self):
        sortie = non_planifie({"a": (50, 20), "b": (50, 20)}, 107, 40, seuil=10)
        self.assertTrue(any(masquee(sortie[i]["done"]) for i in range(3)), sortie)

    def test_a_remainder_of_zero_or_at_the_threshold_changes_nothing(self):
        for total in (100, 110):
            sortie = non_planifie({"a": (50, 20), "b": (50, 20)}, total, 40, seuil=10)
            self.assertFalse(any(masquee(sortie[i]["done"]) for i in range(2)), (total, sortie))


class RemainderEqualToHiddenTeams(unittest.TestCase):
    """Argus review of ba34f1297: ten hidden teams and a remainder of done items equal to ten pin each of them to exactly 1. Invented figures."""

    SINGLES = {f"t{i}": (1, 0 if i < 5 else 1) for i in range(10)}

    def test_every_team_count_is_masked_when_the_remainder_equals_the_number_of_hidden_teams(self):
        for threshold in (fv.PLANCHER, 10):
            out = non_planifie({"big": (20, 10), **self.SINGLES}, 30, 15, seuil=threshold)
            for i, row in enumerate(out[:-1]):
                for column in ("done", "unplanned", "share_percent"):
                    self.assertTrue(masquee(row[column]), (threshold, i, column, row))
            self.assertFalse(masquee(out[-1]["done"]) or masquee(out[-1]["unplanned"]), (threshold, out[-1]))

    def test_a_remainder_one_above_the_number_of_hidden_teams_keeps_the_large_team_shown(self):
        out = non_planifie({"big": (20, 10), **self.SINGLES, "t0": (2, 1)}, 31, 16)
        self.assertFalse(masquee(out[0]["done"]) or masquee(out[0]["unplanned"]), out[0])


BLOCKED = "v_team_blocked_share"
COLS_BLOCKED = ["team", "quarter_start", "blocked_n", "blocked", "share_percent"]


def with_blocked_view(teams, threshold=fv.PLANCHER):
    """teams: {name: (planned, unplanned)}, nothing without a team. The blocked share view holds a row per team with a planned item, its count from 5."""
    rows = [(name, Q, p + u, u, round(100 * u / (p + u), 1), None) for name, (p, u) in teams.items()]
    done, unplanned = sum(p + u for p, u in teams.values()), sum(u for _, u in teams.values())
    rows.append((None, Q, done, unplanned, round(100 * unplanned / done, 1), 90.0))
    blocked = [(name, Q, p if p >= fv.PLANCHER else None, None, None) for name, (p, _) in teams.items() if p]
    return fv.masquer_vue(NP, COLS_NP, rows, threshold, liees={BLOCKED: (COLS_BLOCKED, blocked)})


class LowerBoundsFromTheBlockedShareView(unittest.TestCase):
    """Argus review of 563d82c51, blocker 1: the blocked share view publishes the planned items per team from 5, so 1 is too weak a minimum. Invented figures."""

    FIVE = {name: (0, 1) for name in "BCDEF"}

    def assert_no_team_count(self, out, context):
        for i, row in enumerate(out[:-1]):
            for column in ("done", "unplanned", "share_percent"):
                self.assertTrue(masquee(row[column]), (context, i, column, row))
        self.assertFalse(masquee(out[-1]["done"]) or masquee(out[-1]["unplanned"]), (context, out[-1]))

    def test_the_blocked_share_view_is_read_with_the_unplanned_view(self):
        self.assertIn(BLOCKED, fv.VUES_LIEES.get(NP, ()))

    def test_done_remainder_equal_to_the_readable_minimums(self):
        for threshold in (fv.PLANCHER, 10):
            self.assert_no_team_count(with_blocked_view({"G": (10, 10), "A": (10, 0), **self.FIVE}, threshold), threshold)

    def test_unplanned_remainder_equal_to_the_number_of_teams_with_no_planned_item(self):
        teams = {"G": (10, 10), "A": (4, 0), "B": (4, 0), **{name: (0, 1) for name in "CDEFN"}}
        self.assert_no_team_count(with_blocked_view(teams), "unplanned minimum")

    def test_one_item_above_the_minimums_keeps_the_large_team_shown(self):
        teams = {"G": (10, 10), "A": (4, 0), "B": (4, 0), "C": (0, 2), **{name: (0, 1) for name in "DEFN"}}
        out = with_blocked_view(teams)
        self.assertFalse(masquee(out[0]["done"]) or masquee(out[0]["unplanned"]), (teams, out[0]))

    def test_published_rows_at_a_raised_threshold_are_read_with_the_blocked_share_view(self):
        rows = [("G", Q, 20, 10, 50.0, None), *[(name, Q, None, None, None, None) for name in "ABCDEFN"], (None, Q, 36, 16, 44.4, 90.0)]
        blocked = [("G", Q, 10, None, None), ("A", Q, 10, None, None)]
        out = fv.masquer_vue(NP, COLS_NP, rows, 6, liees={BLOCKED: (COLS_BLOCKED, blocked)})
        self.assert_no_team_count(out, "published rows")

    def test_raised_threshold_without_the_blocked_share_view_masks_every_team(self):
        teams = {"G": (30, 20), "H": (15, 15), "A": (22, 8), "B": (22, 8)}
        shown = with_blocked_view(teams, 10)
        self.assertFalse(masquee(shown[0]["done"]) or masquee(shown[1]["done"]), shown)
        out = non_planifie({name: (p + u, u) for name, (p, u) in teams.items()}, 140, 51, seuil=10)
        for i, row in enumerate(out[:-1]):
            self.assertTrue(masquee(row["done"]) and masquee(row["unplanned"]), (i, row))


class AgesMasquesAvecLaPart(unittest.TestCase):
    def test_mean_and_median_are_masked_when_the_share_is(self):
        for dessus in (0, 3, 27, 30):
            ligne = ("a", "backlog", Q, 30, 200.0, 190.0, dessus, round(100 * dessus / 30, 1))
            sortie = fv.masquer_vue(AGE, COLS_AGE, [ligne], fv.PLANCHER)[0]
            for colonne in ("share_percent", "age_mean_days", "age_median_days"):
                self.assertTrue(masquee(sortie[colonne]), (dessus, colonne, sortie))

    def test_mean_and_median_are_shown_with_the_share(self):
        sortie = fv.masquer_vue(AGE, COLS_AGE, [("a", "backlog", Q, 30, 200.0, 190.0, 12, 40.0)], fv.PLANCHER)[0]
        for colonne in ("share_percent", "age_mean_days", "age_median_days"):
            self.assertFalse(masquee(sortie[colonne]), colonne)


if __name__ == "__main__":
    unittest.main()
