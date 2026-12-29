"""Garde de session (reserve 172) : git tag --list et git tag -l (lecture) ne sont pas refuses, avec ou sans motif, en espace de travail et en worktree.

    bash tests/run_all.sh garde_session

Le refus de la creation, de la suppression et de la signature d'un tag n'est pas teste ici : test_decider.py admet aujourd'hui "git tag v1" (a signaler a Ulysse).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402


class TagListe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def test_listage_admis(self):
        for cwd in (self.a.espace, self.a.wt):
            for commande in ("git tag --list", "git tag -l", "git tag -l 'v*'", "git tag --list 'v*'", "git -C /x tag -l"):
                with self.subTest(commande=commande):
                    self.assertIsNone(self.a.cle(commande, cwd))

    def test_option_abregee_admise(self):
        for cwd in (self.a.espace, self.a.wt):
            with self.subTest(cwd=cwd):
                self.assertIsNone(self.a.cle("git tag --lis", cwd))

    def test_espace_de_travail_inconnu_admis_en_listage(self):
        for commande in ('cd "$X" && git tag -l', 'cd "$X" && git tag --list \'v*\''):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande))

    # guard-radical-removal, D1 : la création d'un tag dans un espace de travail inconnu n'est plus refusée (clé A3 retirée) ; cas admis de test_cles_retirees.py (RestaurerDansLEspace).


if __name__ == "__main__":
    unittest.main()
