"""Demo data of the WIP-cycle-time conviction (task 6.1 of mothra-conviction-wip-cycle-time; design "Demo data"; scenario "Demo walk of the WIP-cycle-time
conviction"). Written before the data.

    bash tests/run_all.sh mothra_donnees

A recount of the demo tickets by the definitions of C (those of test_demo_wip_age, never a second one), written apart from the views: for each month end Ek after the first,
W is the work in progress at E(k-1), T the median cycle time of the items finished after E(k-1) and on or before Ek, given from 10 items (design D3, D8). Default thresholds
of design D5: at least 8 visible pairs here, spread of W at least 20 %, rho at most 0.1 (no rising association, so that the sheet reads contradicted:
mothra-public-demo-rebondine, design D5, task 1.5).
Invented data, no database. Replaces: nothing. Removal: with the views.
"""
import statistics
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_demo import demo  # noqa: E402
from test_demo_wip_age import INSTANTS, base, committed_statuses, month_ends, recount, start_of  # noqa: E402

MEDIAN_FLOOR, VISIBLE_PAIRS_MIN, SPREAD_MIN, RANK_NULL_MAX = 10, 8, 0.20, 0.1


def finished_by_month(tickets, now) -> list:
    """For each month end after the first, the cycle times in days of the items finished in its month with a known start."""
    ends, committed = month_ends(now), committed_statuses()
    items = [(t, start_of(t, committed)) for t in tickets if t["type"] != base.TYPE_DEFAUT]
    return [[(t["resolu"].date() - s.date()).days for t, s in items
             if s and t["resolu"] and s <= t["resolu"] and before < t["resolu"].date() <= end]
            for before, end in zip(ends, ends[1:])]


def pairs(tickets, now) -> list:
    """(W, T or None) per pair, oldest first."""
    levels = [row["wip"] for row in recount(tickets, now)]
    return [(w, statistics.median(c) if len(c) >= MEDIAN_FLOOR else None) for w, c in zip(levels, finished_by_month(tickets, now))]


def ranks(values) -> list:
    ordered = sorted(values)
    return [ordered.index(v) + (ordered.count(v) + 1) / 2 for v in values]


def rho(visible) -> float:
    w, t = ranks([w for w, _ in visible]), ranks([t for _, t in visible])
    if len(set(w)) < 2 or len(set(t)) < 2:
        return 0.0
    return statistics.correlation(w, t)


class DemoWipCycleTime(unittest.TestCase):
    def check(self, assertion):
        # both instants, and one day in the first and the last third of a month: the demo is loaded on any day
        for now in (*INSTANTS, INSTANTS[0] + timedelta(days=25), INSTANTS[1] + timedelta(days=40)):
            with self.subTest(now=now.date()):
                assertion(demo().construire(now), now)

    def test_at_least_eight_pairs_are_visible(self):
        def assertion(tickets, now):
            found = pairs(tickets, now)
            self.assertGreaterEqual(sum(t is not None for _, t in found), VISIBLE_PAIRS_MIN, found)
        self.check(assertion)

    def test_one_month_of_five_to_nine_finished_items_leaves_a_pair_without_a_value(self):
        def assertion(tickets, now):
            counts = [len(c) for c in finished_by_month(tickets, now)]
            self.assertTrue(any(5 <= n < MEDIAN_FLOOR for n in counts), counts)
        self.check(assertion)

    def test_the_visible_pairs_show_a_spread_and_no_rising_association(self):
        def assertion(tickets, now):
            visible = [(w, t) for w, t in pairs(tickets, now) if t is not None]
            self.assertGreaterEqual(len(visible), VISIBLE_PAIRS_MIN, visible)
            levels = [w for w, _ in visible]
            self.assertGreaterEqual((max(levels) - min(levels)) / statistics.median(levels), SPREAD_MIN, visible)
            self.assertLessEqual(rho(visible), RANK_NULL_MAX, visible)
        self.check(assertion)


if __name__ == "__main__":
    unittest.main()
