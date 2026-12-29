"""
Change guard-delegation-migrations-envelope, tache 1.5 (design D7 ; spec database-migrations) : db.py pending (liste en attente, lecture seule) et db.py migrate --une <nom>.
Ecrits AVANT le code, depuis la spec seule. Base JETABLE seulement (bash tools/dbtest.sh, jamais la vraie base : la garde commune saute ces cas sans elle) ; faux security qui note les services demandes.

    uv run --with "psycopg[binary]" python -m unittest discover -s tests/db -v -p test_db_une.py
Remplace : rien. Retrait : avec db.py migrate --une.
"""
import contextlib
import io
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_db as t  # noqa: E402

db = t.db


class AvecDeuxMigrations(unittest.TestCase):
    """Reprend la base jetable de test_db.TestAvecBase par emprunt de ses methodes, sans heriter de ses cas (sinon ils seraient rejoues ici)."""
    _supprimer_base = t.TestAvecBase._supprimer_base
    conn = t.TestAvecBase.conn
    suivies = t.TestAvecBase.suivies

    def setUp(self):
        t.TestAvecBase.setUp(self)
        (self.dossier / "0001_a.sql").write_text("CREATE TABLE public.t_a (id integer);\n", encoding="utf-8")
        (self.dossier / "0002_b.sql").write_text("CREATE TABLE public.t_b (id integer);\n", encoding="utf-8")

    def lancer(self, *argv):
        """db.main sur la base jetable : la connexion est redirigee vers elle, rien d'autre ne change."""
        sortie = io.StringIO()
        reel = db.connect
        with mock.patch.object(db, "connect", lambda *a, **k: reel(self.url, password=t.MOT_DE_PASSE)):
            with contextlib.redirect_stdout(sortie):
                code = db.main(list(argv), dossier=self.dossier)
        return code, sortie.getvalue()

    def suivies_ou_vide(self):
        """La liste des migrations enregistrees, vide quand la table n'existe pas encore (rien n'a jamais ete applique)."""
        try:
            return self.suivies()
        except Exception:
            return []

    def refus_code_2(self, *argv):
        """Le code rendu : valeur de retour de db.main ou code de SystemExit."""
        try:
            return self.lancer(*argv)[0]
        except SystemExit as e:
            return e.code

    def tables(self):
        c = self.conn()
        try:
            return sorted(r[0] for r in c.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name LIKE 't\\_%'").fetchall())
        finally:
            c.close()


class UneMigrationNommee(AvecDeuxMigrations):
    def test_deux_en_attente_la_premiere_nommee_seule_est_appliquee_et_enregistree(self):
        code, _ = self.lancer("migrate", "--une", "0001_a.sql")
        self.assertEqual(code, 0)
        self.assertEqual(self.tables(), ["t_a"])
        self.assertEqual(self.suivies(), ["0001_a.sql"])

    def test_la_seconde_nommee_alors_que_la_premiere_attend_sort_2_rien_n_est_applique(self):
        self.assertEqual(self.refus_code_2("migrate", "--une", "0002_b.sql"), 2)
        self.assertEqual(self.tables(), [])
        self.assertEqual(self.suivies_ou_vide(), [])
        # le refus vient du nom, pas d'une option inconnue : la premiere nommee passe ensuite
        self.assertEqual(self.lancer("migrate", "--une", "0001_a.sql")[0], 0)
        self.assertEqual(self.suivies(), ["0001_a.sql"])

    def test_un_nom_inconnu_sort_2_rien_n_est_applique(self):
        self.assertEqual(self.refus_code_2("migrate", "--une", "0099_inconnue.sql"), 2)
        self.assertEqual(self.suivies_ou_vide(), [])
        self.assertEqual(self.lancer("migrate", "--une", "0001_a.sql")[0], 0)
        self.assertEqual(self.suivies(), ["0001_a.sql"])

    def test_une_migration_en_echec_est_annulee_dans_sa_transaction(self):
        (self.dossier / "0001_a.sql").write_text("CREATE TABLE public.t_a (id integer);\nSELECT 1/0;\n", encoding="utf-8")
        with self.assertRaises(BaseException) as e:
            self.lancer("migrate", "--une", "0001_a.sql")
        self.assertNotIsInstance(e.exception, SystemExit, "un echec de migration n'est pas une erreur d'usage de la ligne de commande")
        self.assertEqual(self.tables(), [])
        self.assertEqual(self.suivies_ou_vide(), [])


class EnAttenteEnLectureSeule(AvecDeuxMigrations):
    def setUp(self):
        super().setUp()
        self.journal = Path(tempfile.mkdtemp()) / "services.txt"
        faux = Path(self.journal.parent) / "security"
        faux.write_text('#!/bin/sh\necho "$@" >> "%s"\nexit 44\n' % self.journal, encoding="utf-8")
        faux.chmod(faux.stat().st_mode | stat.S_IXUSR)
        self.avant = os.environ.get(db.VARIABLE_SECURITY)
        os.environ[db.VARIABLE_SECURITY] = str(faux)
        self.addCleanup(self.restaurer_env)

    def restaurer_env(self):
        if self.avant is None:
            os.environ.pop(db.VARIABLE_SECURITY, None)
        else:
            os.environ[db.VARIABLE_SECURITY] = self.avant

    def test_pending_liste_les_deux_sans_lire_un_role_et_sans_ecrire(self):
        code, sortie = self.lancer("pending")
        self.assertEqual(code, 0)
        self.assertEqual([l for l in sortie.splitlines() if l.startswith("En attente")], ["En attente : 0001_a.sql", "En attente : 0002_b.sql"])
        services = self.journal.read_text(encoding="utf-8") if self.journal.exists() else ""
        self.assertNotIn("pmzilla-lab-db-", services, "aucun service de rôle n'est demandé")
        self.assertEqual(self.tables(), [])
        self.assertEqual(self.suivies_ou_vide(), [])

    def test_pending_n_est_pas_status_pas_de_ligne_de_role_ni_de_pg_search(self):
        _, sortie = self.lancer("pending")
        self.assertNotIn("pg_search", sortie)
        self.assertNotIn("rôle", sortie.lower())


if __name__ == "__main__":
    unittest.main()
