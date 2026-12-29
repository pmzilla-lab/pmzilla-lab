"""Change mothra-slice-2, tâches 26.2 et 65.1 (spec jira-flow-views « Known views ») : les deux vues de la tranche 2 dans la liste fermée,
dans contrats/vues.json et dans leur migration (lecture de fichiers seulement, sans base).

    uv run --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -p test_vues_tranche2.py -v
"""
import json
import pathlib
import re
import sys
import unittest

RACINE = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import flow_views as fv  # noqa: E402

VUES = ("v_team_backlog_age", "v_team_unplanned_share")


def migration():
    candidats = sorted((RACINE / "db" / "migrations").glob("*_flow_slice2_views.sql"))
    assert len(candidats) == 1, "une migration *_flow_slice2_views.sql est attendue"
    return re.sub(r"--[^\n]*", "", candidats[0].read_text(encoding="utf-8"))


class VuesTranche2(unittest.TestCase):
    def test_mothra_views_of_slice_2(self):
        for vue in VUES:
            self.assertIn(vue, fv.VUES)

    def test_contrat_des_vues(self):
        noms = [v["name"] for v in json.loads((RACINE / "contrats" / "vues.json").read_text(encoding="utf-8"))["views"]]
        for vue in VUES:
            self.assertIn(vue, noms)

    def test_views_of_the_migrations(self):
        code = migration()
        self.assertEqual(sorted(re.findall(r"(?i)\bCREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+flow\.(\w+)", code)), sorted(VUES))
        self.assertRegex(code, r"(?i)GRANT\s+SELECT\s+ON[^;]*TO\s+pmzilla_flow_views\s*;")

    def test_no_key_title_person_nor_deduced_attachment(self):
        code = migration()
        self.assertNotRegex(code, r"(?i)\bAS\s+(key|issue_key|title|summary|description|assignee|reporter|creator|author|person)\b")
        self.assertNotRegex(code, r"(?i)flow\.links|parent_key|issue_teams")
        # « epic » n'est admis que dans la liste littérale des types de portefeuille (design D1, comme v_team_flow_inout), nulle part ailleurs.
        liste = r"(?i)lower\s*\(\s*\w+\.type\s*\)\s+(?:NOT\s+)?IN\s*\(\s*'epic'\s*,\s*'initiative'\s*\)"
        self.assertNotRegex(re.sub(liste, "", code), r"(?i)epic")


if __name__ == "__main__":
    unittest.main()
