"""
Tests de la migration des rôles des utilisateurs de Mothra (#714, tâche 3.1 ; décision L2, R-20261112-42, R-20261116-23).

    bash tools/dbtest.sh db        (passe de l'auteur : les modules de tests/db ne sont pas lancés par une session)

La migration est repérée par son suffixe, jamais par son numéro (modèle : test_flow_trois_trimestres_clos.py). Les tests sans base (classe
SansBase) tournent toujours. Les autres utilisent une base jetable pmzilla_test_<hex> migrée jusqu'à la migration précédente, garnie d'un
utilisateur par ancien rôle et d'une entrée de seuil, puis migrée : sauts sans base disponible (DBTEST_PORT). Données inventées : identifiants
pseudonymes, aucune donnée réelle.
"""
import contextlib
import re
import secrets
import unittest

import test_db as base          # noqa: E402
from test_db import db          # noqa: E402

try:
    import psycopg
    from psycopg import errors
except ImportError:             # pragma: no cover : psycopg est toujours fourni par le lanceur
    psycopg = None

SUFFIXE = "_mothra_user_roles.sql"
ROLE = "pmzilla_mothra"
CODES_DE_ROLE = ("agile_lead", "management", "author", "reviewer", "admin")
AUTRES_ROLES = ("pmzilla_flow_views", "pmzilla_quality_views", "pmzilla_flow", "pmzilla_mothra_views")
EMPREINTE = "b" * 64


def la_migration():
    candidats = [m for m in db.lister_migrations() if m.nom.endswith(SUFFIXE)]
    return candidats[0] if len(candidats) == 1 else None


def sans_commentaires(texte):
    return re.sub(r"--[^\n]*", "", texte)


class SansBase(unittest.TestCase):
    def texte(self):
        migration = la_migration()
        self.assertIsNotNone(migration, f"une seule migration *{SUFFIXE} est attendue")
        return migration.chemin.read_text(encoding="utf-8")

    def code(self):
        return " ".join(sans_commentaires(self.texte()).split())

    def test_premiere_ligne_et_suite_continue(self):
        migrations = db.lister_migrations()
        self.assertRegex(self.texte().splitlines()[0], r"^-- Schéma touché : mothra")
        self.assertEqual([m.numero for m in migrations], list(range(1, len(migrations) + 1)))

    def test_la_table_des_roles_a_les_cinq_codes_une_cle_et_une_cascade(self):
        code = self.code()
        self.assertRegex(code, r"CREATE TABLE mothra\.user_roles")
        self.assertRegex(code, r"PRIMARY KEY \(user_id, role\)")
        self.assertRegex(code, r"REFERENCES mothra\.users \(id\) ON DELETE CASCADE")
        for role in CODES_DE_ROLE:
            self.assertIn(f"'{role}'", code)
        self.assertRegex(code, r"CREATE UNIQUE INDEX \w+ ON mothra\.user_roles \(role\) WHERE role = 'admin'")

    def test_la_migration_ne_donne_aucun_role_en_plus(self):
        code = self.code()
        self.assertRegex(code, r"INSERT INTO mothra\.user_roles \(user_id, role\) SELECT id, role FROM mothra\.users")
        self.assertEqual(len(re.findall(r"INSERT INTO mothra\.user_roles", code)), 1)
        self.assertNotRegex(code, r"(?i)INSERT INTO mothra\.user_roles[^;]*VALUES")
        self.assertRegex(code, r"ALTER TABLE mothra\.users DROP COLUMN role")
        self.assertLess(code.index("INSERT INTO mothra.user_roles"), code.index("DROP COLUMN role"))

    def test_le_declencheur_protege_l_administrateur(self):
        code = self.code()
        self.assertRegex(code, r"BEFORE DELETE ON mothra\.users")
        self.assertIn("ADMIN_PROTECTED", code)

    def test_le_role_de_l_auteur_du_seuil_est_obligatoire_et_sans_defaut(self):
        code = self.code()
        self.assertRegex(code, r"ALTER TABLE mothra\.threshold_history ADD COLUMN set_by_role text NOT NULL DEFAULT 'not_recorded'")
        self.assertRegex(code, r"CHECK \(set_by_role IN \('author', 'not_recorded'\)\)")
        self.assertRegex(code, r"ALTER COLUMN set_by_role DROP DEFAULT")
        self.assertLess(code.index("ADD COLUMN set_by_role"), code.index("ALTER COLUMN set_by_role DROP DEFAULT"))

    def test_les_droits_sont_select_insert_delete_sans_update(self):
        code = self.code()
        accordes = re.findall(r"GRANT ([A-Z, ]+) ON mothra\.user_roles TO ([\w, ]+);", code)
        self.assertEqual(len(accordes), 1)
        droits, destinataires = accordes[0]
        self.assertEqual({d.strip() for d in droits.split(",")}, {"SELECT", "INSERT", "DELETE"})
        self.assertEqual(destinataires.strip(), ROLE)
        self.assertNotRegex(code, r"(?i)GRANT[^;]*\b(UPDATE|ALL)\b[^;]*user_roles")
        self.assertNotRegex(code, r"(?i)DROP\s+ROLE|ALTER\s+ROLE|PASSWORD")


