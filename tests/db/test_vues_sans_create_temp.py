"""
Garde de la décision R-20261124-59 (A-88 fermée sans migration) : les trois rôles de vues n'ont CREATE sur aucun schéma ni TEMP sur la base.
Elle tient la première moitié de la condition de réouverture de A-88 (un rôle de vues reçoit CREATE ou TEMP).

    bash tools/dbtest.sh db        (passe de l'auteur : les modules de tests/db ne sont pas lancés par une session)

Base jetable pmzilla_test_<hex> (sautée sans DBTEST_PORT), toutes les migrations appliquées : les droits sont ceux que PostgreSQL calcule (privilèges par
défaut et retraits de PUBLIC compris), aucune ligne n'est lue ni écrite. Retrait de la garde : sur décision de l'auteur seulement.
"""
import contextlib
import secrets
import unittest

import test_db as base          # noqa: E402
from test_db import db          # noqa: E402

ROLES_DE_VUES = ("pmzilla_flow_views", "pmzilla_mothra_views", "pmzilla_quality_views")


class VuesSansCreateNiTemp(unittest.TestCase):
    def setUp(self):
        if not base.BASE_DISPONIBLE:
            self.skipTest(base.MESSAGE_SAUT)
        self.nom_base = "pmzilla_test_" + secrets.token_hex(6)
        self.admin = db.connect(base.URL_BASE, password=base.MOT_DE_PASSE, autocommit=True)
        self.addCleanup(self._supprimer)
        self.admin.execute(f'CREATE DATABASE "{self.nom_base}"')
        self.ouvertes = []
        self.c = db.connect(base.url_vers(self.nom_base), password=base.MOT_DE_PASSE)
        self.ouvertes.append(self.c)
        db.migrer(self.c, db.lister_migrations(db.DOSSIER_MIGRATIONS))
        self.c.commit()

    def _supprimer(self):
        for c in self.ouvertes:
            with contextlib.suppress(Exception):
                c.close()
        with contextlib.suppress(Exception):
            self.admin.execute(f'DROP DATABASE IF EXISTS "{self.nom_base}" WITH (FORCE)')
        self.admin.close()

    def test_les_roles_de_vues_n_ont_ni_create_sur_un_schema_ni_temp_sur_la_base(self):
        ecarts = []
        schemas = [r[0] for r in self.c.execute("SELECT nspname FROM pg_namespace ORDER BY nspname").fetchall()]
        for role in ROLES_DE_VUES:
            for schema in schemas:
                if self.c.execute("SELECT has_schema_privilege(%s::name, %s::text, 'CREATE')", (role, schema)).fetchone()[0]:
                    ecarts.append(f"droits des vues : {role} a CREATE sur {schema}")
            if self.c.execute("SELECT has_database_privilege(%s::name, current_database()::text, 'TEMPORARY')", (role,)).fetchone()[0]:
                ecarts.append(f"droits des vues : {role} a TEMP sur la base")
        self.assertEqual(ecarts, [], "\n".join(ecarts))


if __name__ == "__main__":
    unittest.main()
