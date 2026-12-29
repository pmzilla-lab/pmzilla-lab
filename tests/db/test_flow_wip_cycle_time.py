"""The monthly view of the finished items of the application (flow_app.v_wip_cycle_time_monthly), against a throwaway base (task 4.1 of
mothra-conviction-wip-cycle-time ; design D8 ; rows B of slice 1).

    bash tools/dbtest.sh db        (dbtest pass : throwaway base, invented data ; a session does not launch the modules of tests/db)

Data of letter S, no team. No masking : every count is given, 0 to 4 included. Month of Ek: finished after E(k-1) and on or before Ek (UTC dates).
Replaces: nothing. Removal: with the view.
"""
import unittest
from datetime import timedelta

from test_db import db          # noqa: E402,F401
from test_flow_wip_age import (DEF, FAIT, FINI, IMPL, MONTHLY, MONTHLY_COLUMNS, NON_FAIT, ROLE_APP, TYPE_DEFAUT, TYPE_HISTOIRE,  # noqa: E402
                               Views)

VIEW = "flow_app.v_wip_cycle_time_monthly"
COLUMNS = ["month_end", "finished_n", "median_cycle_days", "p85_cycle_days"]


class Cycle(Views):
    def served(self, c):
        return self.rows(c, VIEW, COLUMNS)

    def of_month(self, c, months_back):
        wanted = self.month_end(c, months_back).isoformat()
        return next(r for r in self.served(c) if str(r["month_end"]) == wanted)

    def done(self, c, prefix, n, end, days=10, type_=TYPE_HISTOIRE, resolution=FAIT):
        """n items resolved at noon of the day `end`, started `days` days before."""
        at = self.noon(end)
        start = at - timedelta(days=days)
        for i in range(n):
            self.ticket(c, f"{prefix}-{i}", type_, start - timedelta(days=1), [(start, DEF, IMPL), (at, IMPL, FINI)], resolu=at, resolution=resolution)


class FinishedItemInItsMonth(Cycle):
    def test_an_item_started_on_day_10_and_finished_30_days_later_is_in_its_finishing_month(self):
        c = self.prepare()
        start = self.month_end(c, 3) + timedelta(days=10)
        self.done(c, "S-a", 10, start + timedelta(days=30), days=30)
        row = self.of_month(c, 1)
        self.assertEqual((row["finished_n"], float(row["median_cycle_days"])), (10, 30.0))
        self.assertEqual(self.of_month(c, 2)["finished_n"], 0, "nothing is counted in the month of the start")

    def test_the_month_holds_what_is_finished_after_the_previous_month_end_and_up_to_its_own(self):
        c = self.prepare()
        self.done(c, "S-prev", 3, self.month_end(c, 2))
        self.done(c, "S-first", 5, self.month_end(c, 2) + timedelta(days=1))
        self.done(c, "S-last", 7, self.month_end(c, 1))
        self.assertEqual((self.of_month(c, 2)["finished_n"], self.of_month(c, 1)["finished_n"]), (3, 12))

    def test_one_row_per_month_end_of_the_work_in_progress_view_in_order(self):
        c = self.prepare()
        ends = [str(r["month_end"]) for r in self.served(c)]
        self.assertEqual(len(ends), 12)
        self.assertEqual(ends, [str(r["month_end"]) for r in self.rows(c, MONTHLY, MONTHLY_COLUMNS)])


class LeftOut(Cycle):
    def test_defects_not_done_and_items_without_a_start_are_neither_counted_nor_in_the_median(self):
        c = self.prepare()
        end = self.month_end(c, 1)
        self.done(c, "S-a", 10, end, days=30)
        self.done(c, "S-defect", 30, end, days=100, type_=TYPE_DEFAUT)
        self.done(c, "S-rejected", 30, end, days=100, resolution=NON_FAIT)
        at = self.noon(end)
        for i in range(30):
            self.ticket(c, f"S-never-{i}", TYPE_HISTOIRE, at - timedelta(days=100), [(at, DEF, FINI)], resolu=at, resolution=FAIT)
            self.ticket(c, f"S-late-{i}", TYPE_HISTOIRE, at - timedelta(days=100), [(at + timedelta(days=1), DEF, IMPL)], resolu=at, resolution=FAIT)
        row = self.of_month(c, 1)
        self.assertEqual((row["finished_n"], float(row["median_cycle_days"]), row["p85_cycle_days"]), (10, 30.0, None))


