"""
Audit R-912, C-C3 : un ticket ouvert, absent du dernier export complet et non marqué, n'a pas d'horloge ; `check` le compte.
Base jetable seulement : sauté sans elle.

    bash tools/dbtest.sh flow_retention
"""
import unittest

from aide_flow_retention import AUJOURDHUI
from test_base import AvecBase


class OuvertAbsentNonMarque(AvecBase):
    def test_check_ne_conclut_pas_propre(self):
        self.ticket("PROJ-1")                       # ouvert, absent du dernier export, jamais marqué
        self.ticket("PROJ-2")                       # ouvert, vu par le dernier export
        passage = self.conn.execute(
            "INSERT INTO flow.raw_runs (kind, run_at, queries_searched, all_queries) "
            "VALUES ('export', %s::timestamptz, 1, true) RETURNING id", (f"{AUJOURDHUI}T12:00:00+00",)).fetchone()[0]
        self.conn.execute("INSERT INTO flow.raw_run_sightings (run_id, issue_key) VALUES (%s, 'PROJ-2')", (passage,))
        self.conn.commit()
        code, sortie, erreur = self.lancer_base("check", "--language", "en")
        self.assertEqual(code, 4, sortie + erreur)
        self.assertIn("retention check: 1 items out of rule", sortie)
        self.assertNotIn("PROJ-1", sortie + erreur)


if __name__ == "__main__":
    unittest.main()
