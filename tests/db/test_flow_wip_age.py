"""The month-end views of the work in progress of the application (flow_app), against a throwaway base (task 9.2 of mothra-conviction-wip-age ;
design D3, D5, D11 ; H-10, H-17 to H-19 ; rows B of slice 1).

    bash tools/dbtest.sh db        (dbtest pass : throwaway base, invented data ; a session does not launch the modules of tests/db)

Data of letter S, no team. No masking : every count is given, 0 included. The views were written before these rows: never seen red.
Replaces : the rows on the two views of `flow` and their masking (decision of the author of 2026-12-23). Removal : permanent while the views exist.
"""
import unittest
from datetime import datetime, time, timedelta, timezone

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402,F401
import test_flow_schema as fs   # noqa: E402

MONTHLY = "flow_app.v_wip_age_monthly"
REFERENCE = "flow_app.v_wip_cycle_time_reference"
ROLE_APP = "pmzilla_mothra_views"
MONTHLY_COLUMNS = ["month_end", "wip_n", "atypical_n", "dormant_n", "start_unknown_n", "defects_wip_n",
                   "median_age_days", "p85_age_days", "median_age_without_atypical_days"]
REFERENCE_COLUMNS = ["period", "p85_cycle_days"]
# Invented statuses (segments definition, implementation = commitment, review_verification, done, todo), resolutions and types.
DEF, IMPL, REV, FINI, A_FAIRE = "S-def", "S-impl", "S-rev", "S-fini", "S-afaire"
NON_FAIT, FAIT = "S-rejet", "S-fait"
TYPE_HISTOIRE, TYPE_DEFAUT = "S-Histoire", "S-Defaut"


class Views(unittest.TestCase):
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie

    def referentiel(self, c):
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_flow_statuses (status, segment, is_committed, is_ready_queue) VALUES "
                  "(%s, 'todo', false, false), (%s, 'definition', false, false), (%s, 'implementation', true, false), (%s, 'review_verification', false, false), (%s, 'done', false, false)",
                  (A_FAIRE, DEF, IMPL, REV, FINI))
        c.execute("INSERT INTO flow.ref_unplanned_types (type, kind) VALUES (%s, 'defect')", (TYPE_DEFAUT,))
        c.execute("INSERT INTO flow.ref_not_done_resolutions (resolution) VALUES (%s)", (NON_FAIT,))
        c.execute("RESET ROLE")
        c.commit()

    def ticket(self, c, cle, type_, cree, pas, resolu=None, resolution=None, statut=None, categorie=None, project="SYN"):
        """A ticket of letter S ; `pas` : (instant, from, to) ; `resolu` : the instant of resolution, with its resolution."""
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, resolved_at, resolution) "
                  "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                  (cle, project, type_, statut or (FINI if resolu else IMPL), categorie or ("Done" if resolu else "In Progress"), cree, resolu or pas[-1][0], resolu, resolution))
        for instant, depart, arrivee in pas:
            c.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, %s, %s, %s)", (cle, instant, depart, arrivee))
        c.execute("RESET ROLE")

    def month_end(self, c, months_back=0):
        """The end of a complete month, 0 being the last one."""
        return c.execute("SELECT (date_trunc('month', now() AT TIME ZONE 'UTC') - make_interval(months => %s) - interval '1 day')::date", (months_back,)).fetchone()[0]

    def noon(self, day):
        return datetime.combine(day, time(12), tzinfo=timezone.utc)

    def started(self, c, prefix, n, at, type_=TYPE_HISTOIRE, **extra):
        """n items in progress, started at `at`."""
        for i in range(n):
            self.ticket(c, f"{prefix}-{i}", type_, at - timedelta(days=1), [(at, DEF, IMPL)], statut=IMPL, **extra)

    def finished(self, c, prefix, n, start, days=10, **extra):
        end = start + timedelta(days=days)
        for i in range(n):
            self.ticket(c, f"{prefix}-{i}", TYPE_HISTOIRE, start - timedelta(days=1), [(start, DEF, IMPL), (end, IMPL, FINI)], resolu=end, resolution=FAIT, **extra)

    def rows(self, c, view, columns):
        c.commit()
        c.execute(f"SET ROLE {ROLE_APP}")
        try:
            result = c.execute(f"SELECT * FROM {view}")
            self.assertEqual([d.name for d in result.description], columns)
            return [dict(zip(columns, row)) for row in result.fetchall()]
        finally:
            c.execute("RESET ROLE")

    def month(self, c, months_back=0):
        wanted = self.month_end(c, months_back).isoformat()
        return next(r for r in self.rows(c, MONTHLY, MONTHLY_COLUMNS) if str(r["month_end"]) == wanted)

    def prepare(self):
        c = self.conn()
        self.referentiel(c)
        return c

    def reference_population(self, c, n=20):
        self.finished(c, "S-ref", n, self.noon(self.month_end(c) - timedelta(days=150)))