class RolesMigres(unittest.TestCase):
    """Base jetable migrée jusqu'à la migration précédente, garnie, puis migrée."""

    def setUp(self):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        self.assertIsNotNone(la_migration(), f"une seule migration *{SUFFIXE} est attendue")
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.url = base.url_vers(self.nom_base)
        self.ouvertes = []
        toutes = db.lister_migrations(db.DOSSIER_MIGRATIONS)
        c = self.conn()
        db.migrer(c, [m for m in toutes if not m.nom.endswith(SUFFIXE)])
        c.commit()
        # Avant : un utilisateur par ancien rôle, une fiche, une version figée, une entrée de seuil (sous le propriétaire).
        c.execute("SET ROLE pmzilla_owner")
        c.execute("INSERT INTO mothra.users (id, role) VALUES ('ancien-author', 'author'), ('ancien-reviewer', 'reviewer')")
        c.execute("INSERT INTO mothra.sheets (kind, created_by) VALUES ('h5', 'ancien-author')")
        c.execute("INSERT INTO mothra.published_versions (sheet_id, version, content, fingerprint, published_by) "
                  "VALUES (1, 1, '{}', %s, 'ancien-author')", (EMPREINTE,))
        c.execute("INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by) VALUES ('t1', 1.5, '2026-10-28', 'ancien-author')")
        c.execute("RESET ROLE")
        c.commit()
        db.migrer(c, toutes)
        c.commit()

    def _supprimer(self):
        for c in self.ouvertes:
            with contextlib.suppress(Exception):
                c.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        self.admin.close()

    def conn(self):
        c = db.connect(self.url, password=base.MOT_DE_PASSE)
        self.ouvertes.append(c)
        return c

    def execute(self, c, role, sql, params=None):
        with c.transaction():
            c.execute(f"SET LOCAL ROLE {role}")
            return c.execute(sql, params)

    def refuse(self, c, role, sql, params=None, erreur=errors.InsufficientPrivilege):
        with self.assertRaises(erreur, msg=sql) as ctx:
            self.execute(c, role, sql, params)
        return ctx.exception

    def test_chaque_ancien_role_passe_tel_quel_et_rien_n_est_ajoute(self):
        c = self.conn()
        lignes = set(c.execute("SELECT user_id, role FROM mothra.user_roles").fetchall())
        self.assertEqual(lignes, {("ancien-author", "author"), ("ancien-reviewer", "reviewer")})
        self.assertEqual(c.execute("SELECT count(*) FROM mothra.user_roles WHERE role NOT IN ('author', 'reviewer')").fetchone()[0], 0)

    def test_l_ancienne_colonne_de_role_n_existe_plus(self):
        c = self.conn()
        colonnes = {r[0] for r in c.execute("SELECT column_name FROM information_schema.columns "
                                            "WHERE table_schema = 'mothra' AND table_name = 'users'").fetchall()}
        self.assertEqual(colonnes, {"id", "created_at", "last_active_at"})

    def test_un_code_de_role_inconnu_est_refuse(self):
        c = self.conn()
        self.refuse(c, ROLE, "INSERT INTO mothra.user_roles (user_id, role) VALUES ('ancien-author', 'root')", erreur=errors.CheckViolation)

    def test_un_second_administrateur_est_refuse(self):
        c = self.conn()
        self.execute(c, ROLE, "INSERT INTO mothra.users (id) VALUES ('admin-a'), ('admin-b')")
        self.execute(c, ROLE, "INSERT INTO mothra.user_roles (user_id, role) VALUES ('admin-a', 'admin')")
        self.refuse(c, ROLE, "INSERT INTO mothra.user_roles (user_id, role) VALUES ('admin-b', 'admin')", erreur=errors.UniqueViolation)
        # le rôle admin se cumule avec un autre rôle du même utilisateur (R-20261115-86 (a))
        self.execute(c, ROLE, "INSERT INTO mothra.user_roles (user_id, role) VALUES ('admin-a', 'author')")

    def test_l_utilisateur_qui_detient_admin_ne_peut_pas_etre_supprime(self):
        c = self.conn()
        self.execute(c, ROLE, "INSERT INTO mothra.users (id) VALUES ('admin-a')")
        self.execute(c, ROLE, "INSERT INTO mothra.user_roles (user_id, role) VALUES ('admin-a', 'admin')")
        erreur = self.refuse(c, ROLE, "DELETE FROM mothra.users WHERE id = 'admin-a'", erreur=errors.RaiseException)
        self.assertIn("ADMIN_PROTECTED", str(erreur))
        self.assertEqual(c.execute("SELECT count(*) FROM mothra.users WHERE id = 'admin-a'").fetchone()[0], 1)
        # même sous le propriétaire : le déclencheur vaut pour tout appelant
        with self.assertRaises(errors.RaiseException):
            self.execute(c, "pmzilla_owner", "DELETE FROM mothra.users WHERE id = 'admin-a'")

    def test_un_autre_utilisateur_est_supprime_avec_ses_roles_et_la_version_figee_reste(self):
        c = self.conn()
        self.execute(c, ROLE, "DELETE FROM mothra.users WHERE id = 'ancien-author'")
        self.assertEqual(c.execute("SELECT count(*) FROM mothra.user_roles WHERE user_id = 'ancien-author'").fetchone()[0], 0)
        self.assertEqual(c.execute("SELECT count(*) FROM mothra.user_roles WHERE user_id = 'ancien-reviewer'").fetchone()[0], 1)
        self.assertEqual(c.execute("SELECT count(*), min(published_by) FROM mothra.published_versions").fetchone(), (1, "ancien-author"))
        self.assertEqual(c.execute("SELECT count(*) FROM mothra.threshold_history").fetchone()[0], 1)

    def test_le_role_de_l_auteur_du_seuil_existant_est_not_recorded_et_la_colonne_est_obligatoire(self):
        c = self.conn()
        self.assertEqual(c.execute("SELECT set_by_role FROM mothra.threshold_history WHERE threshold_code = 't1'").fetchone()[0], "not_recorded")
        colonne = c.execute("SELECT is_nullable, column_default FROM information_schema.columns "
                            "WHERE table_schema = 'mothra' AND table_name = 'threshold_history' AND column_name = 'set_by_role'").fetchone()
        self.assertEqual(colonne, ("NO", None))
        self.refuse(c, ROLE, "INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by) VALUES ('t2', 1, '2026-10-29', 'u1')",
                    erreur=errors.NotNullViolation)
        self.refuse(c, ROLE, "INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by, set_by_role) "
                             "VALUES ('t2', 1, '2026-10-29', 'u1', 'admin')", erreur=errors.CheckViolation)
        for valeur in ("author", "not_recorded"):
            self.execute(c, ROLE, "INSERT INTO mothra.threshold_history (threshold_code, value, set_on, set_by, set_by_role) "
                                  "VALUES ('t2', 1, '2026-10-29', 'u1', %s)", (valeur,))
        self.refuse(c, ROLE, "UPDATE mothra.threshold_history SET set_by_role = 'author'")      # ligne figée : ni UPDATE ni DELETE

    def test_le_role_de_stockage_lit_ajoute_et_retire_les_roles_sans_les_modifier(self):
        c = self.conn()
        for droit, attendu in (("SELECT", True), ("INSERT", True), ("DELETE", True), ("UPDATE", False), ("TRUNCATE", False), ("REFERENCES", False)):
            self.assertEqual(c.execute("SELECT has_table_privilege(%s, 'mothra.user_roles', %s)", (ROLE, droit)).fetchone()[0], attendu, droit)
        self.refuse(c, ROLE, "UPDATE mothra.user_roles SET role = 'reviewer'")
        self.execute(c, ROLE, "DELETE FROM mothra.user_roles WHERE user_id = 'ancien-reviewer'")
        self.execute(c, ROLE, "INSERT INTO mothra.user_roles (user_id, role) VALUES ('ancien-reviewer', 'agile_lead')")

    def test_aucun_autre_role_n_a_de_droit_sur_la_table_des_roles(self):
        c = self.conn()
        for role in AUTRES_ROLES:
            existe = c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
            if existe is None:
                continue
            for droit in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                self.assertFalse(c.execute("SELECT has_table_privilege(%s, 'mothra.user_roles', %s)", (role, droit)).fetchone()[0],
                                 f"{role} {droit}")
        public = c.execute("SELECT has_table_privilege('public', 'mothra.user_roles', 'SELECT')").fetchone()[0]
        self.assertFalse(public)


if __name__ == "__main__":
    unittest.main()
