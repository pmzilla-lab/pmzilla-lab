"""
test-runner-rerun-failed-only, tâches 1.1 à 1.3 (design D1 et D2 ; spec tooling-test-runner, exigences « A red Python suite names its failed tests » et
« A test-level name runs only the named tests ») : écrits d'abord par la testeuse, vus rouges avant le code.

    python3 -m unittest discover -s tests/run_all -v

Le lanceur est pointé sur un dossier temporaire (RUN_ALL_ROOT, dépôt git d'essai) sans dépendances supplémentaires (RUN_ALL_DEPS vide), comme test_suites_rouges.py.
La suite d'essai `a` tient test_m.C avec trois tests ; chaque test pose un marqueur dans tests/a/marqueurs/ pour prouver ce qui a tourné.
Hors du design et à confirmer (jamais à affaiblir) : le cas « suite sans test à nommer relancée entière » (question 1 du design) est laissé pour après la réponse de l'auteur.
Le cas du scénario « Two failed tests named » avec t3 en ERROR : unittest imprime les ERROR avant les FAIL, donc « ordre de première apparition » (D1) donnerait t3 puis t1,
alors que le scénario écrit t1 puis t3 : le test de l'ordre prend deux FAIL ; celui du mélange FAIL et ERROR compare les identifiants sans l'ordre (question remontée).
"""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RUN_ALL = Path(__file__).resolve().parents[1] / "run_all.sh"
LIGNE = "run_all : tests en échec : "

ENTETE = (
    "import os, unittest\n"
    "from pathlib import Path\n"
    "MARQUEURS = Path(__file__).resolve().parent / 'marqueurs'\n"
    "def marquer(nom):\n"
    "    MARQUEURS.mkdir(exist_ok=True)\n"
    "    (MARQUEURS / nom).write_text('x')\n"
)
# Les identifiants du design sont <module>.<classe>.<méthode> ; les méthodes s'appellent test_t1, test_t2, test_t3 (unittest ne ramasse que les test*).
ID1, ID2, ID3 = "test_m.C.test_t1", "test_m.C.test_t2", "test_m.C.test_t3"
SUITE = ENTETE + (
    "class C(unittest.TestCase):\n"
    "    def test_t1(self): marquer('t1'); self.assertEqual(1, 2)\n"
    "    def test_t2(self): marquer('t2')\n"
    "    def test_t3(self): marquer('t3'); self.assertEqual(3, 4)\n"
)
SUITE_FAIL_ET_ERROR = ENTETE + (
    "class C(unittest.TestCase):\n"
    "    def test_t1(self): marquer('t1'); self.assertEqual(1, 2)\n"
    "    def test_t2(self): marquer('t2')\n"
    "    def test_t3(self): marquer('t3'); raise RuntimeError('boum')\n"
)
SUITE_SOUS_TESTS = ENTETE + (
    "class C(unittest.TestCase):\n"
    "    def test_t2(self):\n"
    "        for i in (1, 2):\n"
    "            with self.subTest(i=i):\n"
    "                self.assertEqual(i, 0)\n"
)
SUITE_FORME_310 = ENTETE + (
    "class C(unittest.TestCase):\n"
    "    def __str__(self):   # la forme de Python 3.10 : test_x (module.Classe), sans le nom de la méthode dans la parenthèse\n"
    "        return '%s (%s)' % (self._testMethodName, type(self).__module__ + '.' + type(self).__qualname__)\n"
    "    def test_t2(self): self.assertEqual(1, 2)\n"
)
SUITE_IMPORT = "import module_qui_n_existe_pas\nimport unittest\nclass C(unittest.TestCase):\n    def test_t1(self): pass\n"
SUITE_FIXTURE = (
    "import unittest\nclass C(unittest.TestCase):\n"
    "    @classmethod\n    def setUpClass(cls): raise RuntimeError('fixture')\n"
    "    def test_t1(self): pass\n"
)
SUITE_51 = (
    "import unittest\nclass C(unittest.TestCase):\n    pass\n"
    "for i in range(51):\n    setattr(C, 'test_f%02d' % i, lambda self: self.fail('x'))\n"
)
SUITE_50 = SUITE_51.replace("range(51)", "range(50)")
SUITE_LENTE = "import time, unittest\nclass C(unittest.TestCase):\n    def test_t1(self): time.sleep(60)\n"
SUITE_VERTE = "import unittest\nclass C(unittest.TestCase):\n    def test_v1(self): pass\n"


