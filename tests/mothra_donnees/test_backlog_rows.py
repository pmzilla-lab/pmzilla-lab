"""
Tests of the witness dataset for the backlog view (R-1117): each row of flow.v_team_backlog_age keeps an item before the commitment point.

No database: the rows of the view (team, kind, closed quarter) are recounted from the tickets, at several instants of every day of two years.

    bash tests/run_all.sh mothra_donnees
"""
from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jeu_synthetique as dataset  # noqa: E402
import tranche1  # noqa: E402

FIRST_DAY = datetime(2026, 1, 1, tzinfo=timezone.utc)
INSTANTS = [FIRST_DAY + timedelta(days=day, hours=hour, minutes=1) for day in range(731) for hour in (0, 12, 23)]


def backlog_rows(now: datetime) -> dict[tuple, list[str]]:
    """The statuses of the items open at the end of each of the last three closed quarters, by row of the view (the dataset has no transition: the status is the current one)."""
    rows = defaultdict(list)
    tickets = [t for t in dataset.construire(now) if t["equipe"]]
    for quarter in range(3):
        end = tranche1.debut_trimestre(now, quarter)
        for t in tickets:
            if t["cree"] < end and (t["resolu"] is None or t["resolu"] >= end):
                rows[(t["equipe"], "portfolio" if t["type"] == "Epic" else "backlog", quarter)].append(t["statut"])
    return rows


class BacklogRows(unittest.TestCase):
    def test_each_row_keeps_an_item_before_the_commitment_point(self):
        kinds = set()
        for now in INSTANTS:
            for row, statuses in backlog_rows(now).items():
                kinds.add(row[1])
                self.assertIn("To Do", statuses, (now.isoformat(), row))
        self.assertEqual(kinds, {"backlog", "portfolio"})      # both kinds are read: the test is not empty


if __name__ == "__main__":
    unittest.main()