class MonthEnds(Views):
    def test_an_item_started_before_a_month_end_and_finished_after_it_counts_there_with_its_age_at_that_date(self):
        c = self.prepare()
        end = self.month_end(c, 2)
        self.finished(c, "S-a", 12, self.noon(end - timedelta(days=30)), days=45)
        row = self.month(c, 2)
        self.assertEqual(row["wip_n"], 12)
        self.assertEqual(float(row["median_age_days"]), 30)

    def test_the_twelve_month_ends_are_served_the_last_complete_month_last(self):
        c = self.prepare()
        ends = [str(r["month_end"]) for r in self.rows(c, MONTHLY, MONTHLY_COLUMNS)]
        self.assertEqual(ends, sorted(ends))
        self.assertEqual(ends[-1], self.month_end(c).isoformat())

    def test_a_dormant_item_stays_in_the_work_in_progress_and_is_on_the_dormant_line(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-old", 6, self.noon(end - timedelta(days=400)))
        self.started(c, "S-new", 6, self.noon(end - timedelta(days=40)))
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["dormant_n"]), (12, 6))

    def test_an_item_without_a_start_transition_is_only_on_the_start_unknown_line(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-a", 12, self.noon(end - timedelta(days=20)))
        at = self.noon(end - timedelta(days=200))
        for i in range(6):
            self.ticket(c, f"S-u-{i}", TYPE_HISTOIRE, at - timedelta(days=1), [(at, A_FAIRE, DEF)], statut=DEF)
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["start_unknown_n"]), (12, 6))
        self.assertEqual(float(row["median_age_days"]), 20)

    def test_a_defect_in_progress_is_on_the_defect_line_and_in_no_other_column(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-a", 12, self.noon(end - timedelta(days=20)))
        self.started(c, "S-d", 6, self.noon(end - timedelta(days=300)), type_=TYPE_DEFAUT)
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["defects_wip_n"]), (12, 6))
        self.assertEqual(float(row["median_age_days"]), 20)