def script_shell(nom):
    """Le chemin du script d'une suite shell de la liste réelle du lanceur (le lanceur lit la liste de son propre dossier tests/)."""
    for ligne in (RUN_ALL.parent / "suites_shell.txt").read_text(encoding="utf-8").splitlines():
        mots = ligne.split("#", 1)[0].split()
        if len(mots) >= 2 and mots[1] == nom:
            return mots[0]
    raise AssertionError(f"suite shell absente de la liste : {nom}")


class AvecFausseRacine(unittest.TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.racine, True)
        subprocess.run(["git", "init", "-q", str(self.racine)], check=True, capture_output=True)

    def suite(self, nom, texte, module="test_m.py"):
        dossier = self.racine / "tests" / nom
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / module).write_text(texte)

    def lancer(self, *arguments, **variables):
        env = {k: v for k, v in os.environ.items() if k not in ("PMZILLA_ENTREES_JUGE_CHANGEES", "PMZILLA_NO_EVALS", "CLAUDECODE", "DBTEST_PORT")}
        env.update({"RUN_ALL_ROOT": str(self.racine), "RUN_ALL_DEPS": "", "RUN_ALL_RED_DIR": str(self.racine / "rouges")}, **variables)
        return subprocess.run(["bash", str(RUN_ALL), *arguments], env=env, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)

    def marqueurs(self, suite="a"):
        dossier = self.racine / "tests" / suite / "marqueurs"
        return sorted(p.name for p in dossier.iterdir()) if dossier.is_dir() else []

    def lignes_en_echec(self, resultat):
        return [ligne for ligne in resultat.stdout.splitlines() if ligne.startswith("run_all : tests en échec")]

    def empreintes(self):
        return glob.glob(str(self.racine / ".git" / "pmzilla-run*"))


class LigneDesTestsEnEchec(AvecFausseRacine):
    def test_deux_tests_en_echec_sont_nommes_dans_l_ordre_et_le_code_est_1(self):        # « Two failed tests named »
        self.suite("a", SUITE)
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [f"{LIGNE}a : {ID1} {ID3}"], resultat.stdout)

    def test_la_ligne_suit_la_liste_des_echecs_de_la_suite(self):
        self.suite("a", SUITE)
        sortie = self.lancer("a").stdout
        self.assertIn(LIGNE + "a : ", sortie)
        self.assertLess(sortie.index("Tous les échecs de la suite :"), sortie.index(LIGNE + "a : "))

    def test_un_test_en_erreur_est_nomme_comme_un_test_en_echec(self):                    # FAIL et ERROR (ordre de la ligne : voir l'en-tête du fichier)
        self.suite("a", SUITE_FAIL_ET_ERROR)
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        lignes = self.lignes_en_echec(resultat)
        self.assertEqual(len(lignes), 1, resultat.stdout)
        self.assertTrue(lignes[0].startswith(LIGNE + "a : "), lignes[0])
        self.assertEqual(sorted(lignes[0][len(LIGNE + "a : "):].split()), [ID1, ID3], lignes[0])

    def test_des_sous_tests_en_echec_comptent_une_fois(self):                             # « Failed subtests counted once »
        self.suite("a", SUITE_SOUS_TESTS)
        resultat = self.lancer("a")
        self.assertEqual(self.lignes_en_echec(resultat), [f"{LIGNE}a : {ID2}"], resultat.stdout)

    def test_la_forme_de_python_3_10_donne_module_classe_methode(self):
        self.suite("a", SUITE_FORME_310)
        resultat = self.lancer("a")
        self.assertIn("test_t2 (test_m.C)", resultat.stdout)            # la sortie de la suite a bien la forme 3.10
        self.assertEqual(self.lignes_en_echec(resultat), [f"{LIGNE}a : test_m.C.test_t2"], resultat.stdout)

    def test_la_ligne_ne_change_ni_le_code_ni_le_decompte(self):
        self.suite("a", SUITE)
        self.suite("v", SUITE_VERTE)
        resultat = self.lancer("a", "v")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("TOTAL : 4 tests dans 2 suites · 1 suite(s) en échec : a", resultat.stdout)

    def test_aucune_ligne_pour_un_echec_d_import(self):                                   # « Import failure »
        self.suite("a", SUITE_IMPORT)
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)

    def test_aucune_ligne_pour_une_erreur_de_fixture_de_classe(self):
        self.suite("a", SUITE_FIXTURE)
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("setUpClass", resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)

    def test_aucune_ligne_au_dela_de_cinquante_tests_en_echec(self):                      # « More than 50 failed tests »
        self.suite("a", SUITE_51)
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)

    def test_cinquante_tests_en_echec_sont_nommes(self):                                  # la borne : 50 est permis
        self.suite("a", SUITE_50)
        resultat = self.lancer("a")
        lignes = self.lignes_en_echec(resultat)
        self.assertEqual(len(lignes), 1, resultat.stdout)
        self.assertEqual(len(lignes[0][len(LIGNE + "a : "):].split()), 50, lignes[0])

    def test_aucune_ligne_quand_un_test_en_echec_a_un_nom_non_ascii(self):                 # « Non-ASCII test name » (D1, Q29)
        self.suite("a", ENTETE + "class C(unittest.TestCase):\n    def test_t1(self): self.assertEqual(1, 2)\n    def test_t_é(self): self.assertEqual(3, 4)\n")
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)       # une seule ligne partielle ferait relancer t1 seul et lâcher t_é

    def test_aucune_ligne_quand_la_suite_a_aussi_un_succes_inattendu(self):                # revue d'Argus, tour 1, P1 : UNEXPECTED SUCCESS n'est ni FAIL ni ERROR
        self.suite("a", ENTETE + (
            "class C(unittest.TestCase):\n"
            "    def test_t1(self): self.assertEqual(1, 2)\n"
            "    @unittest.expectedFailure\n"
            "    def test_t2(self): pass\n"
        ))
        resultat = self.lancer("a")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("UNEXPECTED SUCCESS", resultat.stdout)                               # la suite imprime bien l'entrée que la ligne ne saurait nommer
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)             # un rejeu du seul FAIL ferait sortir « rouge non reproduit » à tort

    def test_un_succes_inattendu_seul_rend_la_suite_rouge_sans_ligne(self):
        self.suite("a", ENTETE + "class C(unittest.TestCase):\n    @unittest.expectedFailure\n    def test_t2(self): pass\n")
        resultat = self.lancer("a")
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)

    def test_aucune_ligne_pour_une_suite_shell_rouge(self):                               # « Shell suite »
        chemin = script_shell("hooks")
        script = self.racine / chemin
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text('echo "ECHEC : un"\necho "0 réussis, 1 échec(s)"\nexit 1\n')
        resultat = self.lancer("hooks")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertIn("hooks (shell)", resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)

    def test_aucune_ligne_pour_une_suite_au_dela_de_son_delai(self):
        self.suite("a", SUITE_LENTE)
        resultat = self.lancer("a", RUN_ALL_SUITE_TIMEOUT="1")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [], resultat.stdout)

    def test_aucune_ligne_pour_une_suite_verte(self):
        self.suite("v", SUITE_VERTE)
        resultat = self.lancer("v")
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.lignes_en_echec(resultat), [])