class StatisticFloors(Cycle):
    def test_0_4_and_9_items_give_the_count_and_no_statistic_and_10_give_the_median(self):
        c = self.prepare()
        for back, n in ((3, 4), (2, 9), (1, 10)):
            self.done(c, f"S-m{back}", n, self.month_end(c, back))
        rows = [self.of_month(c, back) for back in (4, 3, 2, 1)]
        self.assertEqual([r["finished_n"] for r in rows], [0, 4, 9, 10])
        self.assertEqual([r["median_cycle_days"] for r in rows[:3]], [None, None, None])
        self.assertEqual(float(rows[3]["median_cycle_days"]), 10.0)
        self.assertEqual([r["p85_cycle_days"] for r in rows], [None, None, None, None])

    def test_19_items_give_no_p85_and_20_give_it_rounded_to_one_decimal(self):
        c = self.prepare()
        self.done(c, "S-short", 19, self.month_end(c, 2))
        self.done(c, "S-ten", 17, self.month_end(c, 1), days=10)
        self.done(c, "S-eleven", 3, self.month_end(c, 1), days=11)        # raw p85: 10.15, truncated it would be 10.1
        first, second = self.of_month(c, 2), self.of_month(c, 1)
        self.assertEqual((first["finished_n"], first["p85_cycle_days"]), (19, None))
        self.assertEqual((second["finished_n"], str(second["p85_cycle_days"])), (20, "10.2"))


class Rights(Cycle):
    def test_the_application_views_role_alone_reads_the_view(self):
        c = self.prepare()
        others = [r[0] for r in c.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'pmzilla%%' AND NOT rolsuper AND rolname NOT IN (%s, 'pmzilla_owner') ORDER BY 1", (ROLE_APP,))]
        self.assertIn("pmzilla_flow_views", others)
        c.commit()
        self.assertTrue(self.essaie(c, ROLE_APP, f"SELECT * FROM {VIEW}"))
        for role in others:
            self.assertFalse(self.essaie(c, role, f"SELECT * FROM {VIEW}"), role)

    def test_the_view_does_not_exist_in_the_schema_of_the_sessions(self):
        c = self.prepare()
        self.assertIsNotNone(c.execute("SELECT to_regclass(%s)", (VIEW,)).fetchone()[0])
        self.assertIsNone(c.execute("SELECT to_regclass('flow.v_wip_cycle_time_monthly')").fetchone()[0])


class ForbiddenProject(Cycle):
    def test_rows_of_the_forbidden_project_change_nothing(self):
        c = self.prepare()
        project = c.execute("SELECT project FROM flow.forbidden_projects ORDER BY 1 LIMIT 1").fetchone()[0]
        end = self.month_end(c, 1)
        self.done(c, "S-a", 12, end)
        without = self.served(c)
        at = self.noon(end)
        for i in range(30):
            start = at - timedelta(days=60)
            self.ticket(c, f"{project}-{i}", TYPE_HISTOIRE, start - timedelta(days=1), [(start, DEF, IMPL), (at, IMPL, FINI)], resolu=at, resolution=FAIT, project=project)
        self.assertEqual(self.served(c), without)

    def test_an_empty_forbidden_list_gives_no_row(self):
        c = self.prepare()
        self.done(c, "S-a", 12, self.month_end(c, 1))
        c.execute("SET ROLE pmzilla_flow")
        c.execute("DELETE FROM flow.forbidden_projects")
        c.execute("RESET ROLE")
        self.assertEqual(self.served(c), [])


if __name__ == "__main__":
    unittest.main()