class SentBack(Views):
    """Review of 3adcde295, B3 (design D3, H-20): the state held at the end of the month end. Not seen red (R-20261223-44)."""

    def returned(self, c, started_at, *steps, type_=TYPE_HISTOIRE):
        """6 items started at `started_at`, then each (instant, from, to) of `steps`."""
        for i in range(6):
            pas = [(started_at, DEF, IMPL), *steps]
            self.ticket(c, f"S-back-{i}", type_, started_at - timedelta(days=1), pas, statut=pas[-1][2])

    def test_an_item_sent_back_to_to_do_counts_before_the_return_and_not_after(self):
        c = self.prepare()
        first = self.month_end(c, 2)
        self.started(c, "S-a", 12, self.noon(first - timedelta(days=30)))
        self.returned(c, self.noon(first - timedelta(days=20)), (self.noon(self.month_end(c, 1) - timedelta(days=10)), IMPL, A_FAIRE))
        self.assertEqual([self.month(c, back)["wip_n"] for back in (2, 1, 0)], [18, 12, 12])

    def test_an_item_started_again_counts_again_with_its_age_from_the_first_start(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-young", 6, self.noon(end - timedelta(days=5)))
        self.started(c, "S-mid", 6, self.noon(end - timedelta(days=40)))
        self.returned(c, self.noon(self.month_end(c, 2) - timedelta(days=20)),
                      (self.noon(self.month_end(c, 1) - timedelta(days=10)), IMPL, A_FAIRE), (self.noon(end - timedelta(days=10)), A_FAIRE, IMPL))
        row = self.month(c)
        self.assertEqual(row["wip_n"], 18)
        self.assertEqual(float(row["median_age_days"]), 40, "the age runs from the first start, not from the new one")

    def test_a_return_dated_on_the_day_of_a_month_end_is_not_counted_there(self):
        c = self.prepare()
        end = self.month_end(c, 1)
        self.started(c, "S-a", 12, self.noon(self.month_end(c, 2) - timedelta(days=30)))
        self.returned(c, self.noon(self.month_end(c, 2) - timedelta(days=20)), (self.noon(end), IMPL, A_FAIRE))
        self.assertEqual((self.month(c, 2)["wip_n"], self.month(c, 1)["wip_n"]), (18, 12))

    def test_defects_sent_back_leave_their_line_and_change_no_other_column(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-a", 12, self.noon(end - timedelta(days=20)))
        without = self.month(c)
        self.returned(c, self.noon(end - timedelta(days=40)), (self.noon(end - timedelta(days=10)), IMPL, A_FAIRE), type_=TYPE_DEFAUT)
        row = self.month(c)
        self.assertEqual(row["defects_wip_n"], 0)
        self.assertEqual({k: v for k, v in row.items() if k != "defects_wip_n"}, {k: v for k, v in without.items() if k != "defects_wip_n"})


class StatusCategory(Views):
    """Review of 3adcde295, B4 (design H-18): the two in-progress category names of the flow report. Not seen red (R-20261223-44)."""

    def test_both_in_progress_category_names_give_the_start_unknown_line(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-a", 12, self.noon(end - timedelta(days=20)))
        at = self.noon(end - timedelta(days=200))
        for n, category in enumerate(("In Progress", "En cours", "To Do")):
            for i in range(6):
                self.ticket(c, f"S-c{n}-{i}", TYPE_HISTOIRE, at - timedelta(days=1), [(at, A_FAIRE, DEF)], statut=DEF, categorie=category)
        self.assertEqual(self.month(c)["start_unknown_n"], 12)


class Reference(Views):
    def test_the_reference_has_no_count_and_shows_the_p85_from_twenty_finished_items(self):
        c = self.prepare()
        self.reference_population(c)
        rows = self.rows(c, REFERENCE, REFERENCE_COLUMNS)
        self.assertEqual([(r["period"], float(r["p85_cycle_days"])) for r in rows], [("pooled_year", 10.0)])

    def test_done_without_a_start_or_started_after_the_resolution_is_not_finished(self):
        c = self.prepare()
        self.reference_population(c, 19)
        done = self.noon(self.month_end(c) - timedelta(days=100))
        for i in range(6):
            self.ticket(c, f"S-never-{i}", TYPE_HISTOIRE, done - timedelta(days=1), [(done, DEF, FINI)], resolu=done, resolution=FAIT)
            self.ticket(c, f"S-late-{i}", TYPE_HISTOIRE, done - timedelta(days=1), [(done + timedelta(days=1), DEF, IMPL)], resolu=done, resolution=FAIT)
        self.assertIsNone(self.rows(c, REFERENCE, REFERENCE_COLUMNS)[0]["p85_cycle_days"], "nineteen finished items only")
        self.ticket(c, "S-instant", TYPE_HISTOIRE, done - timedelta(days=1), [(done, DEF, IMPL)], resolu=done, resolution=FAIT)
        self.assertIsNotNone(self.rows(c, REFERENCE, REFERENCE_COLUMNS)[0]["p85_cycle_days"], "started at the instant of its resolution : finished")

    def test_an_item_older_than_the_reference_is_on_the_atypical_line(self):
        c = self.prepare()
        self.reference_population(c)
        end = self.month_end(c)
        self.started(c, "S-old", 6, self.noon(end - timedelta(days=40)))
        self.started(c, "S-young", 6, self.noon(end - timedelta(days=5)))
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["atypical_n"]), (12, 6))

    def test_small_counts_are_given_as_they_are_and_a_count_of_zero_is_given_as_zero(self):
        c = self.prepare()
        self.reference_population(c)
        end = self.month_end(c)
        self.started(c, "S-old", 6, self.noon(end - timedelta(days=40)))
        self.started(c, "S-asleep", 3, self.noon(end - timedelta(days=400)))
        self.started(c, "S-young", 3, self.noon(end - timedelta(days=5)))
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["atypical_n"], row["dormant_n"], row["defects_wip_n"], row["start_unknown_n"]), (12, 9, 3, 0, 0))

    def test_a_reference_not_given_gives_no_atypical_count_and_no_median_without_atypical_items(self):
        c = self.prepare()
        self.reference_population(c, 19)
        end = self.month_end(c)
        self.started(c, "S-old", 12, self.noon(end - timedelta(days=40)))
        self.started(c, "S-young", 12, self.noon(end - timedelta(days=5)))
        self.assertIsNone(self.rows(c, REFERENCE, REFERENCE_COLUMNS)[0]["p85_cycle_days"])
        row = self.month(c)
        self.assertEqual(row["wip_n"], 24)
        self.assertIsNone(row["atypical_n"])
        self.assertIsNone(row["median_age_without_atypical_days"])