class NomAuNiveauDuTest(AvecFausseRacine):
    NOM = "a--test_m--C--test_t2"

    def test_seul_le_test_nomme_tourne(self):                                             # « Only the named test runs »
        self.suite("a", SUITE)
        resultat = self.lancer(self.NOM)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.marqueurs(), ["t2"])
        self.assertRegex(resultat.stdout, r"TOTAL : 1 tests? dans 1 suites")

    def test_l_affichage_et_le_total_nomment_la_suite_jamais_le_test(self):
        self.suite("a", SUITE)
        resultat = self.lancer(self.NOM)
        self.assertNotIn("--test_m", resultat.stdout)
        self.assertNotIn("test_t2", resultat.stdout)
        self.assertRegex(resultat.stdout, r"(?m)^a\b")                                   # la ligne de la suite porte son nom

    def test_plusieurs_noms_d_une_suite_tournent_dans_un_seul_processus(self):
        self.suite("a", SUITE)
        resultat = self.lancer("a--test_m--C--test_t1", "a--test_m--C--test_t3")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.marqueurs(), ["t1", "t3"])
        self.assertRegex(resultat.stdout, r"TOTAL : 2 tests dans 1 suites · 1 suite\(s\) en échec : a")

    def test_le_nom_de_la_suite_avec_le_nom_du_test_lance_la_suite_entiere_une_fois(self):   # « Test-level and plain name »
        self.suite("a", SUITE)
        resultat = self.lancer("a", self.NOM)
        self.assertEqual(self.marqueurs(), ["t1", "t2", "t3"])
        self.assertRegex(resultat.stdout, r"TOTAL : 3 tests dans 1 suites")

    def test_le_nom_d_une_suite_inconnue_avec_deux_tirets_donne_le_code_5(self):          # « Unknown test-level name »
        self.suite("a", SUITE)
        resultat = self.lancer("inconnue--x")
        self.assertEqual(resultat.returncode, 5, resultat.stdout)
        self.assertIn("run_all : aucune suite ne correspond aux noms donnés (inconnue--x)", resultat.stdout)
        self.assertEqual(self.marqueurs(), [])

    def test_un_composant_qui_n_est_pas_un_identifiant_est_un_nom_inconnu(self):
        self.suite("a", SUITE)
        for nom in ("a--1x", "a--test_m--C--t-2", "a--", "a----x", "--test_m--C--test_t2"):
            with self.subTest(nom=nom):
                resultat = self.lancer(nom)
                self.assertEqual(resultat.returncode, 5, resultat.stdout)
                self.assertIn(f"run_all : aucune suite ne correspond aux noms donnés ({nom})", resultat.stdout)
                self.assertEqual(self.marqueurs(), [])

    def test_un_nom_au_niveau_du_test_d_une_suite_shell_est_inconnu(self):
        resultat = self.lancer("hooks--test_m--C--test_t2")
        self.assertEqual(resultat.returncode, 5, resultat.stdout)

    def test_un_test_encore_rouge_sous_son_nom_donne_1_et_nomme_la_suite(self):          # « Still red under its test-level name »
        self.suite("a", SUITE)
        resultat = self.lancer("a--test_m--C--test_t1")
        self.assertEqual(resultat.returncode, 1, resultat.stdout)
        self.assertEqual(self.marqueurs(), ["t1"])
        self.assertRegex(resultat.stdout, r"TOTAL : 1 tests? dans 1 suites · 1 suite\(s\) en échec : a")
        self.assertEqual(self.lignes_en_echec(resultat), [f"{LIGNE}a : {ID1}"], resultat.stdout)   # le rejeu d'un rejeu nomme encore son test

    def test_un_nom_de_test_non_ascii_n_est_jamais_vert_il_est_inconnu_donc_rouge(self):   # règle de l'auteur (Q29) : ce que le rejeu ne peut pas rejouer compte rouge
        self.suite("a", ENTETE + "class C(unittest.TestCase):\n    def test_t_é(self): marquer('e'); self.assertEqual(1, 2)\n")
        resultat = self.lancer("a--test_m--C--test_t_é")
        self.assertNotEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.marqueurs(), [])
        self.assertNotIn("tous réussis", resultat.stdout)

    def test_un_test_vert_sous_son_nom_donne_0(self):
        self.suite("a", SUITE)
        resultat = self.lancer(self.NOM)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("tous réussis", resultat.stdout)

    def test_aucune_empreinte_n_est_ecrite(self):
        self.suite("a", SUITE_VERTE.replace("test_v1", "test_t2"))
        self.assertEqual(self.empreintes(), [])
        resultat = self.lancer(self.NOM)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.empreintes(), [])

    def test_une_suite_verte_a_son_nom_a_cote_d_un_nom_de_test_tourne_entiere(self):
        self.suite("a", SUITE)
        self.suite("v", SUITE_VERTE)
        resultat = self.lancer("v", self.NOM)
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertEqual(self.marqueurs(), ["t2"])
        self.assertRegex(resultat.stdout, r"TOTAL : 2 tests dans 2 suites")


