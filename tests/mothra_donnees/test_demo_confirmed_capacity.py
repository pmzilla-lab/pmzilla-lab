"""Capacity of the confirmed teams over every quarter their verdict reads (change mothra-public-demo-rebondine, tasks 2.1, 3.1 and 3.2, R-835): since R-1109,
waiting and stability read the ready queue at the end of each of the three closed quarters and keep the highest, the backlog at the last one only. A recount of
the tickets, written apart from the views, on several load days. Invented data, no database.

    bash tests/run_all.sh mothra_donnees

Replaces: nothing. Removal: with the demo profile.
"""
import unittest

from test_demo_rebondine import CATALOGUE, CLOSED, IDENTITY, NOTIFICATIONS, Rebondine, bounds, finished, ready_queue

WEEKS_MAX = 4   # the product default of capacity_ready_weeks_max (mothra/server/src/fiches/seuils-defaut.ts)
QUARTERS_READ = {CATALOGUE: CLOSED, IDENTITY: CLOSED, NOTIFICATIONS: (0,)}


class ConfirmedCapacity(Rebondine):
    def test_the_ready_queue_is_measured_and_under_the_threshold_at_each_quarter_end_the_verdict_reads(self):
        def assertion(tickets, teams, now):
            for rank, quarters in QUARTERS_READ.items():
                for k in quarters:
                    start, end = bounds(now, k)
                    ready = len(ready_queue(tickets, teams[rank], end))
                    done = len(finished(tickets, teams[rank], now, k))
                    # an empty queue has no row in the view: the explanation would read "no data", not ruled out
                    self.assertGreater(ready, 0, (rank, k))
                    self.assertLess(ready * (end - start).days / 7 / done, WEEKS_MAX, (rank, k, ready, done))
        self.check(assertion)


if __name__ == "__main__":
    unittest.main()
