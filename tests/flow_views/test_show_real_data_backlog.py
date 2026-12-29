"""
`tools/flow_views.py show` on real data (author's decision of 23/12, change backlog-age-close): v_team_backlog_age and v_team_open_age are refused when the targeted
database is not the marked throwaway one. Throwaway and demo databases are unchanged: v_team_backlog_age is shown, v_team_open_age stays refused as before
(R-20261222-147). No general refusal: v_team_backlog_age joins no refusal list. The application does not change.

    bash tests/run_all.sh flow_views

Fake connection and synthetic rows: no database. Written before the code (red: the real-data case shows the rows of v_team_backlog_age today).
Hypothesis: real data = not the marked throwaway database (the rule of tools/db.py); the exit code of the refusal is not fixed, only that it is not zero.
"""
import unittest

from test_measure_mode import PASSWORD_VARIABLE, fv, run

CLOSED_ON_REAL = ("v_team_backlog_age", "v_team_open_age")
STANDARD_PORT = {"DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432", PASSWORD_VARIABLE: "synthetic"}
NOT_THROWAWAY = (("mark absent", "absent", None), ("mark unreadable", "unreadable", None), ("standard port", "present", STANDARD_PORT))


class ShowOnRealData(unittest.TestCase):
    def test_both_views_are_refused_outside_the_throwaway_database(self):
        for view in CLOSED_ON_REAL:
            for name, mark, env in NOT_THROWAWAY:
                with self.subTest(view=view, case=name):
                    code, out, err, _ = run(["show", view], mark, env)
                    self.assertNotEqual(code, 0, out)
                    self.assertEqual(out, "")
                    self.assertIn(view, err)

    def test_the_throwaway_database_is_unchanged(self):
        code, out, err, reader = run(["show", "v_team_backlog_age"], "present")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.strip())
        reader.assert_called()
        code, out, _, _ = run(["show", "v_team_open_age"], "present")
        self.assertEqual((code, out), (fv.CODE_MASQUAGE_NON_GARANTI, ""))

    def test_no_general_refusal(self):
        self.assertNotIn("v_team_backlog_age", fv.VUES_MASQUAGE_NON_GARANTI)


if __name__ == "__main__":
    unittest.main()
