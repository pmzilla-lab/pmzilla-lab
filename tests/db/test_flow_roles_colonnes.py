"""Rôles de colonne, drapeau de gouvernance et colonne d'engagement des epics du référentiel (change des rôles de colonne du référentiel, tâche 3.2,
conception R2 à R4 ; section « Tests », lignes B de la migration, de `ecrire` et du chargement des définitions), sur la base jetable.

    bash tools/dbtest.sh db

La classe SansBase tourne toujours : lecture statique du fichier de migration (retrouvé par sa description, pas par son numéro). Les autres
utilisent la base jetable de test_flow_schema.py (même fixture) et sont sautées sans elle. Données inventées, rôle d'import pour les écritures.
"""
import dataclasses
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

import test_db as base          # noqa: E402,F401
from test_db import db          # noqa: E402
import test_flow_schema as fs   # noqa: E402
import test_flow_referential as tfr   # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import flow_referential as fr   # noqa: E402

TABLES = ("ref_dw_columns", "ref_dw_statuses")
ROLE_IMPORT = "pmzilla_flow"
ROLES_SANS_DROIT = ("pmzilla_flow_views", "pmzilla_quality_views", "pmzilla_cases", "pmzilla_cases_ro", "pmzilla_knowledge", "pmzilla_knowledge_ro")
MATRICE = Path(__file__).with_name("matrice_droits.json")
INSERT_COLONNE = ("INSERT INTO flow.ref_dw_columns (name, position, is_start, is_review_passed, is_ready, is_active, is_epic_commitment) "
                  "VALUES (%s, %s, false, false, false, false, %s)")


def fichier_migration():
    candidats = [m for m in db.lister_migrations() if m.nom.endswith("_referential_column_roles.sql")]
    return candidats[0] if len(candidats) == 1 else None


class SansBase(unittest.TestCase):
    def setUp(self):
        migration = fichier_migration()
        self.assertIsNotNone(migration, "une migration *_referential_column_roles.sql est attendue")
        self.texte = migration.chemin.read_text(encoding="utf-8")
        self.code = re.sub(r"--[^\n]*", "", self.texte)

    def test_premiere_ligne_nomme_le_schema_flow_et_l_en_tete_cite_les_decisions(self):
        self.assertRegex(self.texte.splitlines()[0], r"^-- Schéma touché : flow")
        entete = "\n".join(l for l in self.texte.splitlines() if l.startswith("--"))
        for decision in ("R-20261124-50", "R-20261124-58", "R-20261124-60"):
            self.assertIn(decision, entete)
        self.assertRegex(entete, r"(?i)remplace")
        self.assertRegex(entete, r"(?i)retrait")

    def test_le_role_proprietaire_est_pris_avant_la_premiere_instruction(self):
        premiere = [l.strip() for l in self.code.splitlines() if l.strip()][0]
        self.assertEqual(premiere, "SET LOCAL ROLE pmzilla_owner;")

    def test_aucune_donnee_aucun_role_aucun_droit_change(self):
        self.assertNotRegex(self.code, r"(?im)^\s*(INSERT|UPDATE|DELETE|COPY)\b")
        self.assertNotRegex(self.code, r"(?i)\b(GRANT|REVOKE)\b")
        self.assertNotRegex(self.code, r"(?i)\bPASSWORD\b")
        self.assertNotRegex(self.code, r"(?i)\b(CREATE|ALTER|DROP)\s+ROLE\b")

    def test_les_trois_colonnes_les_trois_index_et_la_contrainte_de_role(self):
        for colonne in ("column_role", "is_epic_commitment", "is_governance"):
            self.assertRegex(self.code, rf"(?i)ADD\s+COLUMN\s+{colonne}\b")
        self.assertRegex(self.code, r"(?is)column_role\s+text[^,;]*CHECK\s*\(\s*column_role\s+IN\s*\(\s*'review'\s*,\s*'candidates'\s*\)\s*\)")
        self.assertEqual(len(re.findall(r"(?i)\bCREATE\s+UNIQUE\s+INDEX\b", self.code)), 2)       # rôle, engagement des epics
        self.assertRegex(self.code, r"(?is)UNIQUE\s+INDEX\s+\w+\s+ON\s+flow\.ref_dw_columns\s*\(\s*column_role\s*\)\s*WHERE\s+column_role\s+IS\s+NOT\s+NULL")
        self.assertRegex(self.code, r"(?is)UNIQUE\s+INDEX\s+\w+\s+ON\s+flow\.ref_dw_columns\s*\(\s*is_epic_commitment\s*\)\s*WHERE\s+is_epic_commitment\b")

    def test_les_deux_drapeaux_sont_ajoutes_avec_un_defaut_puis_le_defaut_est_retire(self):
        self.assertEqual(len(re.findall(r"(?i)NOT\s+NULL\s+DEFAULT\s+false", self.code)), 2)
        self.assertEqual(len(re.findall(r"(?i)\bDROP\s+DEFAULT\b", self.code)), 2)

    def test_aucune_colonne_de_date(self):
        self.assertNotRegex(self.code, r"(?i)\b(date|timestamp|timestamptz)\b")


