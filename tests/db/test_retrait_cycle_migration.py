"""Migration de retrait du cycle de huit semaines du schéma flow (change mothra-cycle-preparation-removal, tâche 5.1, design D2 ; spec database-roles-views, exigence
« The removal migration of the preparation of a cycle » ; R-20261205-02, -05, -06).

    bash tools/dbtest.sh db

La classe SansBase tourne toujours : lecture statique du fichier de migration, retrouvé par la phrase de sa garde (pas par son numéro, le prochain numéro libre est pris à l'écriture).
Les autres classes utilisent la base jetable de test_flow_schema.py et sont sautées sans elle. Rouge avant la migration : aucun fichier ne porte la phrase de la garde.
Données inventées, rôle d'import pour les écritures.
"""
import contextlib
import re
import secrets
import sys
import unittest
from pathlib import Path

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402

PHRASE = "retrait du cycle : le référentiel porte encore des cycles, rien n'est retiré"
VUES = ("v_cycle_keys", "v_cycle_summary", "v_cycle_columns")
ROLES_RESTANTS = ("up_merge", "epic_review", "pilot_domain", "ready", "confirmation")
TABLES_GARDEES = ("ref_labels", "ref_dw_columns", "ref_dw_statuses", "ref_state", "ref_flow_statuses", "ref_unplanned_types", "ref_blocking_link_types",
                  "ref_not_done_resolutions")


def la_migration():
    candidats = [m for m in db.lister_migrations(db.DOSSIER_MIGRATIONS) if PHRASE in m.chemin.read_text(encoding="utf-8")]
    return candidats[0] if len(candidats) == 1 else None


class SansBase(unittest.TestCase):
    def setUp(self):
        migration = la_migration()
        self.assertIsNotNone(migration, "une seule migration portant la phrase de la garde du retrait du cycle est attendue")
        self.texte = migration.chemin.read_text(encoding="utf-8")
        self.code = re.sub(r"--[^\n]*", "", self.texte)
        self.majuscules = self.code.upper()

    def place(self, motif):
        trouve = re.search(motif, self.code, re.I | re.S)
        self.assertIsNotNone(trouve, motif)
        return trouve.start()

    def test_premiere_ligne_nomme_le_schema_flow_et_l_en_tete_cite_les_decisions_et_ce_qu_elle_remplace(self):
        self.assertRegex(self.texte.splitlines()[0], r"^-- Schéma touché : flow")
        entete = "\n".join(l for l in self.texte.splitlines() if l.startswith("--"))
        for decision in ("R-20261205-02", "R-20261205-05", "R-20261205-06"):
            self.assertIn(decision, entete)
        for ancien in ("0023", "0047", "0048"):
            self.assertIn(ancien, entete)
        self.assertRegex(entete, r"(?i)retrait\s*:\s*permanent")

    def test_le_role_proprietaire_est_pris_avant_la_premiere_instruction(self):
        premiere = [l.strip() for l in self.code.splitlines() if l.strip()][0]
        self.assertEqual(premiere, "SET LOCAL ROLE pmzilla_owner;")

    def test_aucune_donnee_aucun_mot_de_passe_aucun_role_et_aucun_cascade(self):
        self.assertNotRegex(self.code, r"(?im)^\s*(INSERT|UPDATE|DELETE|COPY)\b")
        self.assertNotRegex(self.code, r"(?i)\bPASSWORD\b")
        self.assertNotRegex(self.code, r"(?i)\b(CREATE|ALTER|DROP)\s+ROLE\b")
        self.assertNotRegex(self.code, r"(?i)\bCASCADE\b")
        self.assertNotRegex(self.code, r"(?i)\bGRANT\b")

    def test_la_garde_porte_la_phrase_et_regarde_les_trois_sortes_de_ligne(self):
        garde = self.code[:self.place(r"\bDROP\s+VIEW\b")]
        self.assertIn(PHRASE, garde)
        self.assertRegex(garde, r"(?is)flow\.ref_cycles")
        self.assertRegex(garde, r"(?is)ref_labels[^;]*(role\s*=\s*'cycle'|cycle_key\s+IS\s+NOT\s+NULL)")
        self.assertRegex(garde, r"(?is)column_role\s+IS\s+NOT\s+NULL")
        self.assertRegex(garde, r"(?is)\bRAISE\s+EXCEPTION\b")
        self.assertRegex(garde, r"(?is)\bLOCK\b|\bSELECT\b")

    def test_l_ordre_est_garde_revoke_vues_fonction_index_colonnes_table(self):
        positions = [
            self.place(r"retrait du cycle\s*:"),
            self.place(r"\bREVOKE\s+ALL\b[^;]*v_cycle_keys"),
            self.place(r"\bDROP\s+VIEW\b[^;]*v_cycle_keys"),
            self.place(r"\bDROP\s+FUNCTION\b[^;]*flow\.cycle_masque\b"),
            self.place(r"\bDROP\s+INDEX\b[^;]*ref_dw_columns_one_role\b"),
            self.place(r"\bDROP\s+COLUMN\b[^;]*column_role\b"),
            self.place(r"\bDROP\s+COLUMN\b[^;]*cycle_key\b"),
            self.place(r"\bREVOKE\s+ALL\b[^;]*flow\.ref_cycles"),
            self.place(r"\bDROP\s+TABLE\b[^;]*flow\.ref_cycles"),
        ]
        self.assertEqual(positions, sorted(positions))

    def test_les_trois_vues_sont_retirees_chacune_et_la_fonction_et_la_table_aussi(self):
        for vue in VUES:
            self.assertRegex(self.code, rf"(?is)\bREVOKE\s+ALL\b[^;]*flow\.{vue}\b[^;]*;")
            self.assertRegex(self.code, rf"(?is)\bDROP\s+VIEW\b[^;]*flow\.{vue}\b")
        self.assertRegex(self.code, r"(?is)\bREVOKE\s+ALL\b[^;]*flow\.cycle_masque\b")
        self.assertRegex(self.code, r"(?is)\bREVOKE\s+ALL\b[^;]*FROM[^;]*PUBLIC")

    def test_la_contrainte_de_role_est_nommee_et_porte_les_cinq_roles_restants(self):
        controle = re.search(r"(?is)ADD\s+CONSTRAINT\s+(\w+)\s+CHECK\s*\(([^;]*?)\)\s*;", self.code)
        self.assertIsNotNone(controle, "une contrainte CHECK nommée sur le rôle des étiquettes est attendue")
        self.assertEqual(sorted(re.findall(r"'(\w+)'", controle.group(2))), sorted(ROLES_RESTANTS))
        self.assertNotIn("'cycle'", controle.group(2))
        self.assertRegex(self.code, rf"(?is)DROP\s+CONSTRAINT\s+(IF\s+EXISTS\s+)?\w+")

    def test_aucune_table_ni_colonne_gardee_n_est_retiree(self):
        for table in TABLES_GARDEES:
            self.assertNotRegex(self.code, rf"(?is)\bDROP\s+TABLE\b[^;]*flow\.{table}\b")
        for gardee in ("is_epic_commitment", "is_governance", "v_epic_governance_wait"):
            self.assertNotRegex(self.code, rf"(?is)\bDROP\b[^;]*{gardee}")


