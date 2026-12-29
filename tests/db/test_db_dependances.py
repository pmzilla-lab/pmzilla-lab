"""
Change guard-delegation-migrations-envelope, corrections apres la revue d'Argus (brief du 21/12, point 2) : le releve des dependances (db.py dependances-externes) sur une base JETABLE.
Ecrit AVANT le code, depuis l'arbitrage d'Ulysse : avant toute application, migrer.sh releve (pg_depend) les objets hors des schemas sauvegardes qui dependent d'un schema sauvegarde.
Base JETABLE seulement (bash tools/dbtest.sh, lance par Janus par gestes.sh dbtest) : la garde commune saute ces cas sans elle. Le niveau est unique : un test unitaire de restaurer (conteneur
remplace) est ecrit par Amelia (test_restaurer_garde_releves.py) ; ici, ce que la requete releve vraiment dans un catalogue.

    uv run --with "psycopg[binary]" python -m unittest discover -s tests/db -v -p test_db_dependances.py
Remplace : rien. Retrait : avec db.py dependances-externes.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_db_une import AvecDeuxMigrations  # noqa: E402


class DependancesExternes(AvecDeuxMigrations):
    def sql(self, texte):
        c = self.conn()
        try:
            c.execute(texte)
            c.commit()
        finally:
            c.close()

    def compte(self, *schemas):
        argv = ["dependances-externes"]
        for s in schemas:
            argv += ["--schema", s]
        code, sortie = self.lancer(*argv)
        self.assertEqual(code, 0)
        return int(sortie.strip().splitlines()[-1])

    def setUp(self):
        super().setUp()
        self.sql("CREATE SCHEMA flow; CREATE TABLE flow.t_x (id integer);")

    def test_aucune_dependance_donne_zero(self):
        self.assertEqual(self.compte("flow"), 0)

    def test_une_vue_interne_au_schema_ne_compte_pas(self):
        self.sql("CREATE VIEW flow.v_x AS SELECT id FROM flow.t_x;")
        self.assertEqual(self.compte("flow"), 0)

    def test_une_vue_hors_des_schemas_sauvegardes_sur_une_table_sauvegardee_est_relevee(self):
        self.sql("CREATE VIEW public.v_dependante AS SELECT id FROM flow.t_x;")
        self.assertGreater(self.compte("flow"), 0)

    def test_une_vue_du_schema_quality_sur_une_table_sauvegardee_est_relevee_pas_emportee(self):
        self.sql("CREATE SCHEMA quality; CREATE VIEW quality.v_dependante AS SELECT id FROM flow.t_x;")
        self.assertGreater(self.compte("flow"), 0)

    def test_une_cle_etrangere_externe_est_relevee(self):
        self.sql("ALTER TABLE flow.t_x ADD PRIMARY KEY (id); CREATE TABLE public.t_ext (id integer REFERENCES flow.t_x (id));")
        self.assertGreater(self.compte("flow"), 0)

    def test_le_schema_quality_n_est_jamais_accepte_comme_cible(self):
        self.sql("CREATE SCHEMA quality;")
        try:
            code, _ = self.lancer("dependances-externes", "--schema", "quality")
        except SystemExit as e:
            code = e.code
        except BaseException:
            code = 1
        self.assertNotEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
