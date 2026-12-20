"""
test-strategy-simple-push, tâche 1.8 (exigence « The pre-push run refuses to start when the targeted database is not the test database ») : garde de la base du lancement avant poussée.
Code 3 et ligne de garde après les refus d'usage et avant tout autre refus et toute suite, quand DBTEST_PORT est posée et n'est pas la base de test (règle de tools/mothra_accounts.py) ;
DBTEST_PORT absente ou vide : aucune base visée, la passe continue.

    python3 -m unittest discover -s tests/run_all -v

Même fausse racine jetable que test_avant_poussee.py (voir aide_avant_poussee.py) ; aucune base, aucun Docker, aucun dossier de données réel.
"""
import unittest

from aide_avant_poussee import DepotFaux, GARDES, PRODUIT, suite_tracee

LIGNE_GARDE = "run_all : base visée autre que la base de test, lancement refusé (garde des données réelles)"
URL_AUTRE_PORT = "postgresql://postgres@127.0.0.1:5432/pmzilla"


class GardeBaseDeTest(DepotFaux):
    def setUp(self):
        super().setUp()
        self.env_vu = self.base / "env_vu.log"
        # alpha note les variables PMZILLA_LAB_DB_* qu'elle reçoit
        effet = f"import os\nopen({str(self.env_vu)!r}, 'a').write(repr(sorted(k for k in os.environ if k.startswith('PMZILLA_LAB_DB_'))) + '\\n')"
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal, effet=effet))
        self.valider("alpha note son environnement")

    def refus(self, resultat):
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set(), "aucune suite ne tourne")
        self.assertIsNone(self.releve(), "aucun relevé pour l'arbre")
        self.assertFalse(self.dossier_releves.exists() and any(self.dossier_releves.iterdir()), "aucun fichier de relevé")

    def test_aucune_base_visee_la_passe_continue_et_aucune_suite_ne_recoit_de_variable_de_base(self):
        resultat = self.lancer("--avant-poussee", PMZILLA_LAB_DB_PORT="5432")
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("alpha", self.suites_lancees())
        vu = self.env_vu.read_text().splitlines()
        self.assertTrue(vu and all(ligne == "[]" for ligne in vu), f"variables reçues : {vu}")

    def test_dbtest_port_vide_vaut_aucune_base_visee(self):
        resultat = self.lancer("--avant-poussee", DBTEST_PORT="", PMZILLA_LAB_DB_PORT="5432")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)

    def test_port_standard(self):
        self.refus(self.lancer("--avant-poussee", DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432"))

    def test_port_de_la_vraie_base_sans_port_de_connexion(self):
        self.refus(self.lancer("--avant-poussee", DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT=None))

    def test_port_de_connexion_different(self):
        self.refus(self.lancer("--avant-poussee", DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55433"))

    def test_adresse_sur_un_autre_port(self):
        self.refus(self.lancer("--avant-poussee", DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432", PMZILLA_LAB_DB_URL=URL_AUTRE_PORT))

    def test_port_illisible(self):
        for port in ("055432", "+55432", "70000", "abc"):
            with self.subTest(port=port):
                self.refus(self.lancer("--avant-poussee", DBTEST_PORT=port, PMZILLA_LAB_DB_PORT=port))

    def test_base_de_test_acceptee_hors_session(self):
        resultat = self.lancer("--avant-poussee", session=None, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432")
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout)

    def test_refus_en_session_est_le_code_3_et_non_le_code_6(self):
        resultat = self.lancer("--avant-poussee", session="1", DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432")
        self.refus(resultat)

    def test_la_garde_passe_avant_le_refus_de_worktree_sale(self):
        self.ecrire("notes.txt", "sale\n")   # suivi, modifié : le refus de worktree sale (code 2) viendrait après
        resultat = self.lancer("--avant-poussee", DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432")
        self.assertEqual(resultat.returncode, 3, resultat.stdout)
        self.assertIn(LIGNE_GARDE, resultat.stdout)

    def test_l_usage_reste_refuse_avant_la_garde(self):
        resultat = self.lancer("--avant-poussee", "alpha", DBTEST_PORT="5432", PMZILLA_LAB_DB_PORT="5432")
        self.assertEqual(resultat.returncode, 2, resultat.stdout)
        self.assertNotIn(LIGNE_GARDE, resultat.stdout)


class GardeFermeeSansRegleUnique(DepotFaux):
    """Sans tools/db.py dans le dépôt, la garde ne tourne pas comme dans le vrai dépôt : elle se ferme (code 3), jamais ne laisse passer."""

    def test_sans_tools_db_py_avant_poussee_refuse(self):
        ref = self.lancer("--avant-poussee", session=None, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432", PMZILLA_LAB_DB_URL="postgresql://postgres@127.0.0.1:55432/pmzilla_test")
        self.assertEqual(ref.returncode, 0, "témoin : avec tools/db.py la même adresse passe\n" + ref.stdout + ref.stderr)
        self.journal.unlink(missing_ok=True)   # les suites du témoin ne comptent pas
        self.git("rm", "-q", "tools/db.py")
        self.valider("sans tools/db.py")
        resultat = self.lancer("--avant-poussee", session=None, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432",
                               PMZILLA_LAB_DB_URL="postgresql://postgres@127.0.0.1:55432/pmzilla_test")
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set(), "aucune suite ne tourne")

class GardeSansLaMarque(DepotFaux):
    """Change test-strategy-test-database-mark, scénarios « Pre-push run without the mark » et « Pre-push run with the mark » : le bon port ne suffit plus, la base visée doit
    porter la marque (la lecture est une doublure ajoutée à la copie de tools/db.py, voir aide_avant_poussee.py) ; refus : code 3, même ligne, aucune suite, aucun relevé."""
    MARQUE = False

    def test_bon_port_sans_la_marque_refuse(self):
        resultat = self.lancer("--avant-poussee", session=None, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432")
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set(), "aucune suite ne tourne")
        self.assertIsNone(self.releve(), "aucun relevé pour l'arbre")

    def test_bon_port_et_bonne_adresse_sans_la_marque_refuse_aussi_en_session(self):
        resultat = self.lancer("--avant-poussee", session="1", DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432",
                               PMZILLA_LAB_DB_URL="postgresql://postgres@127.0.0.1:55432/pmzilla")
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())


class GardeAvecLaMarque(DepotFaux):
    MARQUE = True

    def test_bon_port_avec_la_marque_ne_refuse_pas_et_lance_les_suites(self):
        resultat = self.lancer("--avant-poussee", session=None, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432")
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertTrue(self.suites_lancees(), "les suites sont lancées")


class GardeRegleQuiNePeutPasTourner(DepotFaux):
    """Scénario « Rule cannot run » : l'interpréteur de la règle sort en erreur (ici le faux uv) : code 3, même ligne, aucune suite (la garde se ferme sur un doute)."""
    MARQUE = True
    UV_EN_ECHEC = True

    def test_interpreteur_en_erreur_refuse(self):
        resultat = self.lancer("--avant-poussee", session=None, DBTEST_PORT="55432", PMZILLA_LAB_DB_PORT="55432")
        self.assertEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)
        self.assertIn(LIGNE_GARDE, resultat.stdout)
        self.assertEqual(self.suites_lancees(), set())

    def test_aucune_base_visee_n_appelle_pas_l_interpreteur(self):
        # la règle ne tourne que si une base est visée : sans DBTEST_PORT, un uv en erreur ne change rien
        resultat = self.lancer("--avant-poussee", PMZILLA_LAB_DB_PORT="5432")
        self.assertNotEqual(resultat.returncode, 3, resultat.stdout + resultat.stderr)


if __name__ == "__main__":
    unittest.main()
