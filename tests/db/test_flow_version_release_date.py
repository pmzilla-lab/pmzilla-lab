"""Date de sortie et drapeau des versions courantes (change version-release-date, tâches 2.1 et 3.3 ; spec jira-flow-import « Current versions
derived », jira-flow-version-photo « Release dates filled from the stored current versions »).

    uv run --with "psycopg[binary]" python -m unittest discover -s tests/db -v

Les tests sans base (SansBase) tournent toujours : lecture du fichier de migration, retrouvé par sa description et non par son numéro. Les
autres utilisent la base jetable de test_flow_schema.py et sont sautés sans elle (bash tools/dbtest.sh db). Données inventées.
"""
import datetime as dt
import re
import unittest

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402

SUFFIXE = "_flow_version_release_date.sql"
SECRET = "zzversion-secrete"


def migration():
    candidats = [m for m in db.lister_migrations() if m.nom.endswith(SUFFIXE)]
    return candidats[0] if len(candidats) == 1 else None


def code():
    m = migration()
    assert m is not None, f"une migration *{SUFFIXE} est attendue"
    return m.chemin.read_text(encoding="utf-8")


def sans_commentaires(texte):
    return re.sub(r"--[^\n]*", "", texte)


class SansBase(unittest.TestCase):
    def test_deux_colonnes_nulles_sur_la_table_des_versions_courantes(self):
        texte = code()
        sql = sans_commentaires(texte)
        self.assertRegex(texte.splitlines()[0], r"^-- Schéma touché : flow")
        self.assertRegex(sql, r"(?is)SET\s+LOCAL\s+ROLE\s+pmzilla_owner\s*;")
        alter = re.search(r"(?is)ALTER\s+TABLE\s+flow\.issue_current_versions(.*?);", sql)
        self.assertIsNotNone(alter)
        self.assertRegex(alter.group(1), r"(?is)ADD\s+COLUMN\s+release_date\s+date\s*,")
        self.assertRegex(alter.group(1), r"(?is)ADD\s+COLUMN\s+released\s+boolean\s*$")
        self.assertNotRegex(alter.group(1), r"(?i)NOT\s+NULL|DEFAULT")
        self.assertEqual(len(re.findall(r"(?i)\bADD\s+COLUMN\b", sql)), 2)             # aucun autre attribut de version

    def test_aucun_droit_donnee_ni_role_ni_donnee(self):
        sql = sans_commentaires(code())
        self.assertNotRegex(sql, r"(?i)\b(GRANT|REVOKE)\b")                              # droits inchangés
        self.assertNotRegex(sql, r"(?im)^\s*(INSERT\s+INTO|UPDATE\s|DELETE\s|COPY\s)")
        self.assertNotRegex(sql, r"(?i)\bPASSWORD\b|\b(CREATE|DROP)\s+(ROLE|TABLE)\b|\bLOGIN\b")

    def test_numerotee_apres_la_derniere_sans_trou(self):
        numeros = {m.nom.split("_", 1)[1]: m.numero for m in db.lister_migrations()}
        nom = SUFFIXE.lstrip("_")
        suivantes = {"flow_masquage_somme.sql", "cycle_referential.sql", "mothra_schema.sql", "flow_definitions.sql", "flow_slice1_views.sql", "mothra_sheet_context.sql", "quality_patient_detection.sql", "flow_slice1_mask_comptes.sql", "flow_t3_withheld.sql", "flow_team_flow_inout.sql", "flow_delivery_fields.sql", "flow_delivery_fields_view.sql", "flow_delivery_option_ids.sql", "flow_masquage_propagation.sql", "flow_masquage_ecart_d4d.sql", "flow_lead_time_old_zero.sql", "flow_lead_time_without_old.sql", "mothra_views_role.sql", "flow_trois_trimestres_clos.sql", "mothra_user_roles.sql", "cases_trigger_function_execute.sql", "knowledge_unaccent_execute.sql", "flow_masquage_d2_a1n.sql", "quality_masquage_d2_a1n.sql", "quality_garde_unicite_a1q.sql", "flow_cycle_preparation.sql", "flow_referential_column_roles.sql", "flow_epic_governance_wait.sql", "flow_annee_depuis_trimestres.sql", "mothra_big_room_calendar.sql", "mothra_big_room_organisation.sql", "mothra_big_room_event_plan.sql", "flow_retrait_cycle.sql", "forbidden_project_lock.sql", "flow_t3_suites_trimestres.sql", "releve_ro_role.sql", "flow_wip_flow_weekly.sql", "mothra_reach_declarations.sql", "flow_slice2_views.sql", "mothra_contests.sql", "flow_wip_flow_weekly_started_exits.sql", "flow_app_views.sql", "flow_drop_app_only_views.sql", "flow_wip_age_monthly.sql", "flow_team_list_filter.sql", "flow_wip_cycle_time_monthly.sql", "mothra_small_numbers.sql", "flow_backlog_before_commitment.sql", "mothra_team_numbers.sql"}   # + 0070, numéro durable d'une équipe (mothra-bigroom-team-labels, R-1114 ; 0069 est à R-1117 ; liste fermée alignée, cas de R-20261116-09) ; + 0069, backlog before the commitment point (R-1117 ; closed list aligned, R-20261116-09) ; + 0068, réglage du masquage des petits nombres (masking-optional, tâche 7.1, R-825 ; liste fermée alignée, cas de R-20261116-09) ; + 0067, temps de cycle et travail en cours par mois (mothra-conviction-wip-cycle-time, R-828 ; renumérotée de 0066 à 0067 ; liste fermée alignée, cas de R-20261116-09) ; + 0066, liste des équipes limitée aux tickets conservés (jira-flow-team-list-filter, R-833 ; liste fermée alignée, cas de R-20261116-09) ; + 0065, âge du travail en cours par mois (mothra-conviction-wip-age ; liste fermée alignée, cas de R-20261116-09) ; + 0063 et 0064, vues de l'application puis retrait des vues de flow qu'elle seule lisait (masking-optional, tâches 1.1, 5.1 et 5.3 ; liste fermée alignée, cas de R-20261116-09) ; + 0062, aucune sortie sans démarrage (mothra-conviction-wip-age, R-20261222-115 ; liste fermée alignée, cas de R-20261116-09) ; + 0060 et 0061, vues puis contestations de mothra-slice-2 (liste fermée alignée, cas de R-20261116-09) ; + 0059, les déclarations de portée par release (mothra-reach-by-release ; liste fermée alignée, cas de R-20261116-09) ; + 0058, l'entrée et la sortie du travail en cours (mothra-conviction-wip-age, tâche 5.1 ; liste fermée alignée, cas de R-20261116-09) ; + 0057, rôle de relevé en lecture seule (guard-delegation-colima-pinned-shape, tâche 2.6 ; liste fermée alignée, cas de R-20261116-09) ; + 0056, suites de trimestres voisins de T3 (R-20261122-21 ; numéro 0056, la 0055 étant celle de golem/verrou-projet-interdit, R-20261219-15 ; liste fermée alignée, cas de R-20261116-09) ; + 0055, le verrou du projet interdit (change jira-flow-forbidden-project-lock ; liste fermée alignée, cas de R-20261116-09) ; + 0054, retrait du cycle de huit semaines (mothra-cycle-preparation-removal, tâche 5.1 ; liste fermée alignée, cas de R-20261116-09) ; + 0053, plan d'événements du Big Room (mothra-bigroom-event-plan ; numéro 0053 sans trou ; liste fermée alignée, cas de R-20261116-09) ; + 0052, organisation du Big Room : produits, value streams, rattachements (mothra-bigroom-release-calendar, besoin 1b ; numéro 0052 sans trou ; liste fermée alignée, cas de R-20261116-09) ; + 0051, calendrier des releases du Big Room (mothra-bigroom-release-calendar ; numéro 0051 sans trou, R-20261213-37 ; liste fermée alignée, cas de R-20261116-09) ; + 0050, l'année groupée du débit depuis les trimestres (R-20261126-111 ; liste fermée alignée, cas de R-20261116-09) ; + 0049, la vue de l'attente de gouvernance des epics (conviction 2, tâche 3.1 ; liste fermée alignée, cas de R-20261116-09) ; + 0048, rôles de colonne du référentiel (R-20261124-60 ; liste fermée alignée, cas de R-20261116-09) ; + 0047, lot A2 de la page de préparation d'un cycle (tâche 38.1 ; liste fermée alignée, cas de R-20261116-09) ; + 0046, garde d'unicité d'A1q (D19, tâche 30.3 ; liste fermée alignée, cas de R-20261116-09) ; + 0044 et 0045, correction de D2 (D19, tâches 27.1 et 27.2 ; liste fermée alignée, cas de R-20261116-09) ; + 0043, EXECUTE retiré à PUBLIC sur la fonction sans accent de knowledge (R-20261122-06 ; liste fermée alignée, cas de R-20261116-09) ; + 0042, EXECUTE retiré à PUBLIC sur la fonction trigger de cases (R-20261120-02 ; liste fermée alignée, cas de R-20261116-09) ; + rôles des utilisateurs de Mothra (#714, 3.1, R-20261116-09) ; + 0040, trois trimestres clos (R-20261114-49) ; + 0039, rôle propre à Mothra (R-20261107-26 décision 3 (a), A-80) ; + 0038, 22.1 (R-20261105-30, R-20261106-52) ; + 0037, 22.1 (R-20261106-39) ; + 0036, R-20261106-22 et R-20261106-23 ; + masquage, groupe 6 (R-144, 0035) ; + jira-delivery-fields, R-20261102-16 à -36 ; 0034, R-20261102-51 (liste fermée des migrations suivantes, étendue comme pour 0032 et 0033)   # masking-sums (R-144) vient juste après, sans trou
        self.assertEqual(numeros[nom], max(n for k, n in numeros.items() if k not in suivantes))
        self.assertEqual(sorted(numeros.values()), list(range(1, len(numeros) + 1)))
        self.assertEqual(numeros[nom], numeros["flow_version_photo_views.sql"] + 1)


