"""
Les vues de l'application (schéma flow_app) contre une base jetable (change masking-optional, conception D1, D2, D11, tâches 1.1 et 1.2).

    bash tools/dbtest.sh db        (passe du dbtest : base jetable, données inventées ; les modules de tests/db ne sont pas lancés par une session)

La lecture statique de la migration est dans tests/flow_views/test_flow_app_migration_statique.py. Ici : les droits, les comptes sous cinq rendus
tels quels, l'égalité avec les cellules montrées de flow, le verrou du projet interdit, la vue hebdomadaire (dont le ticket fermé sans départ).
Reprend les cas de calcul de test_flow_wip_flow_weekly.py, que le retrait de la vue de flow supprime. Données inventées. Remplace : ces cas.
Retrait : permanent tant que flow_app existe.
"""
import json
import unittest
from datetime import timedelta
from pathlib import Path

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402

CONTRAT = Path(__file__).resolve().parents[2] / "contrats" / "vues.json"
VUES = [v["name"] for v in json.loads(CONTRAT.read_text(encoding="utf-8"))["views"]]
ROLE = "pmzilla_mothra_views"
AUTRES_ROLES = ("pmzilla_flow", "pmzilla_flow_ro", "pmzilla_flow_views", "pmzilla_quality", "pmzilla_quality_ro", "pmzilla_quality_views",
                "pmzilla_knowledge", "pmzilla_knowledge_ro", "pmzilla_cases", "pmzilla_cases_ro", "pmzilla_mothra", "pmzilla_releve_ro")
AJOUTS = {"v_team_unplanned_share": ["defects_done", "defects_with_team"]}   # exception fermée (masking-optional D13) : en fin de ligne, flow_app seul
HEURE = timedelta(hours=12)
DEF, IMPL, FINI = "S-def", "S-impl", "S-fini"
FAIT, NON_FAIT = "S-fait", "S-rejet"


class AvecBase(unittest.TestCase):
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie
    jeu = fs.SchemaFlow.jeu

    def lignes(self, c, sql, role=ROLE):
        c.commit()
        c.execute(f"SET ROLE {role}")
        try:
            return c.execute(sql).fetchall()
        finally:
            c.execute("RESET ROLE")


class Droits(AvecBase):
    def test_seul_le_role_de_l_application_lit_flow_app(self):
        c = self.conn()
        for vue in VUES:
            with self.subTest(vue=vue):
                self.assertTrue(self.essaie(c, ROLE, f"SELECT * FROM flow_app.{vue}"))
                for role in AUTRES_ROLES:
                    self.assertFalse(self.essaie(c, role, f"SELECT * FROM flow_app.{vue}"), role)

    def test_le_role_de_l_application_ne_lit_plus_aucune_vue_de_flow(self):
        c = self.conn()
        vues = [r[0] for r in c.execute("SELECT table_name FROM information_schema.views WHERE table_schema = 'flow'").fetchall()]
        self.assertIn("v_team_status", vues)
        for vue in vues:
            with self.subTest(vue=vue):
                self.assertFalse(self.essaie(c, ROLE, f"SELECT * FROM flow.{vue}"))

    def test_couper_les_roles_des_sessions_ne_change_rien_a_l_application(self):
        c = self.conn()
        self.jeu(c)
        avant = sorted(map(str, self.lignes(c, "SELECT * FROM flow_app.v_team_status")))
        for schema in ("flow", "quality"):
            c.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM pmzilla_flow_views, pmzilla_quality_views")
            c.execute(f"REVOKE USAGE ON SCHEMA {schema} FROM pmzilla_flow_views, pmzilla_quality_views")
        c.commit()
        self.assertFalse(self.essaie(c, "pmzilla_flow_views", "SELECT * FROM flow.v_team_status"))
        self.assertEqual(sorted(map(str, self.lignes(c, "SELECT * FROM flow_app.v_team_status"))), avant)
        for vue in VUES:
            self.lignes(c, f"SELECT * FROM flow_app.{vue}")

    def test_aucune_vue_ne_porte_a_la_fois_une_equipe_et_un_compte_d_epics(self):
        c = self.conn()
        colonnes = {}
        for vue, colonne in c.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'flow_app'"):
            colonnes.setdefault(vue, set()).add(colonne)
        for vue, noms in colonnes.items():
            if any("epic" in n or n in ("median_days", "p85_days") for n in noms) or "epic" in vue:
                self.assertNotIn("team", noms, vue)


