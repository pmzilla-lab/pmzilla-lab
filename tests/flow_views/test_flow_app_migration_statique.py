"""
Lecture statique de la migration des vues de l'application (change masking-optional, conception D1, D2, D11, tâches 1.1 et 1.2), et retour à une
sauvegarde faite avant elle (constat B4) : aucune base, aucun conteneur, aucun numéro de migration (elle est trouvée par son suffixe).

    uv run --with pyyaml --with "psycopg[binary]" python -m unittest discover -s tests/flow_views -p 'test_flow_app*.py'

Le calcul des vues sur des lignes est dans tests/db/test_flow_app_views.py (base jetable). Remplace : rien. Retrait : permanent tant que flow_app existe.
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import test_contrat_vues as cv  # noqa: E402

SUFFIXE = "_flow_app_views.sql"
VUES = [v["name"] for v in json.loads(cv.CONTRAT.read_text(encoding="utf-8"))["views"]]
# mothra-conviction-wip-age, tranche 1, task 9.2: the two month-end views, created by a later migration (closed list, R-20261116-09)
ADDED_LATER = ("v_wip_age_monthly", "v_wip_cycle_time_reference", "v_wip_cycle_time_monthly")
MASQUAGE = r"(?i)\b(mask_count\w*|fuite_serie|d2_a1n|propager_bornes|v_t3_withheld|photo_masque|retard_d2)\b"


def sans_commentaires(texte):
    return re.sub(r"--[^\n]*", "", texte)


class MigrationFlowApp(unittest.TestCase):
    def code(self):
        trouvees = sorted((RACINE / "db" / "migrations").glob("*" + SUFFIXE))
        self.assertEqual(len(trouvees), 1, f"une migration *{SUFFIXE} est attendue")
        return sans_commentaires(trouvees[0].read_text(encoding="utf-8"))

    def definitions(self):
        # every flow_app view after all the migrations: the checks below (masking, forbidden project) reach the views added later too
        return {nom: corps for nom, corps in cv.vues_des_migrations(cv.lire_migrations()).items() if nom.startswith("flow_app.")}

    def test_le_schema_flow_app_porte_exactement_les_vues_du_contrat_et_aucune_table(self):
        code = self.code()
        self.assertRegex(code, r"(?i)CREATE\s+SCHEMA\s+flow_app\b")
        ici = [nom for nom in cv.vues_des_migrations(code) if nom.startswith("flow_app.")]
        self.assertEqual(sorted(ici), sorted(f"flow_app.{v}" for v in VUES if v not in ADDED_LATER))
        self.assertEqual(sorted(self.definitions()), sorted(f"flow_app.{v}" for v in VUES))
        self.assertNotRegex(code, r"(?i)CREATE\s+(MATERIALIZED\s+VIEW|TABLE)\s")

    def test_les_comptes_de_la_couverture_sont_absents_de_la_vue_des_sessions(self):
        """masking-optional D13 : exception fermée à flow_app ; aucune migration n'écrit ces colonnes dans une vue de flow."""
        for nom, corps in cv.vues_des_migrations(cv.lire_migrations()).items():
            if nom.startswith("flow."):
                with self.subTest(vue=nom):
                    self.assertNotRegex(corps, r"\bdefects_(done|with_team)\b")

    def test_aucune_vue_n_appelle_une_fonction_de_masquage(self):
        for nom, corps in self.definitions().items():
            with self.subTest(vue=nom):
                self.assertNotRegex(corps, MASQUAGE)

    def test_chaque_vue_porte_le_verrou_du_projet_interdit(self):
        for nom, corps in self.definitions().items():
            with self.subTest(vue=nom):
                self.assertRegex(corps, r"(?i)EXISTS\s*\(\s*SELECT\s+1\s+FROM\s+flow\.forbidden_projects")

    def test_aucune_ligne_ecrite_ni_vue_retiree(self):
        self.assertNotRegex(self.code(), r"(?im)^\s*(DELETE\b|UPDATE\b|TRUNCATE\b|INSERT\s+INTO\b|COPY\b|DROP\b)")

    def test_apres_toutes_les_migrations_le_role_de_mothra_ne_lit_que_flow_app_et_lui_seul_le_lit(self):
        _, accords = cv.etat_des_migrations(cv.lire_migrations())
        lues = sorted(objet for objet, role in accords if role == "pmzilla_mothra_views")
        self.assertEqual(lues, sorted(f"flow_app.{v}" for v in VUES))
        self.assertEqual({role for objet, role in accords if objet.startswith("flow_app.")}, {"pmzilla_mothra_views"})

    def test_le_lecteur_des_sessions_ne_nomme_ni_flow_app_ni_le_reglage(self):
        texte = (RACINE / "tools" / "flow_views.py").read_text(encoding="utf-8")
        self.assertNotIn("flow_app", texte)
        self.assertNotIn("small_numbers", texte)


