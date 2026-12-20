"""Garde de session : `-c core.editor=true` admis seulement pour finir un rebase résolu (change reduire-gestes-auteur-session, D10 ; décision de la session, règle (5)).

Admis, et rien d'autre : `git [-C <dossier>] -c core.editor=true rebase --continue` et, quand un rebase est en cours dans le dépôt visé (son dossier Git tient
rebase-merge ou rebase-apply), `git [-C <dossier>] -c core.editor=true commit --no-edit`. Une autre valeur, une autre sous-commande, un autre argument, ou un état
du rebase faux ou illisible gardent le refus A6-reglage (« réglage git hors liste blanche »). La décision est la fonction pure `editeur_admis(args, etat_rebase)` ;
l'état se lit à part, sans lancer git (`etat_du_rebase`).

    bash tests/run_all.sh garde_session
"""
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, g  # noqa: E402


class FonctionPure(unittest.TestCase):
    def test_les_deux_commandes_admises(self):
        e = g.editeur_admis
        self.assertTrue(e(["-c", "core.editor=true", "rebase", "--continue"], False))
        self.assertTrue(e(["-C", "/x", "-c", "core.editor=true", "rebase", "--continue"], None))
        self.assertTrue(e(["-c", "core.editor=true", "-C", "/x", "rebase", "--continue"], False))
        self.assertTrue(e(["-c", "Core.Editor=true", "rebase", "--continue"], False))
        self.assertTrue(e(["-c", "core.editor=true", "commit", "--no-edit"], True))
        self.assertTrue(e(["-C", "/x", "-c", "core.editor=true", "commit", "--no-edit"], True))

    def test_le_commit_exige_un_rebase_en_cours(self):
        for etat in (False, None):
            self.assertFalse(g.editeur_admis(["-c", "core.editor=true", "commit", "--no-edit"], etat), etat)

    def test_autre_valeur_sous_commande_ou_argument(self):
        e = g.editeur_admis
        for args in (["-c", "core.editor=vim", "rebase", "--continue"], ["-c", "core.editor=True", "rebase", "--continue"], ["-c", "core.editor=", "rebase", "--continue"],
                     ["-c", "core.editor=/usr/bin/true", "rebase", "--continue"], ["-c", "core.editor", "rebase", "--continue"],
                     ["-c", "core.editor=true", "status"], ["-c", "core.editor=true", "rebase", "--skip"], ["-c", "core.editor=true", "rebase", "--abort"],
                     ["-c", "core.editor=true", "rebase", "main"], ["-c", "core.editor=true", "rebase", "--continue", "--exec", "x"],
                     ["-c", "core.editor=true", "rebase", "-i", "--continue"], ["-c", "core.editor=true", "commit", "--no-edit", "-m", "x"],
                     ["-c", "core.editor=true", "commit", "--amend", "--no-edit"], ["-c", "core.editor=true", "commit", "-m", "x"], ["-c", "core.editor=true", "commit"],
                     ["-c", "core.editor=true", "-c", "core.editor=true", "rebase", "--continue"], ["-c", "core.editor=true", "-c", "core.editor=vim", "rebase", "--continue"],
                     ["-c", "core.editor=true", "--git-dir=/x", "rebase", "--continue"], ["-c", "core.editor=true", "--work-tree", "/x", "rebase", "--continue"],
                     ["-c", "core.editor=true"], ["rebase", "--continue"], ["-c", "core.editor=true", "merge", "--continue"], ["-c", "core.editor=true", "cherry-pick", "--continue"]):
            with self.subTest(args=args):
                self.assertFalse(e(args, True))

    def test_etat_du_rebase_lu_sans_git(self):
        a = Arbre()
        self.addCleanup(a.fermer)
        self.assertIsNone(g.etat_du_rebase(None))
        self.assertIsNone(g.etat_du_rebase(os.path.join(a.tmp, "absent")))
        depot = os.path.join(a.tmp, "depot")
        os.makedirs(os.path.join(depot, ".git"))
        self.assertFalse(g.etat_du_rebase(depot))
        for nom in ("rebase-merge", "rebase-apply"):
            os.mkdir(os.path.join(depot, ".git", nom))
            self.assertTrue(g.etat_du_rebase(depot), nom)
            os.rmdir(os.path.join(depot, ".git", nom))
        os.makedirs(os.path.join(depot, "sous", "dossier"))
        self.assertFalse(g.etat_du_rebase(os.path.join(depot, "sous", "dossier")))
        gitdir = os.path.join(a.tmp, "gitdir-lie")
        os.makedirs(os.path.join(gitdir, "rebase-merge"))
        lie = os.path.join(a.tmp, "lie")
        os.makedirs(lie)
        Path(lie, ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
        self.assertTrue(g.etat_du_rebase(lie))
        Path(lie, ".git").write_text("pas un renvoi\n", encoding="utf-8")
        self.assertIsNone(g.etat_du_rebase(lie))


class DansLaGarde(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()
        cls.depot = os.path.join(cls.a.tmp, "depot-jetable")
        os.makedirs(cls.depot)
        subprocess.run(["git", "init", "-q", "-b", "main", cls.depot], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def cle(self, commande, cwd=None):
        return self.a.cle(commande, cwd or self.a.wt)

    def test_rebase_continue_admis_avec_et_sans_C(self):
        self.assertIsNone(self.cle("git -c core.editor=true rebase --continue"))
        self.assertIsNone(self.cle(f"git -C {self.a.wt} -c core.editor=true rebase --continue"))
        self.assertIsNone(self.cle(f"git -c core.editor=true -C {self.a.wt} rebase --continue"))
        self.assertIsNone(self.cle("git -c CORE.EDITOR=true rebase --continue"))

    def test_commit_no_edit_pendant_un_rebase_puis_refuse_apres(self):
        rebase = os.path.join(self.depot, ".git", "rebase-merge")
        commande = "git -c core.editor=true commit --no-edit"
        self.assertEqual(self.cle(commande, self.depot), "A6-reglage")   # aucun rebase
        os.mkdir(rebase)
        try:
            self.assertIsNone(self.cle(commande, self.depot))
            self.assertIsNone(self.cle(f"git -C {self.depot} -c core.editor=true commit --no-edit"))
            self.assertEqual(self.cle("git -c core.editor=true commit --no-edit -m x", self.depot), "A6-reglage")
            self.assertEqual(self.cle("git -c core.editor=true commit --amend --no-edit", self.depot), "A6-reglage")
        finally:
            os.rmdir(rebase)
        self.assertEqual(self.cle(commande, self.depot), "A6-reglage")   # rebase fini
        self.assertEqual(self.cle(commande, self.a.wt), "A6-reglage")    # dossier sans dépôt : état illisible

    def test_autres_formes_toujours_refusees(self):
        for commande in ("git -c core.editor=vim rebase --continue", "git -c core.editor=true status", "git -c core.editor=true rebase --skip",
                         "git -c core.editor=x status", "git -c core.editor=true log", "git -c core.editor=true rebase --abort", "git -c core.editor=true commit -m x",
                         "git -c core.hookspath=/x rebase --continue", "git -c core.editor=true -c core.hookspath=/x rebase --continue",
                         "git -c core.editor=true -c core.quotepath=false status", "git -c core.editor=true rebase --continue --exec x"):
            with self.subTest(commande=commande):
                self.assertEqual(self.cle(commande), "A6-reglage", commande)

    def test_les_reglages_de_la_liste_blanche_ne_changent_pas(self):
        for commande in ("git -c core.quotepath=false status", "git -c color.ui=always log", "git -c advice.detachedHead=false log"):
            self.assertIsNone(self.cle(commande), commande)
        self.assertIsNone(self.cle("GIT_EDITOR=true git rebase --continue"))


if __name__ == "__main__":
    unittest.main()