class AvecBase(unittest.TestCase):
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie

    def ticket(self, c, cle):
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at) "
                  "VALUES (%s, 'PROJ', 'Bug', 'Closed', 'Done', now(), now())", (cle,))
        c.execute("RESET ROLE")

    def test_colonnes_nulles_de_types_date_et_boolean(self):
        c = self.conn()
        lignes = c.execute("SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_schema = 'flow' "
                           "AND table_name = 'issue_current_versions' AND column_name IN ('release_date', 'released') ORDER BY column_name").fetchall()
        self.assertEqual(lignes, [("release_date", "date", "YES"), ("released", "boolean", "YES")])

    def test_ligne_sans_attributs_garde_des_valeurs_nulles(self):
        c = self.conn()
        self.ticket(c, "PROJ-1")
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issue_current_versions (issue_key, kind, name) VALUES ('PROJ-1', 'fix', %s)", (SECRET,))
        self.assertEqual(c.execute("SELECT release_date, released FROM flow.issue_current_versions").fetchone(), (None, None))
        c.execute("UPDATE flow.issue_current_versions SET release_date = %s, released = TRUE", (dt.date(2029, 7, 14),))
        self.assertEqual(c.execute("SELECT release_date, released FROM flow.issue_current_versions").fetchone(), (dt.date(2029, 7, 14), True))
        c.execute("RESET ROLE")

    def test_droits_inchanges_aucun_autre_role_ne_lit_les_colonnes(self):
        c = self.conn()
        for role in ("pmzilla_flow_views", "pmzilla_quality_views", "pmzilla_flow_ro"):
            self.assertFalse(self.essaie(c, role, "SELECT release_date, released FROM flow.issue_current_versions"), role)
        self.assertTrue(self.essaie(c, "pmzilla_flow", "SELECT release_date, released FROM flow.issue_current_versions"))

    def test_suppression_en_cascade_du_ticket(self):
        c = self.conn()
        self.ticket(c, "PROJ-1")
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issue_current_versions (issue_key, kind, name, release_date, released) "
                  "VALUES ('PROJ-1', 'fix', %s, %s, TRUE)", (SECRET, dt.date(2029, 7, 14)))
        c.execute("DELETE FROM flow.issues WHERE key = 'PROJ-1'")
        self.assertEqual(c.execute("SELECT count(*) FROM flow.issue_current_versions").fetchone()[0], 0)
        c.execute("RESET ROLE")


if __name__ == "__main__":
    unittest.main()