class RolesAvecBase(unittest.TestCase):
    """Même base jetable que SchemaFlow (migrations appliquées, base supprimée à la fin)."""
    setUp = fs.SchemaFlow.setUp
    _supprimer = fs.SchemaFlow._supprimer
    conn = fs.SchemaFlow.conn
    essaie = fs.SchemaFlow.essaie
    viole = tfr.ReferentielAvecBase.viole
    inserer = tfr.ReferentielAvecBase.inserer
    charger = tfr.ReferentielAvecBase.charger

    def colonne(self, c, nom, position, engagement=False):
        self.inserer(c, INSERT_COLONNE, (nom, position, engagement))

    # --- la migration (conception R2 à R4) ------------------------------------------------------------------------------------------

    def descriptions(self, c, table):
        return {r[0]: r[1:] for r in c.execute(
            "SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns "
            "WHERE table_schema = 'flow' AND table_name = %s", (table,)).fetchall()}

    def test_les_deux_colonnes_de_drapeau_et_leurs_types_et_aucune_colonne_de_role(self):
        c = self.conn()
        colonnes = self.descriptions(c, "ref_dw_columns")
        self.assertNotIn("column_role", colonnes)
        self.assertEqual(c.execute("SELECT count(*) FROM pg_indexes WHERE schemaname = 'flow' AND indexname = 'ref_dw_columns_one_role'").fetchone()[0], 0)
        self.assertEqual(colonnes["is_epic_commitment"][:2], ("boolean", "NO"))
        self.assertEqual(self.descriptions(c, "ref_dw_statuses")["is_governance"][:2], ("boolean", "NO"))

    def test_aucun_defaut_ne_reste_sur_les_deux_drapeaux(self):
        c = self.conn()
        self.assertIsNone(self.descriptions(c, "ref_dw_columns")["is_epic_commitment"][2])
        self.assertIsNone(self.descriptions(c, "ref_dw_statuses")["is_governance"][2])
        self.viole(c, db.psycopg.errors.NotNullViolation,
                   "INSERT INTO flow.ref_dw_columns (name, position, is_start, is_review_passed, is_ready, is_active) "
                   "VALUES ('t-x', 1, false, false, false, false)")

    def test_aucune_colonne_de_date_dans_les_deux_tables(self):
        c = self.conn()
        types = c.execute("SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'flow' "
                          "AND table_name = ANY(%s)", (list(TABLES),)).fetchall()
        self.assertTrue(types)
        for table, colonne, type_ in types:
            self.assertFalse(type_.startswith("date") or type_.startswith("timestamp"), (table, colonne, type_))


    def test_une_seconde_colonne_d_engagement_des_epics_est_refusee(self):
        c = self.conn()
        self.colonne(c, "t-a", 1, engagement=True)
        self.viole(c, db.psycopg.errors.UniqueViolation, INSERT_COLONNE, ("t-b", 2, True))
        self.colonne(c, "t-c", 2)                                     # plusieurs colonnes sans engagement restent permises


    def test_le_drapeau_de_gouvernance_se_pose_sur_un_statut(self):
        c = self.conn()
        self.colonne(c, "t-a", 1)
        self.inserer(c, "INSERT INTO flow.ref_dw_statuses (status, column_name, is_governance) VALUES ('t-st-1', 't-a', true)")
        self.inserer(c, "INSERT INTO flow.ref_dw_statuses (status, column_name, is_governance) VALUES ('t-st-2', 't-a', true)")
        self.viole(c, db.psycopg.errors.NotNullViolation, "INSERT INTO flow.ref_dw_statuses (status, column_name) VALUES ('t-st-3', 't-a')")

    def test_droits_inchanges_et_egaux_a_la_matrice(self):
        c = self.conn()
        matrice = json.loads(MATRICE.read_text(encoding="utf-8"))
        objets = next(o for o in self.objets(matrice) if "ref_dw_columns" in o)
        roles = ("pmzilla_flow", "pmzilla_flow_ro") + ROLES_SANS_DROIT
        for table in TABLES:
            attendu = objets[table]
            for role in roles:
                obtenu = sorted(p for p in ("SELECT", "INSERT", "UPDATE", "DELETE")
                                if c.execute("SELECT has_table_privilege(%s, %s, %s)", (role, f"flow.{table}", p)).fetchone()[0])
                self.assertEqual(obtenu, sorted(attendu.get(role, [])), (table, role))

    def objets(self, noeud):
        if isinstance(noeud, dict):
            if isinstance(noeud.get("objets"), dict):
                yield noeud["objets"]
            for v in noeud.values():
                yield from self.objets(v)
        elif isinstance(noeud, list):
            for v in noeud:
                yield from self.objets(v)

    def test_le_role_des_vues_de_flux_ne_lit_pas_les_drapeaux(self):
        c = self.conn()
        self.colonne(c, "t-a", 1, engagement=True)
        for sql in ("SELECT is_epic_commitment FROM flow.ref_dw_columns", "SELECT is_governance FROM flow.ref_dw_statuses"):
            self.assertFalse(self.essaie(c, "pmzilla_flow_views", sql), sql)
            self.assertTrue(self.essaie(c, "pmzilla_flow_ro", sql), sql)

    # --- ecrire (conception R2 à R4, spec : remplacement en une transaction) --------------------------------------------------------

    def referentiel(self, engagement_sur="t-col-c", gouvernance=("t-st-a", "t-st-c")) -> fr.Referentiel:
        """Trois colonnes, trois statuts, l'engagement des epics sur `engagement_sur` ; sans cycle ni rôle de colonne, construit par nom de champ (vert avant et après le retrait de ces champs)."""
        def colonne(nom, position, depart, revue, pret, active):
            champs = {"nom": nom, "position": position, "depart": depart, "revue_passee": revue, "pret": pret, "active": active,
                      "engagement_epic": nom == engagement_sur}
            if "role" in {f.name for f in dataclasses.fields(fr.Colonne)}:
                champs["role"] = None
            return fr.Colonne(**champs)

        colonnes = (colonne("t-col-a", 1, True, False, False, True), colonne("t-col-b", 2, False, True, False, True),
                    colonne("t-col-c", 3, False, False, True, False))
        statuts = tuple(fr.Statut(s, c, s in gouvernance) for s, c in (("t-st-a", "t-col-a"), ("t-st-b", "t-col-b"), ("t-st-c", "t-col-c")))
        champs = {"etiquettes": (), "colonnes": colonnes, "statuts": statuts, "valide_le": None}
        if "cycles" in {f.name for f in dataclasses.fields(fr.Referentiel)}:
            champs["cycles"] = ()
        return fr.Referentiel(**champs)

    def lire(self, c):
        colonnes = c.execute("SELECT name, is_epic_commitment FROM flow.ref_dw_columns ORDER BY position").fetchall()
        statuts = c.execute("SELECT status, is_governance FROM flow.ref_dw_statuses ORDER BY status").fetchall()
        return colonnes, statuts

    def test_ecrire_ecrit_les_drapeaux_puis_les_remplace(self):
        c = self.conn()
        self.charger(c, self.referentiel())
        self.assertEqual(self.lire(c), ([("t-col-a", False), ("t-col-b", False), ("t-col-c", True)],
                                        [("t-st-a", True), ("t-st-b", False), ("t-st-c", True)]))
        self.charger(c, self.referentiel(engagement_sur="t-col-b", gouvernance=("t-st-b",)))
        self.assertEqual(self.lire(c), ([("t-col-a", False), ("t-col-b", True), ("t-col-c", False)],
                                        [("t-st-a", False), ("t-st-b", True), ("t-st-c", False)]))

    def test_insert_qui_echoue_laisse_les_drapeaux_precedents(self):
        c = self.conn()
        self.charger(c, self.referentiel())
        avant = self.lire(c)

        class Sabotage:
            """Délègue à la vraie connexion, mais le premier insert d'un statut devient une division par zéro de la base."""

            def __init__(self, reelle):
                self.reelle = reelle

            def execute(self, sql, params=None):
                if " ".join(sql.split()).startswith("INSERT INTO flow.ref_dw_statuses"):
                    return self.reelle.execute("SELECT 1/0")
                return self.reelle.execute(sql, params)

            def transaction(self):
                return self.reelle.transaction()

        c.execute("SET ROLE pmzilla_flow")
        nouveau = self.referentiel(engagement_sur="t-col-a", gouvernance=())
        with self.assertRaises(db.psycopg.errors.DivisionByZero):
            fr.ecrire(Sabotage(c), nouveau, {e.etiquette for e in nouveau.etiquettes})
        c.rollback()
        c.execute("RESET ROLE")
        c.commit()
        self.assertEqual(self.lire(c), avant)

    def test_ecrire_refuse_deux_colonnes_d_engagement_sans_rien_ecrire(self):
        c = self.conn()
        deux = self.referentiel()
        deux = dataclasses.replace(deux, colonnes=tuple(dataclasses.replace(k, engagement_epic=True) for k in deux.colonnes))
        c.execute("SET ROLE pmzilla_flow")
        with self.assertRaises(fr.ReferentielInvalide):
            fr.ecrire(c, deux, {e.etiquette for e in deux.etiquettes})
        c.rollback()
        c.execute("RESET ROLE")
        c.commit()
        self.assertEqual(self.lire(c), ([], []))

    # --- le chargement des définitions reste inchangé ----------------------------------------------------------------------------------

    def test_un_referentiel_charge_avec_drapeaux_refuse_encore_le_chargement_des_definitions(self):
        import flow_definitions as fd   # noqa: E402
        from test_flow_definitions_loader import reglages   # noqa: E402
        c = self.conn()
        self.charger(c, self.referentiel())
        c.execute("SET ROLE pmzilla_flow")
        with self.assertRaises(fd.CyclesDejaCharges):
            fd.charger_definitions(c, reglages(2))
        c.rollback()
        c.execute("RESET ROLE")
        c.commit()
        self.assertEqual(self.lire(c)[0][0], ("t-col-a", False))

    def test_le_chargement_des_definitions_ecrit_une_partie_referentiel_vide_donc_sans_drapeau(self):
        import flow_definitions as fd   # noqa: E402
        from test_flow_definitions_loader import reglages   # noqa: E402
        c = self.conn()
        c.execute("SET ROLE pmzilla_flow")
        fd.charger_definitions(c, reglages(2))
        c.commit()
        c.execute("RESET ROLE")
        c.commit()
        self.assertEqual(self.lire(c), ([], []))


if __name__ == "__main__":
    unittest.main()