class WeeklyViewStartedBeforeExit(unittest.TestCase):
    """WIP-age static cases of the removed flow view tests, on flow_app.v_wip_flow_weekly (R-20261222-115).

    Declared limit: never seen red (the fix was already in the migration; no altered copy of the migration was run, author's answer of 23/12).
    """

    definition = MigrationFlowApp.definitions
    code = MigrationFlowApp.code

    def view(self):
        return self.definition()["flow_app.v_wip_flow_weekly"]

    def test_both_exit_branches_require_a_start_no_later_than_the_resolution(self):
        events = re.search(r"(?is)\bevenements\s+AS\s*\((.*?)\)\s*,\s*par_semaine\b", self.view())
        self.assertIsNotNone(events)
        branches = re.split(r"(?i)\bUNION\s+ALL\b", events.group(1))
        self.assertEqual(len(branches), 3, "one branch for starts, one for finished, one for abandoned")
        for branch in branches[1:]:
            with self.subTest(branch=branch.strip()):
                self.assertRegex(branch, r"(?i)\be\.demarre_le\s+IS\s+NOT\s+NULL\b")
                self.assertRegex(branch, r"(?i)\be\.demarre_le\s*<=\s*e\.resolved_at\b")
                self.assertNotRegex(branch, r"(?i)\bOR\b")

    def test_the_creation_date_is_never_a_start(self):
        self.assertNotRegex(self.view(), r"(?i)\bcreated_at\b")
        self.assertRegex(self.view(), r"(?is)min\(\s*\w+\.transitioned_at\s*\)")

    def test_the_columns_are_the_week_and_the_six_counts(self):
        names = [re.split(r"[\s.]+", element.strip())[-1] for element in cv.colonnes_du_select(self.view())]
        self.assertEqual(names, ["week", "started_n", "finished_n", "abandoned_n", "defects_started_n", "defects_finished_n", "defects_abandoned_n"])


class RetourAUneSauvegardeDAvantLaMigration(unittest.TestCase):
    """B4 : flow_app.dump absent n'est admis qu'avec le fichier flow_app.absent ; flow_app est alors retiré et rien n'est restauré à sa place."""

    def restaurer(self, fichiers, schemas):
        appels = []

        def docker(arguments, entree=None):
            appels.append(" ".join(arguments))
            return 0

        with tempfile.TemporaryDirectory() as t:
            for nom in fichiers:
                (Path(t) / nom).write_bytes(b"")
            with mock.patch.object(db, "_docker_base", docker), mock.patch.object(db, "_sortie_base", lambda a: "0"):
                db.restaurer(Path(t), schemas, [], [])
        return appels

    def test_les_schemas_sauvegardes_comptent_flow_app_juste_apres_flow(self):
        self.assertEqual(db.SCHEMAS_SAUVEGARDES, ("knowledge", "cases", "flow", "flow_app", "mothra"))

    def test_avec_le_marqueur_flow_app_est_retire_sans_pg_restore(self):
        appels = self.restaurer(["flow.dump", "flow_app.absent"], ["flow", "flow_app"])
        self.assertTrue(any("DROP SCHEMA IF EXISTS flow_app CASCADE" in a for a in appels))
        self.assertEqual(len([a for a in appels if "pg_restore" in a]), 1)

    def test_sans_le_marqueur_un_dump_de_flow_app_absent_est_refuse_avant_toute_ecriture(self):
        with self.assertRaises(db.ErreurBase):
            self.restaurer(["flow.dump"], ["flow", "flow_app"])

    def test_le_marqueur_n_assouplit_aucun_autre_schema(self):
        with self.assertRaises(db.ErreurBase):
            self.restaurer(["flow_app.absent", "flow.absent"], ["flow", "flow_app"])


if __name__ == "__main__":
    unittest.main()
