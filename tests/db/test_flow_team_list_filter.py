"""Liste des équipes flow.v_teams limitée aux équipes ayant un ticket conservé (change jira-flow-team-list-filter, R-833).

    uv run --with "psycopg[binary]" --with pyyaml python -m unittest discover -s tests/db -v

SansBase lit la migration ; les autres classes utilisent la base jetable (bash tools/dbtest.sh db), sautées sans elle. La migration est
retrouvée par sa description (flow_team_list_filter), pas par son numéro. Équipes et clés inventées ; SUPX est le projet interdit fictif.
"""
import re
import unittest

import test_db as base                             # noqa: E402,F401
from test_db import db                             # noqa: E402
import test_verrou_projet_interdit as verrou       # noqa: E402

SUFFIXE = "_flow_team_list_filter.sql"
VUE = "flow.v_teams"
ROLE = "pmzilla_flow_views"
AUTRES_ROLES = ("pmzilla_flow_ro", "pmzilla_flow", "pmzilla_quality_views", "pmzilla_cases", "pmzilla_knowledge_ro", "pmzilla_mothra_views")


def migrations_du_filtre():
    return [m for m in db.lister_migrations() if m.nom.endswith(SUFFIXE)]


class SansBase(unittest.TestCase):
    def test_une_seule_vue_sans_droit_ni_donnee_et_le_filtre_du_verrou_sur_chaque_table_brute(self):
        candidats = migrations_du_filtre()
        self.assertEqual(len(candidats), 1, f"une migration *{SUFFIXE} est attendue")
        texte = candidats[0].chemin.read_text(encoding="utf-8")
        code = verrou.sans_commentaires(texte)
        self.assertEqual(re.findall(r"(?i)\bCREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+([a-z_.]+)", code), [VUE])
        self.assertNotRegex(code, r"(?i)\b(GRANT|REVOKE)\b")
        self.assertNotRegex(code, r"(?im)^\s*(DELETE\b|UPDATE\b|TRUNCATE\b|INSERT\s+INTO\b|COPY\b)")
        self.assertNotRegex(code, r"(?i)\bSUPX\b")
        brutes = verrou.tables_brutes_filtrees(verrou.migration_du_verrou().chemin.read_text(encoding="utf-8"))
        self.assertEqual(verrou.lectures_nues(texte, brutes), [])


class Aide(verrou.AvecReglages):
    """Base jetable non migrée, liste interdite `SUPX` ; chaque test migre jusqu'où il veut."""

    def migration(self):
        candidats = migrations_du_filtre()
        self.assertEqual(len(candidats), 1, f"une migration *{SUFFIXE} est attendue")
        return candidats[0]

    def migrer_tout(self):
        db.migrer(self.conn, self.migrations())
        self.conn.commit()

    def migrer_avant(self):
        numero = self.migration().numero
        db.migrer(self.conn, [m for m in self.migrations() if m.numero < numero])
        self.conn.commit()

    def equipe(self, nom, type_=None):
        self.conn.execute("SET ROLE pmzilla_flow")
        ident = self.conn.execute("INSERT INTO flow.teams (name, team_type) VALUES (%s, %s) RETURNING id", (nom, type_)).fetchone()[0]
        self.conn.execute("RESET ROLE")
        self.conn.commit()
        return ident

    def tickets(self, cles, equipes, projet=None, sorti=False):
        """Tickets `cles`, portés par les équipes `equipes` (la première est celle du ticket, dans l'ordre des positions)."""
        c = self.conn
        c.execute("SET ROLE pmzilla_flow")
        for cle in cles:
            c.execute("INSERT INTO flow.issues (key, project, type, status, created_at, updated_at, team_id, out_of_export_at) "
                      "VALUES (%s, %s, 'Story', 'Open', now(), now(), %s, CASE WHEN %s THEN now() END)",
                      (cle, projet or cle.rsplit("-", 1)[0], equipes[0], sorti))
            for position, ident in enumerate(equipes, start=1):
                c.execute("INSERT INTO flow.issue_teams (issue_key, team_id, position) VALUES (%s, %s, %s)", (cle, ident, position))
        c.execute("RESET ROLE")
        c.commit()

    def lignes(self):
        """[(équipe, type, tickets)] triées, lues sous le rôle des vues."""
        self.conn.rollback()
        self.conn.execute(f"SET ROLE {ROLE}")
        try:
            return self.conn.execute(f"SELECT team, team_type, tickets FROM {VUE} ORDER BY team").fetchall()
        finally:
            self.conn.rollback()

    def comptes(self):
        lignes = self.lignes()
        self.assertEqual(len(lignes), len({ligne[0] for ligne in lignes}), "une ligne par équipe au plus")
        return {nom: compte for nom, _, compte in lignes}

    def cles(self, projet, debut, nombre):
        return [f"{projet}-{i}" for i in range(debut, debut + nombre)]