class StatisticFloors(Views):
    def test_nine_items_give_no_median_and_no_p85(self):
        c = self.prepare()
        self.started(c, "S-a", 9, self.noon(self.month_end(c) - timedelta(days=20)))
        row = self.month(c)
        self.assertEqual((row["median_age_days"], row["p85_age_days"]), (None, None))

    def test_ten_items_give_the_median_and_no_p85(self):
        c = self.prepare()
        self.started(c, "S-a", 10, self.noon(self.month_end(c) - timedelta(days=20)))
        row = self.month(c)
        self.assertEqual(float(row["median_age_days"]), 20)
        self.assertIsNone(row["p85_age_days"])

    def test_twenty_items_give_the_median_and_the_p85(self):
        c = self.prepare()
        self.started(c, "S-a", 20, self.noon(self.month_end(c) - timedelta(days=20)))
        row = self.month(c)
        self.assertEqual((float(row["median_age_days"]), float(row["p85_age_days"])), (20.0, 20.0))

    def test_nine_items_without_the_atypical_ones_give_no_median_without_them(self):
        c = self.prepare()
        self.reference_population(c)
        end = self.month_end(c)
        self.started(c, "S-old", 3, self.noon(end - timedelta(days=40)))
        self.started(c, "S-young", 9, self.noon(end - timedelta(days=5)))
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["atypical_n"]), (12, 3))
        self.assertIsNone(row["median_age_without_atypical_days"])


