"""
`tools/flow_views.py show` on real data (author's decision of 26/12, point 2 of the answers to the morning report): v_team_unplanned_share and v_unplanned_share are
refused when the targeted database is not the marked throwaway one, with the same refusal as v_team_backlog_age (same exit code, same sentence). Throwaway and demo
databases are unchanged: both views are shown. No general refusal: neither view joins the refusal list. The application does not change.

    bash tests/run_all.sh flow_views

Fake connection and synthetic rows: no database. Written before the code (red: the real-data cases show the rows of both views today).
"""
import contextlib
import io
import os
import unittest
from unittest import mock

from test_measure_mode import ENV, PASSWORD_VARIABLE, VARIABLES, database, fv, rows, run
from flow_views_messages import CATALOGS  # tools/ is on sys.path once test_measure_mode is imported

CLOSED_ON_REAL = ("v_team_unplanned_share", "v_unplanned_share")
STANDARD_PORT = {"DBTEST_PORT": "5432", "PMZILLA_LAB_DB_PORT": "5432", PASSWORD_VARIABLE: "synthetic"}
NOT_THROWAWAY = (("mark absent", "absent", None), ("mark unreadable", "unreadable", None), ("standard port", "present", STANDARD_PORT))


class ShowUnplannedOnRealData(unittest.TestCase):
    def assert_refused_like_backlog_age(self, argv, view, mark, env):
        code, out, err, reader = run(argv, mark, env)
        self.assertEqual((code, out), (fv.CODE_CLES_HORS_BASE_DE_TEST, ""))
        self.assertIn(CATALOGS["en"]["show_refused_on_real_data"].format(view=view), err.splitlines())
        reader.assert_not_called()

    def test_both_views_are_refused_outside_the_throwaway_database(self):
        for view in CLOSED_ON_REAL:
            for name, mark, env in NOT_THROWAWAY:
                with self.subTest(view=view, case=name):
                    self.assert_refused_like_backlog_age(["show", view], view, mark, env)

    def test_a_raised_threshold_does_not_open_them(self):
        for view in CLOSED_ON_REAL:
            with self.subTest(view=view):
                self.assert_refused_like_backlog_age(["show", view, "--min-cell", "10"], view, "absent", None)

    def test_the_throwaway_database_is_unchanged(self):
        for view in CLOSED_ON_REAL:
            with self.subTest(view=view):
                code, out, err, reader = run(["show", view], "present")
                self.assertEqual((code, err), (0, ""))
                self.assertTrue(out.strip())
                reader.assert_called()

    def test_refusal_in_french_without_a_language_option(self):
        out, err = io.StringIO(), io.StringIO()
        clean = {k: v for k, v in os.environ.items() if k not in VARIABLES and not k.startswith(fv.db.VARIABLE_MOT_DE_PASSE)}
        clean.update(ENV)
        reader = mock.Mock(side_effect=rows)
        with mock.patch.dict(os.environ, clean, clear=True), mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), \
                mock.patch.object(fv.db, "connect", database("absent")), mock.patch.object(fv, "lire", reader), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fv.main(["show", "v_unplanned_share"])
        self.assertEqual((code, out.getvalue()), (fv.CODE_CLES_HORS_BASE_DE_TEST, ""))
        self.assertIn("flow_views : v_unplanned_share fermée à show sur données réelles (garde des données réelles)", err.getvalue().splitlines())
        reader.assert_not_called()

    def test_no_general_refusal(self):
        for view in CLOSED_ON_REAL:
            self.assertNotIn(view, fv.VUES_MASQUAGE_NON_GARANTI)


if __name__ == "__main__":
    unittest.main()
