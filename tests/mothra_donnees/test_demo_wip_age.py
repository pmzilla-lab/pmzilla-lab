"""Demo data of the WIP-age conviction (task 9.4 of mothra-conviction-wip-age ; design "Demo" ; the B row of the demo dataset). Written before the data.

    bash tests/run_all.sh mothra_donnees

A recount of the demo tickets by the definitions of D3, written apart from the views : month ends of the last 12 complete months, start = first transition into a committed
status of the synthetic referential, medians visible from 10 items (without the atypical items : 10 items left, reference from 20 finished items of the pooled year),
dormant = created and unchanged for at least the dormancy days of the flow report, start unknown = H-18. Invented data, no database.
Replaces : nothing. Removal : with the views.
"""
import re
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER))
sys.path.insert(0, str(FOLDER.parents[1] / "tools"))
import jeu_synthetique as base  # noqa: E402
import referentiel_synthetique as referentiel  # noqa: E402
from test_demo import demo  # noqa: E402

INSTANTS = (datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc), datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc))
DORMANT_DAYS = int(re.search(r"(?m)^SEUIL_DORMANT_JOURS\s*=\s*(\d+)", (FOLDER.parents[1] / "tools" / "flux_jira.py").read_text(encoding="utf-8")).group(1))
MEDIAN_FLOOR, P85_POPULATION, START_COVERAGE_MIN = 10, 20, 0.80


def committed_statuses() -> set:
    names = {"statuts": {status: category for _, _, category, status, _ in base.GROUPES}, "type_defaut": base.TYPE_DEFAUT, "statut_pret": referentiel.STATUT_PRET}
    return {s.statut for s in referentiel.definitions(names)[0] if s.engage}


def todo_statuses() -> set:
    names = {"statuts": {status: category for _, _, category, status, _ in base.GROUPES}, "type_defaut": base.TYPE_DEFAUT, "statut_pret": referentiel.STATUT_PRET}
    return {s.statut for s in referentiel.definitions(names)[0] if s.segment == "todo"}


IN_PROGRESS_CATEGORIES = set(re.findall(r'"([^"]+)"', re.search(r"(?m)^CATEGORIES_EN_COURS\s*=\s*\{([^}]*)\}", (FOLDER.parents[1] / "tools" / "flux_jira.py").read_text(encoding="utf-8")).group(1)))


def in_todo_at(ticket, end, todo) -> bool:
    """The state held at the end of the day `end` is a to-do state (D3, H-20)."""
    before = sorted((instant, to) for instant, _, to in ticket["transitions"] if instant.date() <= end)
    return bool(before) and before[-1][1] in todo


def month_ends(now) -> list:
    ends, first = [], date(now.year, now.month, 1)
    for _ in range(12):
        ends.append(first - timedelta(days=1))
        first = ends[-1].replace(day=1)
    return ends[::-1]


def start_of(ticket, committed):
    return min((instant for instant, _, to in ticket["transitions"] if to in committed), default=None)


def p85(values) -> float:
    ordered = sorted(values)
    position = 0.85 * (len(ordered) - 1)
    low = int(position)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (position - low)


def recount(tickets, now) -> list:
    """One dict per month end, oldest first."""
    committed, todo, ends = committed_statuses(), todo_statuses(), month_ends(now)
    items = [(t, start_of(t, committed)) for t in tickets if t["type"] != base.TYPE_DEFAUT]
    cycles = [(t["resolu"].date() - s.date()).days for t, s in items
              if s and t["resolu"] and s <= t["resolu"] and ends[0].replace(day=1) <= t["resolu"].date() <= ends[-1]]
    reference = p85(cycles) if len(cycles) >= P85_POPULATION else None
    rows = []
    for end in ends:
        open_then = [(t, s) for t, s in items if t["resolu"] is None or t["resolu"].date() > end]
        wip = [(t, s) for t, s in open_then if s and s.date() <= end and not in_todo_at(t, end, todo)]
        atypical = [1 for _, s in wip if reference is not None and (end - s.date()).days > reference]
        limit = end - timedelta(days=DORMANT_DAYS)
        dormant = [1 for t, _ in wip if t["cree"].date() <= limit and not any(limit < i.date() <= end for i, _, _ in t["transitions"])]
        unknown = [1 for t, s in open_then if t["resolu"] is None and t["cree"].date() <= end and t["categorie"].strip().lower() in IN_PROGRESS_CATEGORIES and s is None]
        rows.append({"wip": len(wip), "atypical": len(atypical), "dormant": len(dormant), "unknown": len(unknown), "reference": reference,
                     "median_shown": len(wip) >= MEDIAN_FLOOR,
                     "without_shown": reference is not None and len(wip) - len(atypical) >= MEDIAN_FLOOR})
    return rows


class DemoWipAge(unittest.TestCase):
    def check(self, assertion):
        for now in INSTANTS:
            with self.subTest(now=now.date()):
                assertion(recount(demo().construire(now), now))

    def test_at_least_eight_month_ends_are_visible_in_both_median_series(self):
        self.check(lambda rows: self.assertGreaterEqual(sum(r["median_shown"] and r["without_shown"] for r in rows), 8))

    def test_at_least_one_month_end_has_a_masked_median(self):
        self.check(lambda rows: self.assertTrue(any(not r["median_shown"] for r in rows)))

    def test_the_finished_population_gives_the_reference(self):
        self.check(lambda rows: self.assertIsNotNone(rows[-1]["reference"]))

    def test_there_are_atypical_and_dormant_items(self):
        self.check(lambda rows: self.assertTrue(rows[-1]["atypical"] > 0 and rows[-1]["dormant"] > 0, rows[-1]))

    def test_the_last_month_end_has_five_start_unknown_items_and_a_sufficient_start_coverage(self):
        def assertion(rows):
            last = rows[-1]
            self.assertGreaterEqual(last["unknown"], 5, last)
            self.assertGreaterEqual(last["wip"], 5, last)
            self.assertGreaterEqual(last["wip"] / (last["wip"] + last["unknown"]), START_COVERAGE_MIN, last)
        self.check(assertion)


if __name__ == "__main__":
    unittest.main()