class OneDecimal(Views):
    """Argus review of 5197edd84, N1: every statistic is served with one decimal at most. Written after the correction, not seen red."""

    def test_a_p85_between_zero_and_a_tenth_of_a_day_is_served_with_one_decimal(self):
        c = self.prepare()
        end = self.month_end(c)
        self.started(c, "S-today", 29, self.noon(end))
        self.started(c, "S-eve", 5, self.noon(end - timedelta(days=1)))
        row = self.month(c)
        self.assertEqual(row["wip_n"], 34)
        for column in ("median_age_days", "p85_age_days"):   # raw p85 : 0.05, with up to 16 decimals
            self.assertGreaterEqual(row[column].as_tuple().exponent, -1, f"{column} {row[column]}")
        self.assertEqual(row["median_age_days"], 0)
        self.assertIn(float(row["p85_age_days"]), (0.0, 0.1))

    def test_the_reference_is_truncated_to_one_decimal_and_the_atypical_items_stay_the_same(self):
        c = self.prepare()
        end = self.month_end(c)
        past = self.noon(end - timedelta(days=150))
        self.finished(c, "S-ten", 20, past, days=10)
        self.finished(c, "S-eleven", 4, past, days=11)        # raw p85 : 10.55, rounded it would be 10.6
        self.started(c, "S-old", 6, self.noon(end - timedelta(days=11)))
        self.started(c, "S-young", 6, self.noon(end - timedelta(days=10)))
        reference = self.rows(c, REFERENCE, REFERENCE_COLUMNS)[0]["p85_cycle_days"]
        self.assertEqual(str(reference), "10.5")
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["atypical_n"]), (12, 6))

    def test_the_floating_point_noise_of_the_p85_does_not_lower_the_reference(self):
        c = self.prepare()
        end = self.month_end(c)
        past = self.noon(end - timedelta(days=150))
        self.finished(c, "S-zero", 19, past, days=0)
        self.finished(c, "S-ten", 4, past, days=10)           # exact p85 : 7, computed 6.99999999999999
        self.started(c, "S-seven", 12, self.noon(end - timedelta(days=7)))
        reference = self.rows(c, REFERENCE, REFERENCE_COLUMNS)[0]["p85_cycle_days"]
        self.assertEqual(str(reference), "7.0")
        row = self.month(c)
        self.assertEqual((row["wip_n"], row["atypical_n"]), (12, 0))


class Rights(Views):
    def test_the_application_views_role_alone_reads_the_two_views(self):
        c = self.prepare()
        # Every role, with or without a login: rolcanlogin changes with tools/db.py role-password, so with the instance. The owner of the schema reads its own views.
        others = [r[0] for r in c.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'pmzilla%%' AND NOT rolsuper AND rolname NOT IN (%s, 'pmzilla_owner') ORDER BY 1", (ROLE_APP,))]
        self.assertIn("pmzilla_flow_views", others)
        c.commit()
        for view in (MONTHLY, REFERENCE):
            self.assertTrue(self.essaie(c, ROLE_APP, f"SELECT * FROM {view}"), view)
            for role in others:
                self.assertFalse(self.essaie(c, role, f"SELECT * FROM {view}"), f"{role} {view}")

    def test_neither_view_exists_in_the_schema_of_the_sessions(self):
        c = self.prepare()
        for view in (MONTHLY, REFERENCE):
            name = view.replace("flow_app.", "flow.")
            self.assertIsNone(c.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0], name)


class ForbiddenProject(Views):
    def both(self, c):
        return self.rows(c, MONTHLY, MONTHLY_COLUMNS), self.rows(c, REFERENCE, REFERENCE_COLUMNS)

    def test_rows_of_the_forbidden_project_change_nothing_in_the_two_views(self):
        c = self.prepare()
        project = c.execute("SELECT project FROM flow.forbidden_projects ORDER BY 1 LIMIT 1").fetchone()[0]
        self.reference_population(c)
        end = self.month_end(c)
        self.started(c, "S-a", 12, self.noon(end - timedelta(days=20)))
        without = self.both(c)
        self.finished(c, project, 30, self.noon(end - timedelta(days=150)), days=60, project=project)
        at = self.noon(end - timedelta(days=300))
        for i in range(100, 112):                    # keys of the form PROJECT-N, the form the lock reads on the transitions
            self.ticket(c, f"{project}-{i}", TYPE_HISTOIRE, at - timedelta(days=1), [(at, DEF, IMPL)], statut=IMPL, project=project)
        self.assertEqual(self.both(c), without)

    def test_an_empty_forbidden_list_gives_no_row(self):
        c = self.prepare()
        self.reference_population(c)
        self.started(c, "S-a", 12, self.noon(self.month_end(c) - timedelta(days=20)))
        c.execute("SET ROLE pmzilla_flow")
        c.execute("DELETE FROM flow.forbidden_projects")
        c.execute("RESET ROLE")
        self.assertEqual(self.both(c), ([], []))


if __name__ == "__main__":
    unittest.main()