class RetraitAvecBase(unittest.TestCase):
    """Base jetable migrée jusqu'à la migration précédente (ou entièrement, selon le test)."""

    def ouvrir(self, jusqu_a_la_veille: bool):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        self.migration = la_migration()
        self.assertIsNotNone(self.migration, "une migration portant la phrase de la garde du retrait du cycle est attendue")
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.url = base.url_vers(self.nom_base)
        self.ouvertes = []
        self.toutes = db.lister_migrations(db.DOSSIER_MIGRATIONS)
        c = self.conn()
        avant = [m for m in self.toutes if m.nom != self.migration.nom] if jusqu_a_la_veille else self.toutes
        db.migrer(c, avant)
        c.commit()
        return c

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

    def compte(self, c, sql, params=None):
        return c.execute(sql, params).fetchone()[0]


class ObjetsRetires(RetraitAvecBase):
    def setUp(self):
        self.c = self.ouvrir(jusqu_a_la_veille=False)

    def test_les_trois_vues_la_fonction_la_colonne_l_index_la_cle_et_la_table_n_existent_plus(self):
        c = self.c
        for vue in VUES:
            self.assertEqual(self.compte(c, "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'flow' AND c.relname = %s", (vue,)), 0, vue)
        self.assertEqual(self.compte(c, "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'flow' AND p.proname = 'cycle_masque'"), 0)
        self.assertEqual(self.compte(c, "SELECT count(*) FROM information_schema.columns WHERE table_schema = 'flow' AND column_name IN ('column_role', 'cycle_key')"), 0)
        self.assertEqual(self.compte(c, "SELECT count(*) FROM pg_indexes WHERE schemaname = 'flow' AND indexname = 'ref_dw_columns_one_role'"), 0)
        self.assertEqual(self.compte(c, "SELECT count(*) FROM pg_tables WHERE schemaname = 'flow' AND tablename = 'ref_cycles'"), 0)

    def test_la_contrainte_de_role_des_etiquettes_est_nommee_et_n_accepte_que_les_cinq_roles(self):
        c = self.c
        lignes = c.execute("SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'flow.ref_labels'::regclass AND contype = 'c'").fetchall()
        sur_le_role = [(nom, texte) for nom, texte in lignes if re.search(r"\(role\s*=\s*ANY|\(role\s+IN\b", texte)]   # la contrainte du rôle des étiquettes, par sa forme (R-20261117 : les autres contraintes de la table peuvent citer le mot)
        self.assertEqual(len(sur_le_role), 1, sur_le_role)
        nom, texte = sur_le_role[0]
        self.assertNotEqual(nom, "ref_labels_role_check")           # le nom généré par PostgreSQL pour la contrainte en ligne de 0023 : la migration nomme la sienne
        self.assertEqual(sorted(set(re.findall(r"'(\w+)'", texte))), sorted(ROLES_RESTANTS))
        self.assertNotIn("cycle_key", texte)
        for role in ROLES_RESTANTS:
            with c.transaction():
                c.execute("SET LOCAL ROLE pmzilla_flow")
                c.execute("INSERT INTO flow.ref_labels (label, role, meaning) VALUES (%s, %s, %s)",
                          (f"t-{role}", role, "taken_in" if role == "confirmation" else None))
        with self.assertRaises(db.psycopg.errors.CheckViolation):
            with c.transaction():
                c.execute("SET LOCAL ROLE pmzilla_flow")
                c.execute("INSERT INTO flow.ref_labels (label, role) VALUES ('t-cycle', 'cycle')")

    def test_les_objets_gardes_gardent_leurs_colonnes_et_leurs_droits(self):
        c = self.c
        self.assertEqual(self.compte(c, "SELECT count(*) FROM information_schema.columns WHERE table_schema = 'flow' AND ((table_name = 'ref_dw_columns' AND column_name = 'is_epic_commitment') "
                                        "OR (table_name = 'ref_dw_statuses' AND column_name = 'is_governance'))"), 2)
        self.assertEqual(self.compte(c, "SELECT count(*) FROM pg_indexes WHERE schemaname = 'flow' AND tablename = 'ref_dw_columns' AND indexdef ILIKE '%is_epic_commitment%'"), 1)
        for table in TABLES_GARDEES:
            self.assertEqual(self.compte(c, "SELECT count(*) FROM pg_tables WHERE schemaname = 'flow' AND tablename = %s", (table,)), 1, table)
        # masking-optional (D2) : le rôle de Mothra lit la vue de flow_app, plus celle de flow
        self.assertTrue(self.compte(c, "SELECT has_table_privilege('pmzilla_mothra_views', 'flow_app.v_epic_governance_wait', 'SELECT')"))
        self.assertIsNone(self.compte(c, "SELECT to_regclass('flow.v_epic_governance_wait')"))      # masking-optional : la vue de flow est retirée (0062)


