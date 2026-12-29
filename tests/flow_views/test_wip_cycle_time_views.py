"""The monthly view of the finished items of the application, flow_app.v_wip_cycle_time_monthly: its contract, a static reading of its migration, and
its absence from the schema of the sessions, from its reader and from its refusal list (task 4.1 of mothra-conviction-wip-cycle-time ; design D8).

    bash tests/run_all.sh flow_views

No database. The B rows with data are in tests/db/test_flow_wip_cycle_time.py (dbtest).
Replaces: nothing. Removal: with the view.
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

VIEW = "v_wip_cycle_time_monthly"


class OutsideTheSessions(unittest.TestCase):
    """Spec "View read by the application alone"."""

    def test_the_view_is_not_created_in_the_schema_flow(self):
        self.assertIsNone(derniere_definition_de_vue("flow", VIEW))

    def test_the_view_is_in_neither_the_reader_nor_the_refusal_list(self):
        refused = [e["view"] for e in json.loads((ROOT / "contrats" / "vues-refusees.json").read_text(encoding="utf-8"))["refused"]]
        self.assertNotIn(VIEW, fv.VUES)
        self.assertNotIn(VIEW, refused)
        self.assertNotIn(VIEW, (ROOT / "tools" / "flow_views.py").read_text(encoding="utf-8"))

    def test_show_exits_1_with_unknown_view_and_reads_nothing(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(fv, "seuil_configure", return_value=fv.PLANCHER), mock.patch.object(fv, "lire") as read, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fv.main(["--language", "en", "show", VIEW])
        self.assertEqual((code, out.getvalue()), (1, ""))
        self.assertIn("unknown view", err.getvalue().lower())
        read.assert_not_called()


class Contract(unittest.TestCase):
    def test_the_contract_declares_the_count_and_the_two_maskable_statistics(self):
        views = {v["name"]: v for v in json.loads((ROOT / "contrats" / "vues.json").read_text(encoding="utf-8"))["views"]}
        self.assertIn(VIEW, views)
        entry = views[VIEW]
        self.assertEqual((entry["schema"], entry["roleKind"]), ("flow_app", "flow"))
        self.assertEqual(entry.get("countColumns"), ["finished_n"])
        self.assertEqual(entry.get("maskableColumns"), ["median_cycle_days", "p85_cycle_days"])
        self.assertEqual(entry.get("plainColumns"), ["month_end"])


class Migration(unittest.TestCase):
    def definition(self):
        found = derniere_definition_de_vue("flow_app", VIEW)
        self.assertIsNotNone(found, f"flow_app.{VIEW} is created by a migration (task 4.1)")
        return found

    def test_the_forbidden_project_filter_is_kept_and_no_team_person_or_title_is_read(self):
        sql = self.definition()[1]
        self.assertIn("flow.forbidden_projects", sql)
        self.assertNotRegex(sql, r"(?i)\bteam|\bassignee|\btitle\b")

    def test_the_view_calls_no_masking_function(self):
        self.assertNotRegex(self.definition()[1], r"(?i)\b(mask_count\w*|fuite_serie|d2_a1n|propager_bornes|v_t3_withheld|photo_masque|retard_d2)\b")

    def test_the_migration_grants_select_only_to_the_application_views_role(self):
        text = re.sub(r"--[^\n]*", "", self.definition()[0].read_text(encoding="utf-8"))
        grants = [g for g in re.findall(r"(?is)GRANT\s+([\w, ]+?)\s+ON\s+([^;]*?)\s+TO\s+([^;]+);", text) if VIEW in g[1]]
        self.assertTrue(grants)
        for right, _, roles in grants:
            self.assertEqual(right.upper(), "SELECT")
            self.assertEqual({r.strip() for r in roles.split(",")}, {"pmzilla_mothra_views"})


if __name__ == "__main__":
    unittest.main()
