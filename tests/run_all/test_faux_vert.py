"""
Faux verts et fuite du lanceur tests/run_all.sh (défauts n° 15, 16, 20 et 23 de la liste des outils copiés), sur un faux dépôt.

    python3 -m unittest discover -s tests/run_all -p test_faux_vert.py

n° 15 : un bilan écrit avec un zéro initial (« 08 ») fait une erreur de calcul qui abandonne la boucle d'affichage, et la fin reste verte.
n° 16 : une suite qui n'a lancé aucun test est verte.
n° 20 : rien ne vérifie que toutes les suites demandées ont été affichées.
n° 23 : au délai dépassé, les lignes de commande (arguments compris) sont copiées dans la sortie et dans le fichier des suites rouges.
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aide_journal_reel  # noqa: E402
import test_run_all as base  # noqa: E402  (module importé, ses classes ne sont pas recollectées)

setUpModule = base.setUpModule
tearDownModule = base.tearDownModule

SHELL_AVEC_ZERO_INITIAL = 'echo "08 réussis, 0 échec(s)"\n'
SHELL_ECHECS_AVEC_ZERO_INITIAL = 'echo "1 réussis, 08 échec(s)"\n'
SHELL_AUCUN_TEST = 'echo "0 réussis, 0 échec(s)"\n'
SUITE_TOUTE_SAUTEE = ("import unittest\nclass T(unittest.TestCase):\n    @classmethod\n"
                      "    def setUpClass(cls): raise unittest.SkipTest('faux saut')\n    def test_a(self): pass\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.racine, True)
        base.poser_listes_du_classeur(self.racine)
        self.scripts = []

    def suite(self, nom, texte):
        dossier = self.racine / "tests" / nom
        dossier.mkdir(parents=True)
        (dossier / f"test_{nom}.py").write_text(texte)

    def shell(self, nom, texte):
        """Une suite shell propre à la fausse racine, inscrite dans sa liste tests/suites_shell.txt."""
        chemin = f"tests/{nom}/test_{nom}.sh"
        (self.racine / "tests" / nom).mkdir(parents=True)
        (self.racine / chemin).write_text(texte)
        self.scripts.append(f"{chemin} {nom} bash")
        (self.racine / "tests" / "suites_shell.txt").write_text("\n".join(sorted(self.scripts)) + "\n")

    def lancer(self, *arguments, script=base.RUN_ALL, **variables):
        env = {k: v for k, v in os.environ.items() if k not in ("PMZILLA_ENTREES_JUGE_CHANGEES", "PMZILLA_NO_EVALS")}
        env.update({"RUN_ALL_ROOT": str(self.racine), "RUN_ALL_DEPS": "", "RUN_ALL_RED_DIR": str(self.racine / "rouges")}, **variables)
        return aide_journal_reel.lancer_sous_profil(["bash", str(script), *arguments], env=env, capture_output=True, text=True, timeout=120)


class BilanAvecZeroInitial(Base):
    """n° 15."""

    def test_la_suite_rouge_qui_suit_un_bilan_08_reste_affichee_et_rouge(self):
        self.shell("aaa", base.SHELL_OK)   # une suite verte avant : c'est elle qui fait la fin verte quand la boucle est abandonnée
        self.shell("alpha", SHELL_AVEC_ZERO_INITIAL)
        self.shell("beta", base.SHELL_KO)
        resultat = self.lancer("aaa", "alpha", "beta")
        self.assertRegex(resultat.stdout, r"beta \(shell\)\s+2 tests · ÉCHEC", resultat.stdout)
        self.assertEqual(resultat.returncode, 1, resultat.stdout)

    def test_des_echecs_ecrits_08_ne_sont_pas_verts(self):
        self.shell("aaa", base.SHELL_OK)
        self.shell("alpha", SHELL_ECHECS_AVEC_ZERO_INITIAL)
        resultat = self.lancer("aaa", "alpha")
        self.assertRegex(resultat.stdout, r"alpha \(shell\)\s+\S+ tests · ÉCHEC", resultat.stdout)
        self.assertEqual(resultat.returncode, 1, resultat.stdout)


class SuiteSansAucunTest(Base):
    """n° 16 : le verdict est lu sur la ligne de la suite (celle que lit aussi le jugement d'une garde)."""

    def test_suite_shell_a_zero_test_rouge(self):
        self.shell("alpha", SHELL_AUCUN_TEST)
        resultat = self.lancer("alpha")
        self.assertRegex(resultat.stdout, r"alpha \(shell\)\s+0 tests · ÉCHEC", resultat.stdout)
        self.assertEqual(resultat.returncode, 1, resultat.stdout)

    def test_suite_python_entierement_sautee_des_la_classe_rouge(self):
        self.suite("alpha", SUITE_TOUTE_SAUTEE)
        resultat = self.lancer("alpha")
        self.assertRegex(resultat.stdout, r"alpha\s+0 tests · ÉCHEC", resultat.stdout)
        self.assertEqual(resultat.returncode, 1, resultat.stdout)


class SuiteJamaisAffichee(Base):
    """n° 20 : une copie du lanceur abandonne sa boucle sur la deuxième suite (la même panne que le n° 15, quelle qu'en soit la cause)."""

    # La fonction d'affichage est dans le lanceur (afficher_suite) jusqu'à la coupe, puis dans le moteur (show_suite) : l'injection suit la fonction.
    ANCRES = (("tests/run_all.sh", "afficher_suite() {\n"), ("tools/suite_engine.sh", "show_suite() {\n"))

    def test_boucle_abandonnee_le_lancement_est_rouge(self):
        depot = base.RUN_ALL.parents[1]
        copie = self.racine / "lanceur"
        (copie / "tests").mkdir(parents=True)
        (copie / "tools").mkdir()
        for outil in (depot / "tools").iterdir():
            if outil.name != "suite_engine.sh":
                (copie / "tools" / outil.name).symlink_to(outil)
        textes = {chemin: (depot / chemin).read_text(encoding="utf-8") for chemin, _ in self.ANCRES if (depot / chemin).exists()}
        places = [(chemin, ancre) for chemin, ancre in self.ANCRES if textes.get(chemin, "").count(ancre) == 1]
        self.assertEqual(len(places), 1, "ancre d'injection introuvable ou double : adapter le test")
        chemin, ancre = places[0]
        textes[chemin] = textes[chemin].replace(ancre, ancre + '  [ "$1" != 1 ] || : $(( 08 ))\n')
        for nom_fichier, texte in textes.items():
            (copie / nom_fichier).write_text(texte, encoding="utf-8")
        for nom in ("alpha", "beta"):
            self.suite(nom, base.SUITE_OK)
        (self.racine / "tests" / "suites_shell.txt").write_text("# aucune suite shell\n")
        self.suite("gamma", base.SUITE_KO)
        resultat = self.lancer("alpha", "beta", "gamma", script=copie / "tests" / "run_all.sh")
        self.assertIn("alpha", resultat.stdout)
        self.assertNotRegex(resultat.stdout, r"(?m)^gamma\s", "l'injection doit empêcher l'affichage")
        self.assertNotIn("tous réussis", resultat.stdout)
        self.assertNotEqual(resultat.returncode, 0, resultat.stdout)


class LignesDeCommandeAuDelai(Base):
    """n° 23."""

    def test_aucun_argument_de_processus_dans_la_sortie_ni_dans_le_fichier_rouge(self):
        secret = "faux-argument-" + "confidentiel"   # fabriqué à l'exécution
        self.suite("alpha", "import time, unittest\nclass T(unittest.TestCase):\n    def test_a(self): time.sleep(60)\n")
        # Faux ps (le vrai, à privilèges, ne s'exécute pas sous le profil de la suite) : il ne rend les arguments que si on les lui demande.
        outils = self.racine / "outils"
        outils.mkdir()
        (outils / "ps").write_text('#!/bin/sh\ncase "$*" in\n  *command*|*args*) echo "123 1 S 00:05 python -c x faux-argument-""confidentiel" ;;\n'
                                   '  *) echo "123 1 S 00:05 python" ;;\nesac\n')
        (outils / "ps").chmod(0o755)
        resultat = self.lancer("alpha", RUN_ALL_SUITE_TIMEOUT="5", PATH=f"{outils}{os.pathsep}{os.environ['PATH']}")
        self.assertIn("délai dépassé", resultat.stdout)
        self.assertIn("run_all : vivant au délai : ", resultat.stdout)   # le diagnostic reste
        rouges = list((self.racine / "rouges").glob("rouge-*.txt"))
        self.assertEqual(len(rouges), 1, resultat.stdout)
        self.assertNotIn(secret, resultat.stdout)
        self.assertNotIn(secret, rouges[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
