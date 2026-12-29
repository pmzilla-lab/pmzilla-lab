"""
Planner tests of the gesture simulation on the throwaway test database (copy of PhaseBase, design D7 point 6).
Placed in tests/db/ so that the database coverage list already covers it. Run by the db suite.
"""
import os
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import simulation_geste  # noqa: E402


class PhaseBase(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(RACINE / "tests" / "db"))
        try:
            import garde_base_jetable
            import db
        except Exception:
            self.skipTest("base jetable absente (lancer bash tools/dbtest.sh)")
        if not garde_base_jetable.base_jetable_disponible():
            self.skipTest("base jetable absente (lancer bash tools/dbtest.sh)")
        self.conn = db.connect(os.environ.get(db.VARIABLE_URL) or db.url_par_defaut(), password=os.environ.get(db.VARIABLE_MOT_DE_PASSE), autocommit=True)
        self.addCleanup(self.conn.close)

    def executeur(self, entree):
        try:
            self.conn.execute(entree)
        except Exception as e:   # psql dirait « ERROR:  <message> » ; seule la forme du message compte ici
            return 3, "ERROR:  " + str(e).strip().splitlines()[0]
        return 0, ""

    def test_requete_de_catalogue_mal_typee_refusee_avec_sa_ligne_error(self):
        res = simulation_geste.planifier("SELECT rolname + 1 FROM pg_roles", self.executeur)
        self.assertIsNotNone(res)
        self.assertIn("ERROR", res)
        self.assertIn("operator does not exist", res)

    def test_la_meme_requete_avec_des_casts_text_est_planifiee(self):
        self.assertIsNone(simulation_geste.planifier("SELECT rolname::text || 1::text FROM pg_roles", self.executeur))


if __name__ == "__main__":
    unittest.main()