class ListeDesEquipes(Aide):
    def setUp(self):
        super().setUp()
        self.migrer_tout()

    def test_equipe_du_projet_interdit(self):
        self.tickets(self.cles("SUPX", 1, 12), [self.equipe("Équipe SUPX")])
        self.tickets(self.cles("PROJ", 1, 10), [self.equipe("Alpha")])
        self.assertEqual(self.comptes(), {"Alpha": 10})

    def test_equipe_sans_aucun_ticket(self):
        self.equipe("Gamma")
        self.tickets(self.cles("PROJ", 1, 10), [self.equipe("Alpha")])
        self.assertNotIn("Gamma", self.comptes())

    def test_equipe_aux_deux_sortes_de_tickets(self):
        beta = self.equipe("Beta")
        self.tickets(self.cles("SUPX", 1, 6), [beta])
        self.tickets(self.cles("PROJ", 1, 7), [beta])
        self.assertEqual(self.comptes(), {"Beta": 7})

    def test_ticket_porte_par_deux_equipes(self):
        self.tickets(["PROJ-1"], [self.equipe("Delta"), self.equipe("Epsilon")])
        self.assertEqual(self.comptes(), {"Delta": None, "Epsilon": None})

    def test_cle_en_minuscules(self):
        self.tickets(["supx-3"], [self.equipe("Zeta")], projet="supx")
        self.assertNotIn("Zeta", self.comptes())

    def test_cle_conservee_dans_un_projet_interdit(self):
        self.tickets(["PROJ-40"], [self.equipe("Eta")], projet="SUPX")
        self.assertNotIn("Eta", self.comptes())

    def test_tickets_interdits_supprimes_ensuite(self):
        self.tickets(self.cles("SUPX", 1, 12), [self.equipe("Équipe SUPX")])
        self.conn.execute("SET ROLE pmzilla_flow")
        self.conn.execute("DELETE FROM flow.issues WHERE project = 'SUPX'")
        self.conn.execute("RESET ROLE")
        self.conn.commit()
        self.assertEqual(self.conn.execute("SELECT count(*) FROM flow.teams WHERE name = 'Équipe SUPX'").fetchone()[0], 1)
        self.assertNotIn("Équipe SUPX", self.comptes())

    def test_petit_compte_et_tickets_sortis_se_ressemblent(self):
        """Masquage sous 5 : 3 tickets dans l'export et 2 tickets sortis donnent la même cellule nulle, jamais un zéro."""
        self.tickets(self.cles("PROJ", 1, 3), [self.equipe("Theta")])
        self.tickets(self.cles("PROJ", 4, 2), [self.equipe("Iota")], sorti=True)
        self.assertEqual(self.lignes(), [("Iota", None, None), ("Theta", None, None)])

    def test_liste_interdite_vide_aucune_ligne(self):
        self.tickets(self.cles("PROJ", 1, 10), [self.equipe("Alpha")])
        self.conn.execute("SET ROLE pmzilla_flow")
        self.conn.execute("DELETE FROM flow.forbidden_projects")
        self.conn.execute("RESET ROLE")
        self.conn.commit()
        self.assertEqual(self.lignes(), [])


class AvantEtApresLaMigration(Aide):
    def test_avant_la_migration_l_equipe_interdite_est_listee_puis_ne_l_est_plus(self):
        self.migrer_avant()
        self.tickets(self.cles("SUPX", 1, 12), [self.equipe("Équipe SUPX")])
        self.assertEqual(self.lignes(), [("Équipe SUPX", None, None)])
        self.migrer_tout()
        self.assertEqual(self.lignes(), [])

    def test_comptes_inchanges_quand_chaque_equipe_porte_un_ticket_conserve(self):
        self.migrer_avant()
        alpha, beta = self.equipe("Alpha", "Development Team"), self.equipe("Beta")
        self.tickets(self.cles("PROJ", 1, 10), [alpha])
        self.tickets(self.cles("PROJ", 11, 2), [beta])
        self.tickets(self.cles("PROJ", 13, 5), [self.equipe("Theta"), alpha])
        self.tickets(self.cles("PROJ", 18, 2), [self.equipe("Iota")], sorti=True)
        avant = self.lignes()
        self.assertEqual([ligne[0] for ligne in avant], ["Alpha", "Beta", "Iota", "Theta"])
        self.migrer_tout()
        self.assertEqual(self.lignes(), avant)

    def droits(self):
        """(rôle, droit) de chaque rôle pmzilla_ sur la vue, et ses colonnes dans l'ordre."""
        self.conn.rollback()
        droits = {(r, d) for r, d in self.conn.execute(
            "SELECT r.rolname, d FROM pg_roles r CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE']) d "
            "WHERE r.rolname LIKE 'pmzilla%%' AND has_table_privilege(r.rolname, 'flow.v_teams', d)")}
        colonnes = [r[0] for r in self.conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = 'flow' AND table_name = 'v_teams' "
            "ORDER BY ordinal_position")]
        self.conn.rollback()
        return droits, colonnes

    def test_droits_et_colonnes_inchanges(self):
        self.migrer_avant()
        avant = self.droits()
        self.migrer_tout()
        droits, colonnes = self.droits()
        self.assertEqual((droits, colonnes), avant)
        self.assertEqual(colonnes, ["team", "team_type", "tickets"])
        self.assertIn((ROLE, "SELECT"), droits)
        for role in AUTRES_ROLES:
            self.assertFalse({d for r, d in droits if r == role}, role)
        self.assertFalse([d for r, d in droits if r == ROLE and d != "SELECT"])


if __name__ == "__main__":
    unittest.main()