class SuitePortablesMac(AvecFausseRacine):
    """La suite tests/portables_mac est une suite Python unittest ordinaire (ni dans suites_shell.txt ni dans suites_mac.txt) : elle est nommable, donc rejouée test par test
    (exemple du design D2 : portables_mac--test_train--TestTrain--test_term). Sous réserve de la confirmation d'Ada (Q29)."""
    SOURCE = ENTETE + (
        "class TestTrain(unittest.TestCase):\n"
        "    def test_term(self): marquer('term'); self.assertEqual(1, 2)\n"
        "    def test_autre(self): marquer('autre')\n"
    )

    def test_la_suite_rouge_nomme_son_test_et_le_nom_du_design_ne_lance_que_lui(self):
        self.suite("portables_mac", self.SOURCE, module="test_train.py")
        rouge = self.lancer("portables_mac")
        self.assertEqual(self.lignes_en_echec(rouge), [LIGNE + "portables_mac : test_train.TestTrain.test_term"], rouge.stdout)
        for marque in (self.racine / "tests" / "portables_mac" / "marqueurs").iterdir():
            marque.unlink()
        rejeu = self.lancer("portables_mac--test_train--TestTrain--test_term")
        self.assertEqual(rejeu.returncode, 1, rejeu.stdout)
        self.assertEqual(self.marqueurs("portables_mac"), ["term"])
        self.assertRegex(rejeu.stdout, r"TOTAL : 1 tests? dans 1 suites · 1 suite\(s\) en échec : portables_mac")


if __name__ == "__main__":
    unittest.main()