class Comptes(AvecBase):
    def test_un_compte_de_deux_est_rendu_tel_quel_alors_que_flow_le_masque(self):
        c = self.conn()
        self.jeu(c)
        total = "SELECT team, sum(tickets)::int, count(tickets)::int, count(*)::int FROM {} WHERE team = %s GROUP BY team"
        app = dict((l[0], l[1]) for l in self.lignes(c, "SELECT team, sum(tickets)::int FROM flow_app.v_team_status GROUP BY team"))
        self.assertEqual(app, {"Alpha": 10, "Beta": 2})
        masquees = self.lignes(c, "SELECT tickets FROM flow.v_team_status WHERE team = 'Beta'", "pmzilla_flow_views")
        self.assertEqual([l[0] for l in masquees], [None], total)

    def test_team_status_counts_no_epic_and_no_initiative(self):
        c = self.conn()
        c.execute("SET ROLE pmzilla_flow")
        team = c.execute("INSERT INTO flow.teams (name) VALUES ('Alpha') RETURNING id").fetchone()[0]
        for i, type_ in enumerate(("Story", "Story", "Epic", "Initiative")):
            c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, team_id) "
                      "VALUES (%s, 'PROJ', %s, 'Open', 'To Do', now() - interval '2 days', now(), %s)", (f"PROJ-{i}", type_, team))
        c.execute("RESET ROLE")
        rows = self.lignes(c, "SELECT team, type, tickets::int FROM flow_app.v_team_status")
        self.assertEqual(rows, [("Alpha", "Story", 2)])

    def test_les_colonnes_sont_celles_des_vues_de_flow(self):
        c = self.conn()
        def colonnes(schema, vue):
            return [r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s "
                                            "ORDER BY ordinal_position", (schema, vue)).fetchall()]
        for vue in VUES:
            attendues = colonnes("flow", vue)
            if attendues:          # trois vues quittent flow dans une migration suivante
                attendues += AJOUTS.get(vue, [])
                self.assertEqual(colonnes("flow_app", vue), attendues, vue)

    def test_liste_des_projets_interdits_vide_aucune_ligne(self):
        c = self.conn()
        self.jeu(c)
        self.assertTrue(self.lignes(c, "SELECT * FROM flow_app.v_team_status"))
        c.execute("SET ROLE pmzilla_flow")
        c.execute("DELETE FROM flow.forbidden_projects")
        c.execute("RESET ROLE")
        for vue in VUES:
            with self.subTest(vue=vue):
                self.assertEqual(self.lignes(c, f"SELECT * FROM flow_app.{vue}"), [])


class CouvertureDesDefauts(AvecBase):
    """masking-optional D13 : les deux comptes de la couverture, sur la ligne du produit de flow_app seulement."""
    VUE = "SELECT team, defects_done, defects_with_team, coverage_percent::float FROM flow_app.v_team_unplanned_share"

    def tickets_finis(self, c, defauts, avec_equipe):
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_unplanned_types (type, kind) VALUES ('S-Defaut', 'defect')")
        equipe = c.execute("INSERT INTO flow.teams (name) VALUES ('Alpha') RETURNING id").fetchone()[0]
        fin = "(date_trunc('quarter', now() AT TIME ZONE 'UTC') - interval '40 days') AT TIME ZONE 'UTC'"
        lignes = [("Story", equipe)] + [("S-Defaut", equipe if i < avec_equipe else None) for i in range(defauts)]
        for i, (type_, sienne) in enumerate(lignes):
            c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, resolved_at, resolution, team_id) "
                      f"VALUES (%s, 'SYN', %s, %s, 'Done', {fin}, {fin}, {fin}, %s, %s)", (f"SYN-{i}", type_, FINI, FAIT, sienne))
        c.execute("RESET ROLE")
        c.commit()
        return {l[0]: tuple(l[1:]) for l in self.lignes(c, self.VUE)}

    def test_comptes_de_la_couverture(self):
        self.assertEqual(self.tickets_finis(self.conn(), 8, 6), {None: (8, 6, 75.0), "Alpha": (None, None, None)})

    def test_trimestre_sans_defaut_fini(self):
        self.assertEqual(self.tickets_finis(self.conn(), 0, 0), {None: (0, 0, None), "Alpha": (None, None, None)})


