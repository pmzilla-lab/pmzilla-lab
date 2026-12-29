"""Garde de non-vacuité des suites avec base (change jira-flow-forbidden-project-lock, constat R1 du tour 2, revue d'Argus).

Une base de test migrée par le chemin COMMUN des suites (le lanceur tools/dbtest.sh donne PMZILLA_LAB_FLOW_CONFIG, aucun test ne le pose ici)
doit porter une liste de projets interdits NON vide : sans elle, toutes les vues gardées rendent zéro ligne et un test de masquage peut passer
à vide. Ce test échoue (il ne saute pas) si la base migrée a une liste vide, et si une vue gardée ne rend aucune ligne sur des données
synthétiques. Clé fictive SUPX seule, tickets inventés PROJ-n, jamais la vraie base. Sauté sans base jetable (bash tools/dbtest.sh db), comme
tous les tests avec base.
"""
import importlib.util
import os
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
_spec = importlib.util.spec_from_file_location("aide_base_flow_store", RACINE / "tests" / "flow_store" / "aide_base.py")
aide = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(aide)
VARIABLE_REGLAGES = "PMZILLA_LAB_FLOW_CONFIG"

FICTIF = RACINE / "tests" / "mothra_donnees" / "reglages_fictifs.yaml"


class ListeFictiveCommune(aide.AvecBase):
    """Migration par l'aide commune des suites avec base ; ce test ne pose pas la variable : il vérifie ce que le lanceur a donné."""

    def liste(self, schema):
        self.conn.rollback()
        return sorted(r[0] for r in self.conn.execute(f"SELECT project FROM {schema}.forbidden_projects").fetchall())

    def test_la_variable_des_reglages_designe_le_fichier_fictif(self):
        valeur = os.environ.get(VARIABLE_REGLAGES)
        self.assertTrue(valeur, "PMZILLA_LAB_FLOW_CONFIG absente : les suites avec base migrent sans liste (vues gardées vides)")
        self.assertEqual(Path(valeur).resolve(), FICTIF.resolve(), "les suites avec base ne doivent lire que la liste fictive")

    def test_la_liste_de_flow_n_est_pas_vide_apres_la_migration(self):
        self.assertEqual(self.liste("flow"), ["SUPX"], "liste flow vide ou autre que la liste fictive après la migration des tests")

    def test_la_liste_de_quality_n_est_pas_vide_apres_la_migration(self):
        self.assertEqual(self.liste("quality"), ["SUPX"], "liste quality vide ou autre que la liste fictive après la migration des tests")

    def test_une_vue_gardee_rend_des_lignes_sur_des_donnees_synthetiques(self):
        c = self.conn
        c.execute("SET ROLE pmzilla_flow")
        equipe = c.execute("INSERT INTO flow.teams (name) VALUES ('Alpha') RETURNING id").fetchone()[0]
        for i in range(1, 7):
            c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, team_id) "
                      "VALUES (%s, 'PROJ', 'Story', 'To Do', 'To Do', now(), now(), %s)", (f"PROJ-{i}", equipe))
            c.execute("INSERT INTO flow.issue_teams (issue_key, team_id, position) VALUES (%s, %s, 1)", (f"PROJ-{i}", equipe))
        c.execute("RESET ROLE")
        c.commit()
        lignes = c.execute("SELECT team, status_category, tickets FROM flow.v_team_status").fetchall()
        self.assertEqual(lignes, [("Alpha", "To Do", 6)], "vue gardée vide : un test de masquage passerait à vide")


if __name__ == "__main__":
    unittest.main()