class GardeDuRetrait(RetraitAvecBase):
    def setUp(self):
        self.c = self.ouvrir(jusqu_a_la_veille=True)

    def garnir(self, c, sql):
        with c.transaction():
            c.execute("SET LOCAL ROLE pmzilla_flow")
            c.execute(sql)

    def lancer_la_migration(self, c):
        with self.assertRaises(Exception) as refus:
            db.migrer(c, self.toutes)
        c.rollback()
        self.assertIn(PHRASE, str(refus.exception))

    # Colonnes comptees avant retrait : ref_cycles.cycle_key, ref_labels.cycle_key, ref_dw_columns.column_role (3, etat intact complet).
    def objets_presents(self, c):
        return (self.compte(c, "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'flow' AND c.relname = ANY(%s)", (list(VUES),)),
                self.compte(c, "SELECT count(*) FROM pg_tables WHERE schemaname = 'flow' AND tablename = 'ref_cycles'"),
                self.compte(c, "SELECT count(*) FROM information_schema.columns WHERE table_schema = 'flow' AND column_name IN ('column_role', 'cycle_key')"))

    def test_une_ligne_de_cycle_refuse_le_retrait_et_rien_n_est_retire(self):
        c = self.c
        self.garnir(c, "INSERT INTO flow.ref_cycles (cycle_key, start_date, end_date) VALUES ('2099-C1', '2099-01-05', '2099-02-27')")
        self.lancer_la_migration(c)
        self.assertEqual(self.objets_presents(c), (3, 1, 3))
        self.assertEqual(self.compte(c, "SELECT count(*) FROM flow.ref_cycles"), 1)

    def test_une_etiquette_de_cycle_refuse_le_retrait(self):
        c = self.c
        self.garnir(c, "INSERT INTO flow.ref_cycles (cycle_key, start_date, end_date) VALUES ('2099-C1', '2099-01-05', '2099-02-27')")
        self.garnir(c, "INSERT INTO flow.ref_labels (label, role, cycle_key) VALUES ('t-cycle', 'cycle', '2099-C1')")
        self.lancer_la_migration(c)
        self.assertEqual(self.objets_presents(c), (3, 1, 3))

    def test_un_role_de_colonne_refuse_le_retrait(self):
        c = self.c
        self.garnir(c, "INSERT INTO flow.ref_dw_columns (name, position, is_start, is_review_passed, is_ready, is_active, column_role, is_epic_commitment) "
                       "VALUES ('t-a', 1, false, false, false, false, 'review', false)")
        self.lancer_la_migration(c)
        self.assertEqual(self.objets_presents(c), (3, 1, 3))

    def test_sans_aucune_ligne_de_cycle_la_migration_passe_et_retire_tout(self):
        c = self.c
        db.migrer(c, self.toutes)
        c.commit()
        self.assertEqual(self.objets_presents(c), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