class VueHebdomadaire(AvecBase):
    def referentiel(self, c):
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.ref_flow_statuses (status, segment, is_committed, is_ready_queue) VALUES "
                  "(%s, 'definition', false, false), (%s, 'implementation', true, false), (%s, 'done', false, false)", (DEF, IMPL, FINI))
        c.execute("INSERT INTO flow.ref_unplanned_types (type, kind) VALUES ('S-Defaut', 'defect')")
        c.execute("INSERT INTO flow.ref_not_done_resolutions (resolution) VALUES (%s)", (NON_FAIT,))
        c.execute("RESET ROLE")
        c.commit()

    def lundi(self, c, avant):
        return c.execute("SELECT ((date_trunc('week', now() AT TIME ZONE 'UTC') - make_interval(weeks => %s)) AT TIME ZONE 'UTC'), "
                         "to_char(date_trunc('week', now() AT TIME ZONE 'UTC') - make_interval(weeks => %s), 'IYYY-\"W\"IW')", (avant, avant)).fetchone()

    def ticket(self, c, cle, cree, pas, resolu=None, resolution=None, type_="S-Histoire"):
        c.execute("SET ROLE pmzilla_flow")
        c.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, resolved_at, resolution) "
                  "VALUES (%s, 'SYN', %s, %s, %s, %s, %s, %s, %s)",
                  (cle, type_, FINI if resolu else IMPL, "Done" if resolu else "In Progress", cree, resolu or pas[-1][0], resolu, resolution))
        for instant, depart, arrivee in pas:
            c.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, %s, %s, %s)", (cle, instant, depart, arrivee))
        c.execute("RESET ROLE")

    def lire(self, c):
        colonnes = ("week", "started_n", "finished_n", "abandoned_n", "defects_started_n")
        return {l[0]: dict(zip(colonnes[1:], l[1:])) for l in self.lignes(c, f"SELECT {', '.join(colonnes)} FROM flow_app.v_wip_flow_weekly")}

    def test_demarre_puis_fini_trois_semaines_apres_compte_une_fois_dans_chacune(self):
        c = self.conn()
        self.referentiel(c)
        debut, e_debut = self.lundi(c, 10)
        fin, e_fin = self.lundi(c, 7)
        for i in range(2):
            t, f = debut + timedelta(days=1) + HEURE, fin + timedelta(days=2) + HEURE
            self.ticket(c, f"S-f-{i}", t - timedelta(days=2), [(t, DEF, IMPL), (f, IMPL, FINI)], resolu=f, resolution=FAIT)
        lignes = self.lire(c)
        self.assertEqual(lignes[e_debut]["started_n"], 2)
        self.assertEqual(lignes[e_fin]["finished_n"], 2)
        self.assertEqual(lignes["pooled_year"]["started_n"], 2)
        self.assertEqual(lignes["pooled_year"]["finished_n"], 2)

    def test_ferme_sans_depart_n_est_ni_demarre_ni_fini_ni_abandonne(self):
        c = self.conn()
        self.referentiel(c)
        lundi, etiquette = self.lundi(c, 8)
        t = lundi + timedelta(days=2) + HEURE
        self.ticket(c, "S-temoin", t - timedelta(days=1), [(t, DEF, IMPL)])
        self.ticket(c, "S-fini-sans-depart", t - timedelta(days=1), [(t, DEF, FINI)], resolu=t, resolution=FAIT)
        self.ticket(c, "S-rejete", t - timedelta(days=1), [(t, DEF, FINI)], resolu=t, resolution=NON_FAIT)
        lignes = self.lire(c)
        self.assertEqual(lignes[etiquette]["started_n"], 1)
        self.assertEqual(lignes["pooled_year"]["finished_n"] or 0, 0)
        self.assertEqual(lignes["pooled_year"]["abandoned_n"] or 0, 0)

    def test_un_defaut_est_compte_avec_les_defauts_et_la_semaine_en_cours_n_est_pas_servie(self):
        c = self.conn()
        self.referentiel(c)
        lundi, etiquette = self.lundi(c, 6)
        t = lundi + timedelta(days=1) + HEURE
        self.ticket(c, "S-d", t - timedelta(days=1), [(t, DEF, IMPL)], type_="S-Defaut")
        lignes = self.lire(c)
        self.assertEqual(lignes[etiquette]["defects_started_n"], 1)
        self.assertEqual(lignes[etiquette]["started_n"] or 0, 0)
        self.assertNotIn(self.lundi(c, 0)[1], lignes)


