"""
Périmètre du rôle de lecture seule de knowledge (change posture-evals-session-pass, design A10, R-20261118-35) sur une base jetable
pmzilla_test_<hex>, après toutes les migrations : la fonction de périmètre rend une liste vide pour pmzilla_knowledge_ro et signale
chaque témoin (un rôle avec un droit sur une table de flow, un rôle membre d'un autre rôle, et d'autres sorties du périmètre).

Les témoins sont créés par le test lui-même et supprimés dans tous les cas, échec compris ; la base jetable aussi. Le test est sauté
si la base jetable manque (garde commune). Aucune donnée réelle.
"""
import contextlib
import secrets
import unittest

import test_db as base          # noqa: E402  (même dossier : connexion, base jetable, mot de passe)
from test_db import db          # noqa: E402

import knowledge_perimetre      # noqa: E402  (tools/ est ajouté au chemin par la garde de la base jetable)

ROLE_LECTURE = "pmzilla_knowledge_ro"


class PerimetreRoleLecture(unittest.TestCase):
    def setUp(self):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        suffixe = secrets.token_hex(6)
        self.nom_base = "pmzilla_test_" + suffixe
        self.temoins = []
        self.ouvertes = []
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._nettoyer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.url = base.url_vers(self.nom_base)
        self.c = self.conn()
        db.migrer(self.c, db.lister_migrations(db.DOSSIER_MIGRATIONS))
        self.c.commit()

    def _nettoyer(self):
        """Base d'abord (les droits des témoins en dépendent), puis les rôles témoins, qui sont communs au serveur."""
        for c in self.ouvertes:
            with contextlib.suppress(Exception):
                c.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        for nom in reversed(self.temoins):
            with contextlib.suppress(Exception):
                self.admin.execute(f'DROP ROLE IF EXISTS "{nom}"')
        self.admin.close()

    def conn(self):
        c = db.connect(self.url, password=base.MOT_DE_PASSE)
        self.ouvertes.append(c)
        return c

    def temoin(self, etiquette, options=""):
        # Préfixe hors pmzilla_ : un témoin orphelin ne doit pas faire échouer le test des rôles de la matrice (LIKE 'pmzilla\_%').
        nom = f"temoin_perimetre_{etiquette}_{secrets.token_hex(4)}"
        self.temoins.append(nom)
        self.admin.execute(f'CREATE ROLE "{nom}" NOLOGIN {options}')
        return nom

    def une_table(self, schema):
        ligne = self.c.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                               "WHERE n.nspname = %s AND c.relkind = 'r' ORDER BY 1 LIMIT 1", (schema,)).fetchone()
        self.assertIsNotNone(ligne, f"aucune table dans le schéma {schema} après les migrations")
        return ligne[0]

    def droits(self, role):
        return knowledge_perimetre.droits_hors_perimetre(self.c, role)

    def test_role_de_lecture_seule_sans_droit_hors_perimetre(self):
        self.assertEqual(self.droits(ROLE_LECTURE), [])

    def test_temoin_avec_un_droit_sur_une_table_de_flow_signale(self):
        temoin = self.temoin("flow")
        table = self.une_table("flow")
        self.c.execute(f'GRANT USAGE ON SCHEMA flow TO "{temoin}"')
        self.c.execute(f'GRANT SELECT ON flow."{table}" TO "{temoin}"')
        self.c.commit()
        rendu = self.droits(temoin)
        self.assertTrue(rendu)
        self.assertIn("relation flow SELECT", rendu)
        self.assertIn("schema flow USAGE", rendu)

    def test_temoin_membre_d_un_autre_role_signale(self):
        parent = self.temoin("parent")
        enfant = self.temoin("enfant")
        self.c.execute(f'GRANT "{parent}" TO "{enfant}"')
        self.c.commit()
        self.assertEqual(self.droits(enfant), ["appartenance a un autre role"])
        self.assertEqual(self.droits(parent), [])

    def test_temoin_avec_un_droit_sur_une_table_de_cases_signale(self):
        temoin = self.temoin("cases")
        table = self.une_table("cases")
        self.c.execute(f'GRANT SELECT ON cases."{table}" TO "{temoin}"')
        self.c.commit()
        self.assertIn("relation cases SELECT", self.droits(temoin))

    def test_temoin_qui_ecrit_dans_knowledge_signale(self):
        temoin = self.temoin("ecriture")
        table = self.une_table("knowledge")
        self.c.execute(f'GRANT INSERT ON knowledge."{table}" TO "{temoin}"')
        self.c.commit()
        self.assertIn("ecriture knowledge INSERT", self.droits(temoin))

    def test_temoin_avec_le_droit_maintain_signale(self):
        # MAINTAIN (PostgreSQL 17 et plus) : REFRESH, LOCK, VACUUM, REINDEX ; dans flow comme dans knowledge (ecriture), B3 de la revue.
        temoin = self.temoin("maintain")
        self.c.execute(f'GRANT MAINTAIN ON flow."{self.une_table("flow")}" TO "{temoin}"')
        self.c.execute(f'GRANT MAINTAIN ON knowledge."{self.une_table("knowledge")}" TO "{temoin}"')
        self.c.commit()
        rendu = self.droits(temoin)
        self.assertIn("relation flow MAINTAIN", rendu)
        self.assertIn("ecriture knowledge MAINTAIN", rendu)

    def test_temoin_qui_cree_dans_un_schema_ou_la_base_signale(self):
        temoin = self.temoin("creation")
        self.c.execute(f'GRANT CREATE ON SCHEMA knowledge TO "{temoin}"')
        self.c.execute(f'GRANT CREATE, TEMPORARY ON DATABASE "{self.nom_base}" TO "{temoin}"')
        self.c.commit()
        rendu = self.droits(temoin)
        self.assertIn("schema knowledge CREATE", rendu)
        self.assertIn("base CREATE", rendu)
        self.assertIn("base TEMPORARY", rendu)

    def test_temoin_avec_un_attribut_de_role_signale(self):
        temoin = self.temoin("attribut", "CREATEDB CREATEROLE BYPASSRLS")
        rendu = self.droits(temoin)
        for attendu in ("attribut rolcreatedb", "attribut rolcreaterole", "attribut rolbypassrls"):
            self.assertIn(attendu, rendu)

    def test_la_liste_ne_contient_aucun_nom_d_objet(self):
        temoin = self.temoin("anonyme")
        table = self.une_table("flow")
        self.c.execute(f'GRANT SELECT ON flow."{table}" TO "{temoin}"')
        self.c.commit()
        for droit in self.droits(temoin):
            self.assertNotIn(table, droit)


if __name__ == "__main__":
    unittest.main()
