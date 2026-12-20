"""Dossier de revue (change review-dossier, tâche 1.1, lignes 3, 4 et 13 de la table Tests) : l'aide Git de D2 (liste fermée, formes exactes, options
refusées avant tout processus, environnement et options toujours passés), l'absence de __pycache__ sous python3 -I, la grammaire 3.9. Écrits avant
l'outil : rouges. Le nom de l'aide est fixé ici : `lire_git(depot, *arguments)` (le groupe 3 le crée tel quel).

    bash tests/run_all.sh dossier_revue
"""
import ast
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide_dossier import Lab, OUTILS, exiger_ecrit, faux_git, journal, outil  # noqa: E402


class Appels:
    """Remplace tous les chemins de lancement connus (subprocess, os.posix_spawn, os.exec*, os.system, os.popen, et les noms importés dans le module de
    l'outil quand il en a) : note chaque lancement ; aucun processus ne part par ces chemins."""

    def __init__(self, module=None):
        self.lancements = []
        self.module = module

    def faux(self, commande, *a, **kw):
        self.lancements.append((commande, kw))
        return subprocess.CompletedProcess(commande, 0, stdout=b"", stderr=b"")

    def __enter__(self):
        cibles = [(subprocess, n) for n in ("run", "Popen", "check_output", "check_call", "call")]
        cibles += [(os, n) for n in ("posix_spawn", "posix_spawnp", "execv", "execve", "execvp", "execvpe", "system", "popen")]
        if self.module is not None:
            cibles += [(self.module, n) for n in ("run", "Popen", "check_output", "check_call", "call", "posix_spawn", "system") if hasattr(self.module, n)]
        self.patchs = [mock.patch.object(cible, nom, side_effect=self.faux) for cible, nom in cibles if hasattr(cible, nom)]
        for p in self.patchs:
            p.start()
        return self

    def __exit__(self, *a):
        for p in self.patchs:
            p.stop()


class ListeFermee(unittest.TestCase):
    """Les refus sont vus par deux témoins : les chemins de lancement remplacés, et un faux git en tête du PATH sur un dépôt jetable de Lab (jamais le vrai
    dépôt : l'aide reçoit le dépôt jetable, jamais le dossier courant). Un refus qui lance Git d'une autre manière est vu par le faux git."""

    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()

    @classmethod
    def tearDownClass(cls):
        cls.lab.fermer()

    def refuse(self, *arguments):
        dr = outil()
        self.assertTrue(hasattr(dr, "lire_git"), "l'aide existe : sans elle, le refus ne prouve rien")
        env, compteur = faux_git(self.lab, seulement_aide=False)
        with mock.patch.dict(os.environ, env), Appels(dr) as appels:
            with self.assertRaises(ValueError):
                dr.lire_git(self.lab.espace, *arguments)
        self.assertEqual(appels.lancements, [], "refus avant tout processus : %r" % (arguments,))
        self.assertEqual(journal(compteur), [], "refus avant tout appel de git, quelle que soit la voie de lancement : %r" % (arguments,))

    def test_sous_commande_hors_liste(self):
        for sous in ("fetch", "write-tree", "update-index", "status", "add", "stash", "gc", "notes", "commit", "config", "checkout", "branch", "push",
                     "pull", "reset", "tag", "update-ref", "init", "clone", "remote", "worktree-add", "hash-object", "mktree", "commit-tree", "reflog",
                     "maintenance", "prune", "repack", "fsck", "remove"):
            with self.subTest(sous=sous):
                self.refuse(sous)

    def test_options_refusees(self):
        for sous in ("diff", "log", "show", "range-diff"):
            for option in ("--output", "--output=/tmp/x", "--no-index", "--ext-diff", "--textconv", "-O/tmp/x", "-Oordre", "--open-files-in-pager"):
                with self.subTest(sous=sous, option=option):
                    self.refuse(sous, option, "HEAD")

    def test_worktree_et_symbolic_ref_en_forme_exacte_seulement(self):
        for forme in (("worktree", "add", "x"), ("worktree", "prune"), ("worktree", "remove", "x"), ("worktree", "list"), ("worktree", "list", "--porcelain", "-z"),
                      ("worktree",), ("symbolic-ref", "HEAD", "refs/heads/x"), ("symbolic-ref", "HEAD"), ("symbolic-ref", "-q", "HEAD", "refs/heads/x"),
                      ("symbolic-ref", "--delete", "HEAD"), ("symbolic-ref", "-q", "refs/heads/main")):
            with self.subTest(forme=forme):
                self.refuse(*forme)

    def test_formes_permises_passent_avec_l_environnement_et_les_options(self):
        dr = outil()
        lab = Lab()
        self.addCleanup(lab.fermer)
        for forme in (("rev-parse", "HEAD"), ("merge-base", "a", "b"), ("diff", "--no-color", "a", "b"), ("log", "a..b"), ("show", "main:f"),
                      ("ls-tree", "-r", "--name-only", "main"), ("worktree", "list", "--porcelain"), ("symbolic-ref", "-q", "HEAD"),
                      ("range-diff", "a..b", "c..d")):
            with self.subTest(forme=forme):
                with Appels(dr) as appels:
                    dr.lire_git(lab.espace, *forme)
                self.assertEqual(len(appels.lancements), 1)
                commande, kw = appels.lancements[0]
                self.assertIsInstance(commande, list, "pas de shell : une liste")
                self.assertFalse(kw.get("shell"), "pas de shell")
                self.assertIsNotNone(kw.get("timeout"), "un délai")
                texte = " ".join(commande)
                for option in ("-c core.fsmonitor=false", "-c core.quotePath=false", "--no-pager"):
                    self.assertIn(option, texte)
                env = kw.get("env") or {}
                self.assertEqual(env.get("GIT_OPTIONAL_LOCKS"), "0")
                self.assertEqual(env.get("GIT_TERMINAL_PROMPT"), "0")


class Bytecode(unittest.TestCase):
    def test_aucun_pycache_sous_python_i_et_lab_paths_importe(self):
        lab = Lab()
        try:
            f = lab.fixtures()
            r = lab.lancer("branche", "refonte", f["branche"])
            exiger_ecrit(self, lab, r, "branche", "refonte", f["sommet"])
            self.assertEqual(sorted(p for p in lab.espace.rglob("__pycache__")), [], "aucun __pycache__ sous la copie de tools/")
            self.assertEqual(sorted(p for p in lab.espace.rglob("*.pyc")), [])
        finally:
            lab.fermer()


class Python39(unittest.TestCase):
    def test_grammaire_3_9_et_premier_import(self):
        source = (OUTILS / "dossier_revue.py").read_text(encoding="utf-8")
        arbre = ast.parse(source, feature_version=(3, 9))
        imports = [n for n in ast.walk(arbre) if isinstance(n, (ast.Import, ast.ImportFrom))]
        premier = min(imports, key=lambda n: (n.lineno, n.col_offset))
        self.assertIsInstance(premier, ast.ImportFrom)
        self.assertEqual((premier.module, [a.name for a in premier.names]), ("__future__", ["annotations"]))


if __name__ == "__main__":
    unittest.main()