class WeeklyStartedBeforeExit(AvecBase):
    """WIP-age cases of the removed flow view tests, ported to flow_app: an exit counts only if the item was started first, defects included (R-20261222-115).

    Declared limit: these tests were never seen red. The fix was already in migration 0063 when they were written, and no altered copy of the
    migration was run (author's answer of 23/12). flow_app does not mask: the masking cases of the removed files have no equivalent here.
    """

    referentiel = VueHebdomadaire.referentiel
    lundi = VueHebdomadaire.lundi
    ticket = VueHebdomadaire.ticket
    COLUMNS = ("started_n", "finished_n", "abandoned_n", "defects_started_n", "defects_finished_n", "defects_abandoned_n")

    def read(self, c):
        rows = self.lignes(c, f"SELECT week, {', '.join(self.COLUMNS)} FROM flow_app.v_wip_flow_weekly")
        return {r[0]: dict(zip(self.COLUMNS, r[1:])) for r in rows}

    def items(self, c, prefix, n, path, resolved=None, resolution=None, type_="S-Histoire"):
        for i in range(n):
            self.ticket(c, f"{prefix}-{i}", path[0][0] - timedelta(days=1), path, resolu=resolved, resolution=resolution, type_=type_)

    def test_an_item_closed_without_ever_being_started_is_neither_a_start_nor_an_exit_defects_included(self):
        c = self.conn()
        self.referentiel(c)
        monday, label = self.lundi(c, 7)
        start, end = monday + timedelta(days=1) + HEURE, monday + timedelta(days=2) + HEURE
        for type_, prefix in (("S-Histoire", "S-s"), ("S-Defaut", "S-b")):
            # witnesses, started first: 2 finished and 1 abandoned
            self.items(c, f"{prefix}-done", 2, [(start, DEF, IMPL), (end, IMPL, FINI)], end, FAIT, type_)
            self.items(c, f"{prefix}-dropped", 1, [(start, DEF, IMPL), (end, IMPL, FINI)], end, NON_FAIT, type_)
            # never reached the commitment point: 3 finished and 4 rejected
            self.items(c, f"{prefix}-never-done", 3, [(end, DEF, FINI)], end, FAIT, type_)
            self.items(c, f"{prefix}-never-dropped", 4, [(end, DEF, FINI)], end, NON_FAIT, type_)
        expected = {"started_n": 3, "finished_n": 2, "abandoned_n": 1, "defects_started_n": 3, "defects_finished_n": 2, "defects_abandoned_n": 1}
        rows = self.read(c)
        self.assertEqual(rows[label], expected)
        self.assertEqual(rows["pooled_year"], expected)

    def test_an_item_started_only_after_its_resolution_is_a_start_and_no_exit(self):
        c = self.conn()
        self.referentiel(c)
        monday, label = self.lundi(c, 7)
        end = monday + timedelta(days=1) + HEURE
        restart = end + timedelta(days=1)
        for type_, prefix in (("S-Histoire", "S-s"), ("S-Defaut", "S-b")):
            self.items(c, f"{prefix}-done", 2, [(end, DEF, FINI), (restart, FINI, IMPL)], end, FAIT, type_)
            self.items(c, f"{prefix}-dropped", 1, [(end, DEF, FINI), (restart, FINI, IMPL)], end, NON_FAIT, type_)
        expected = {"started_n": 3, "finished_n": 0, "abandoned_n": 0, "defects_started_n": 3, "defects_finished_n": 0, "defects_abandoned_n": 0}
        self.assertEqual(self.read(c)[label], expected)

    def test_the_start_week_holds_no_exit_and_the_end_week_no_second_start(self):
        c = self.conn()
        self.referentiel(c)
        first, first_label = self.lundi(c, 10)
        last, last_label = self.lundi(c, 7)
        start, end = first + timedelta(days=1) + HEURE, last + timedelta(days=2) + HEURE
        self.items(c, "S-f", 2, [(start, DEF, IMPL), (end, IMPL, FINI)], end, FAIT)
        rows = self.read(c)
        self.assertEqual((rows[first_label]["started_n"], rows[first_label]["finished_n"]), (2, 0))
        self.assertEqual((rows[last_label]["started_n"], rows[last_label]["finished_n"]), (0, 2))


if __name__ == "__main__":
    unittest.main()
