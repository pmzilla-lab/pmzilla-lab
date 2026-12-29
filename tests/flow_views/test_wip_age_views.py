"""The two month-end views of the work in progress of the application (flow_app) : their contract, a static reading of their migration, and their absence
from the schema of the sessions, from its reader and from its refusal list (task 9.2 of mothra-conviction-wip-age ; design D5, D11 ; H-10, H-19).

    bash tests/run_all.sh flow_views

No database. The B rows with data are in tests/db/test_flow_wip_age.py (dbtest). The migration was written before these rows: never seen red.
Replaces : the refusal of the two views of `flow` (decision of the author of 2026-12-23). Removal : with the views.
"""
import contextlib
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import flow_views as fv  # noqa: E402
from test_masquage_d2_a1n_statique import derniere_definition_de_vue  # noqa: E402

COLUMNS = {"v_wip_age_monthly": ["month_end", "wip_n", "atypical_n", "dormant_n", "start_unknown_n", "defects_wip_n",
                                 "median_age_days", "p85_age_days", "median_age_without_atypical_days"],
           "v_wip_cycle_time_reference": ["period", "p85_cycle_days"]}
CONTRACT = {"v_wip_age_monthly": (["wip_n", "atypical_n", "dormant_n", "start_unknown_n", "defects_wip_n"],
                                  ["median_age_days", "p85_age_days", "median_age_without_atypical_days"], ["month_end"]),
            "v_wip_cycle_time_reference": ([], ["p85_cycle_days"], ["period"])}
ALLOWED_LITERALS = {"pooled_year", "UTC", "week", "month", "day", "defect", "YYYY-MM-DD", "-[0-9]+$", "", "1 day", "1 month", "todo"}
IN_PROGRESS = r"lower\(btrim\(e\.status_category\)\)\s+IN\s*\(([^)]*)\)"      # H-18, the one comparison of category names


def in_progress_categories() -> set:
    text = (ROOT / "tools" / "flux_jira.py").read_text(encoding="utf-8")
    return set(re.findall(r'"([^"]+)"', re.search(r"(?m)^CATEGORIES_EN_COURS\s*=\s*\{([^}]*)\}", text).group(1)))


def definition(view):
    found = derniere_definition_de_vue("flow_app", view)
    assert found is not None, f"flow_app.{view} is created by a migration (task 9.2)"
    return found


class OutsideTheSessions(unittest.TestCase):
    """Spec "Views closed to the sessions" (design D5, H-10): no view in `flow`, unknown to the reader, no entry in the refusal list."""

    def test_neither_view_is_created_in_the_schema_flow(self):
        for view in COLUMNS:
            with self.subTest(view=view):
                self.assertIsNone(derniere_definition_de_vue("flow", view))

    def test_neither_view_is_in_the_reader_nor_in_the_refusal_list(self):
        refused = [e["view"] for e in json.loads((ROOT / "contrats" / "vues-refusees.json").read_text(encoding="utf-8"))["refused"]]
        for view in COLUMNS:
            with self.subTest(view=view):
                self.assertNotIn(view, fv.VUES)
                self.assertNotIn(view, refused)
                self.assertNotIn(view, (ROOT / "tools" / "flow_views.py").read_text(encoding="utf-8"))

    def test_show_on_either_name_exits_1_with_unknown_view_and_reads_nothing(self):
        for view in COLUMNS:
            with self.subTest(view=view):
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), mock.patch.object(fv, "lire") as read, \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = fv.main(["--language", "en", "show", view])
                self.assertEqual((code, out.getvalue()), (1, ""))
                self.assertIn("unknown view", err.getvalue().lower())
                read.assert_not_called()


class Contract(unittest.TestCase):
    def test_each_view_declares_its_counts_and_maskable_columns_and_the_reference_has_no_count(self):
        views = {v["name"]: v for v in json.loads((ROOT / "contrats" / "vues.json").read_text(encoding="utf-8"))["views"]}
        for view, (counts, maskable, plain) in CONTRACT.items():
            with self.subTest(view=view):
                self.assertIn(view, views)
                entry = views[view]
                self.assertEqual((entry["schema"], entry["roleKind"]), ("flow_app", "flow"))
                self.assertEqual(entry.get("countColumns", []), counts)
                self.assertEqual(entry.get("maskableColumns", []), maskable)
                self.assertEqual(entry["plainColumns"], plain)


class Migration(unittest.TestCase):
    def test_the_header_names_the_sources_read(self):
        text = definition("v_wip_age_monthly")[0].read_text(encoding="utf-8").split("CREATE", 1)[0]
        for source in ("ref_flow_statuses", "ref_not_done_resolutions", "ref_unplanned_types", "transitions", "issues"):
            self.assertIn(source, text, source)

    def test_no_status_type_or_project_name_in_the_sql_and_the_forbidden_project_filter_is_kept(self):
        for view in COLUMNS:
            sql = definition(view)[1]
            with self.subTest(view=view):
                # H-18: the unknown start is read from the status category (not a status name): that one comparison is admitted, in the monthly view only
                literals_sql = re.sub(IN_PROGRESS, "", sql) if view == "v_wip_age_monthly" else sql
                found = set(re.findall(r"'([^']*)'", literals_sql))
                self.assertLessEqual(found - set(COLUMNS[view]), ALLOWED_LITERALS, sorted(found - ALLOWED_LITERALS))
                self.assertIn("flow.forbidden_projects", sql)
                self.assertNotRegex(sql, r"(?i)\bteam|\bassignee|\btitle\b")

    def test_neither_view_calls_a_masking_function(self):
        for view in COLUMNS:
            with self.subTest(view=view):
                self.assertNotRegex(definition(view)[1], r"(?i)\b(mask_count\w*|fuite_serie|d2_a1n|propager_bornes|v_t3_withheld|photo_masque|retard_d2)\b")

    def test_the_in_progress_categories_are_the_set_of_the_flow_report(self):
        found = re.findall(IN_PROGRESS, definition("v_wip_age_monthly")[1])
        self.assertEqual(len(found), 1, "one comparison of the status category")
        self.assertEqual(set(re.findall(r"'([^']*)'", found[0])), in_progress_categories())

    def test_the_dormancy_days_are_the_constant_of_the_flow_report(self):
        sql = definition("v_wip_age_monthly")[1]
        days = re.search(r"(?m)^SEUIL_DORMANT_JOURS\s*=\s*(\d+)", (ROOT / "tools" / "flux_jira.py").read_text(encoding="utf-8")).group(1)
        self.assertRegex(sql, rf"\b{days}\b")

    def test_the_migration_grants_select_only_to_the_application_views_role(self):
        for view in COLUMNS:
            text = re.sub(r"--[^\n]*", "", definition(view)[0].read_text(encoding="utf-8"))
            grants = [g for g in re.findall(r"(?is)GRANT\s+([\w, ]+?)\s+ON\s+(.*?)\s+TO\s+([^;]+);", text) if view in g[1]]
            with self.subTest(view=view):
                self.assertTrue(grants)
                for right, _, roles in grants:
                    self.assertEqual(right.upper(), "SELECT")
                    self.assertEqual({r.strip() for r in roles.split(",")}, {"pmzilla_mothra_views"})


if __name__ == "__main__":
    unittest.main()
