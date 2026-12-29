"""The demo loaded together with the witness dataset, as the end-to-end run does (tranche1.supplement_avec_demo; change mothra-public-demo-rebondine, R-835): the
product-level figures that bar a confirmed sheet stay on the right side of the product defaults. A recount of the tickets, written apart from the views, on
several load days. Invented data, no database.

    bash tests/run_all.sh mothra_donnees

Replaces: nothing. Removal: with the demo profile.
"""
import unittest

from test_demo_rebondine import CLOSED, INSTANTS, bounds
import jeu_synthetique as base  # noqa: E402
import tranche1  # noqa: E402

COVERAGE_MIN = 80           # defects_team_coverage_min of the demo seed (mothra/outils/graine.ts)
ATTACHMENT_POINTS = 10      # attachment_threshold_points of the demo seed


def combined(now):
    return base.construire(now) + tranche1.supplement_avec_demo(now)[0]


def with_team_and_total(tickets, now, k, type_):
    start, end = bounds(now, k)
    done = [t for t in tickets if t["type"] == type_ and t["resolu"] and start <= t["resolu"] < end]
    return sum(1 for t in done if t["equipe"]), len(done)


class CombinedDataset(unittest.TestCase):
    def test_the_defect_coverage_reaches_the_threshold_in_each_closed_quarter(self):
        for now in INSTANTS:
            tickets = combined(now)
            for k in CLOSED:
                with self.subTest(now=now.date(), k=k):
                    carried, total = with_team_and_total(tickets, now, k, base.TYPE_DEFAUT)
                    self.assertGreaterEqual(100 * carried, COVERAGE_MIN * total, (carried, total))

    def test_the_share_of_tasks_without_a_team_raises_no_attachment_signal(self):
        for now in INSTANTS:
            with self.subTest(now=now.date()):
                tickets, shares = combined(now), []
                for k in CLOSED:
                    carried, total = with_team_and_total(tickets, now, k, "Task")
                    shares.append(100 * (total - carried) / total)
                self.assertLessEqual(abs(shares[2] - (shares[0] + shares[1]) / 2), ATTACHMENT_POINTS, shares)


if __name__ == "__main__":
    unittest.main()
