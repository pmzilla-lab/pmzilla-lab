"""Garde de session : écritures du shell vers tools/relais_session.py (constat 3 de la revue v5 du change reduire-gestes-r2).

relais_session.py est dans FICHIERS_TOOLS_PROTEGES : les mêmes formes d'écriture que vers les autres outils protégés reçoivent la clé C dans l'espace de
travail et dans le run, et passent dans un worktree. Une commande illisible qui nomme le fichier est refusée (mot surveillé, D1) ; une commande du relais
lui-même reste admise.

    bash tests/run_all.sh garde_session
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre, g  # noqa: E402

CIBLE = "tools/relais_session.py"


def ecritures(arbre):
    return ("echo x >> " + CIBLE, "echo x > " + CIBLE, "tee " + CIBLE, "sed -i s/a/b/ " + CIBLE, "cp /tmp/x " + CIBLE, "mv x " + CIBLE,
            "rm " + CIBLE, "touch " + CIBLE, "chmod +x " + CIBLE, f"echo x > {arbre.espace}/{CIBLE}")


class RelaisSessionProtege(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def test_ecritures_refusees_dans_l_espace_de_travail(self):
        for commande in ecritures(self.a):
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd=self.a.espace), "C")

    def test_ecritures_refusees_dans_le_run(self):
        for commande in ecritures(self.a)[:-1] + (f"echo x > {self.a.run}/{CIBLE}",):
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd=self.a.run), "C")

    def test_ecritures_admises_dans_un_worktree(self):
        for commande in ecritures(self.a)[:-1] + (f"echo x > {self.a.wt}/{CIBLE}",):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, cwd=self.a.wt))

    def test_depuis_un_worktree_les_copies_protegees_restent_refusees(self):
        for commande in (f"echo x > {self.a.espace}/{CIBLE}", f"tee {self.a.run}/{CIBLE}", "echo x > ~/PMZilla-Lab/workspace/" + CIBLE):
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd=self.a.wt), "C")

    def test_commande_illisible_nommant_le_relais_refusee(self):
        for commande in (f"echo 'x > {CIBLE}", f"cat {CIBLE} '", "ls relais_session.py \"", f"echo $(cat {CIBLE}"):
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande, cwd=self.a.espace), "entree-illisible")

    def test_commande_illisible_sans_le_nom_passe(self):
        self.assertIsNone(self.a.cle("echo 'abc", cwd=self.a.espace))

    def test_commande_du_relais_admise(self):
        for cwd in (self.a.espace, self.a.wt):
            for commande in ("python3 -I tools/relais_session.py reprendre", "python3 -I tools/relais_session.py reprendre --verifier"):
                with self.subTest(commande=commande, cwd=cwd):
                    self.assertIsNone(self.a.cle(commande, cwd=cwd))

    def test_lecture_permise(self):
        for commande in ("cat " + CIBLE, "sed -n 1,5p " + CIBLE, "head -20 " + CIBLE):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, cwd=self.a.espace))


if __name__ == "__main__":
    unittest.main()
