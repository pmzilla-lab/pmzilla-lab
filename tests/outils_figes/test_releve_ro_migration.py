"""
Migration du rôle de lecture pmzilla_releve_ro (change guard-delegation-colima-pinned-shape, tâche 2.6 ; design D6, H-3, H-10, H-20). Écrits AVANT le code, depuis la spec seule.
Le numéro est celui qui suit 0056 : 0057 (0055 et 0056 sont les migrations de l'auteur ; 0056 n'est pas encore dans main). La migration est écrite dans la branche, jamais appliquée par une
session ; ces cas la lisent (niveau fichier) et la jouent sur la base jetable (niveau B : `bash tools/ci_local.sh run --index outils_figes` ; sans base jetable, la garde commune saute
les cas avec base, jamais lancés sur la vraie base). Complète test_releve_forme_base.py (existence du rôle, aucune écriture, schéma quality fermé) sans le répéter : ici le numéro,
le texte (aucun droit d'écriture, aucun jeton) et le filtre des projets interdits.
Données inventées ; aucune valeur réelle.
Remplace : rien. Retrait : permanent tant que le rôle existe.
"""
import re
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tests" / "db"))
sys.path.insert(0, str(RACINE / "tools"))
import test_db as base  # noqa: E402
from test_db import db  # noqa: E402
from test_releve_forme_base import AvecBaseJetable  # noqa: E402

MIGRATIONS = RACINE / "db" / "migrations"


def fichier_migration():
    trouves = sorted(MIGRATIONS.glob("*_releve_ro_role.sql"))
    return trouves


class Fichier(unittest.TestCase):
    def test_une_seule_migration_du_role_numero_0057_apres_0056(self):
        trouves = fichier_migration()
        self.assertEqual([p.name for p in trouves], ["0057_releve_ro_role.sql"], trouves)
        numeros = sorted(int(p.name[:4]) for p in MIGRATIONS.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        self.assertEqual(numeros.count(57), 1)
        self.assertIn(56, numeros)                              # 0057 suit 0056 ; la place 0057 est protégée, les numéros suivants (0058 : spec mothra-conviction-wip-age) restent libres

    def test_le_texte_ne_donne_aucun_droit_d_ecriture_ni_sur_quality_ni_a_public(self):
        trouves = fichier_migration()
        self.assertTrue(trouves, "migration absente")
        texte = re.sub(r"--[^\n]*", "", trouves[0].read_text(encoding="utf-8"))     # les commentaires ne comptent pas
        self.assertIn("pmzilla_releve_ro", texte)
        for grant in re.findall(r"GRANT\s+(.*?)\s+ON\b", texte, flags=re.I | re.S):
            self.assertRegex(grant.strip(), r"^(SELECT|USAGE|CONNECT)(\s*,\s*(SELECT|USAGE|CONNECT))*$", grant)
        self.assertNotRegex(texte, r"(?i)\bGRANT\s+ALL\b")
        self.assertNotRegex(texte, r"(?i)\bON\s+(ALL\s+TABLES\s+IN\s+)?SCHEMA\s+quality\b")
        self.assertNotRegex(texte, r"(?i)\bTO\s+PUBLIC\b")
        self.assertNotRegex(texte, r"(?i)\bPASSWORD\b")        # le mot de passe est celui de l'auteur, posé dans le geste groupé (D7 pièce 0), jamais dans un fichier
        self.assertRegex(texte, r"(?i)\bNOSUPERUSER\b")


class Base(AvecBaseJetable):
    """Niveau B : la migration jouée sur la base jetable migrée."""

    def setUp(self):
        super().setUp()
        self.c = self.conn()
        db.migrer(self.c, db.lister_migrations(db.DOSSIER_MIGRATIONS))
        self.c.commit()

    def test_le_role_n_a_que_le_droit_select_et_aucun_droit_d_ecriture_sur_aucune_relation(self):
        existe = self.c.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pmzilla_releve_ro'").fetchone()
        self.assertIsNotNone(existe, "rôle absent (migration 0057, H-3)")
        droits = {r[0] for r in self.c.execute("SELECT privilege_type FROM information_schema.role_table_grants WHERE grantee = 'pmzilla_releve_ro'").fetchall()}
        self.assertEqual(droits - {"SELECT"}, set())
        self.assertIn("SELECT", droits, "aucun SELECT accordé")
        for schema in [r[0] for r in self.c.execute("SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg_%' AND nspname <> 'information_schema'").fetchall()]:
            self.assertFalse(self.c.execute("SELECT has_schema_privilege('pmzilla_releve_ro', %s, 'CREATE')", (schema,)).fetchone()[0], schema)

    def test_aucun_droit_de_sequence_ni_de_fonction_d_ecriture(self):
        self.assertIsNotNone(self.c.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pmzilla_releve_ro'").fetchone(), "rôle absent (migration 0057, H-3)")
        sequences = self.c.execute("SELECT c.relname FROM pg_class c WHERE c.relkind = 'S' AND (has_sequence_privilege('pmzilla_releve_ro', c.oid, 'UPDATE') "
                                   "OR has_sequence_privilege('pmzilla_releve_ro', c.oid, 'USAGE'))").fetchall()
        self.assertEqual(sequences, [])

    def test_les_projets_interdits_sont_filtres_les_relations_a_colonne_projet_sont_des_vues_filtrees(self):
        """D6 : « la migration filtre les projets interdits comme la liste ». Une relation accordée qui porte une colonne de projet ou de clé de ticket est une vue qui lit la liste
        des projets interdits (jamais la table brute) ; sans quoi le rôle verrait les lignes d'un projet interdit."""
        self.assertIsNotNone(self.c.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pmzilla_releve_ro'").fetchone(), "rôle absent (migration 0057, H-3)")
        relations = self.c.execute("SELECT DISTINCT g.table_schema, g.table_name FROM information_schema.role_table_grants g WHERE g.grantee = 'pmzilla_releve_ro'").fetchall()
        self.assertTrue(relations)
        for schema, nom in relations:
            colonnes = {r[0] for r in self.c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s", (schema, nom)).fetchall()}
            if not colonnes & {"project", "key", "issue_key"}:
                continue
            genre = self.c.execute("SELECT c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relname = %s", (schema, nom)).fetchone()[0]
            self.assertEqual(genre, "v", f"{schema}.{nom} : table brute à colonne de projet accordée au rôle de lecture")
            definition = self.c.execute("SELECT pg_get_viewdef(%s::regclass)", (f'"{schema}"."{nom}"',)).fetchone()[0]
            self.assertIn("forbidden_projects", definition, f"{schema}.{nom} : vue sans filtre du projet interdit")

    def test_aucun_droit_sur_les_listes_de_projets_interdits_ni_sur_quality(self):
        self.assertIsNotNone(self.c.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pmzilla_releve_ro'").fetchone(), "rôle absent (migration 0057, H-3)")
        for schema in ("flow", "quality"):
            self.assertFalse(self.c.execute("SELECT has_table_privilege('pmzilla_releve_ro', %s, 'SELECT')", (f"{schema}.forbidden_projects",)).fetchone()[0], schema)
        self.assertFalse(self.c.execute("SELECT has_schema_privilege('pmzilla_releve_ro', 'quality', 'USAGE')").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
