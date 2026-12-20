"""Garde de session, reserve 198 : la valeur de `git grep -e` n'est pas lue comme une option, et ne devient pas un contournement.

    bash tests/run_all.sh garde_session

Aucun processus. Le contrôle de la configuration effective de Git est coupé.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402


class GitGrepValeurE(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = Arbre()

    @classmethod
    def tearDownClass(cls):
        cls.a.fermer()

    def refuse(self, cle, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertEqual(self.a.cle(commande), cle)

    def passe(self, commandes):
        for commande in commandes:
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande))

    def test_valeur_de_e_qui_ressemble_a_une_option_est_une_lecture(self):
        self.passe((
            "git grep -n -i -e flow_board -e --open",
            "git grep -n -i -e flow_board -e --open docs",
            "git grep -e --open", "git grep -e -O", "git grep -ne --open x", "git grep -nie --open",
            "git grep -F -e --open", "git grep -c -e --open", "git grep -n -e '--open' -- tools",
            "git grep -l -e '--open' -- 'docs/*.md'", 'git grep -e "--open"', "git grep -e '-O' tools",
            "git grep -e --open-files-in-pager=sh", "git grep -e a -e --upload-pack=x", "git grep -e --exec",
            "git grep -e flow_board", "git grep -n -e flow_board -- tools", "git -C docs grep -e --open",
        ))

    def test_valeur_de_e_ne_cache_pas_une_vraie_option(self):
        self.refuse("A6-commande", (
            "git grep -O x -e y", "git grep -e x -O", "git grep -e x --open-files-in-pager=sh", "git grep -iOsh -e x",
            "git grep -e x -e --open -O", "git grep -e -O -O", "git grep -e x -e y -O", "git grep -e -e -O", "git grep -e a -e -e -O",
            "git grep -e --open --open-files-in-pager=sh x", "git grep -e x --upload-pack=sh", "git grep -e x --exec-path=/tmp",
        ))

    def test_valeur_collee_a_e_est_une_lecture(self):
        self.passe(("git grep -e-O", "git grep -ne--open docs", "git grep -efoo", "git grep -nefoo -- tools", "git grep -ie-O"))

    def test_valeur_collee_a_e_ne_cache_pas_une_vraie_option(self):
        self.refuse("A6-commande", (
            "git grep -efoo -O x", "git grep -nefoo --open-files-in-pager=sh", "git grep -ie-O -O", "git grep -nefoo -iOsh",
        ))

    def test_apres_le_tiret_tout_est_chemin(self):
        self.passe(("git grep -- -O", "git grep -e x -- -O"))


if __name__ == "__main__":
    unittest.main()
