"""
Passe de nuit avancee du 17/12 (argus-bugs.md N5, decision de l'auteur 17:06 : o ; recommandation d'Argus : lecture a main) : le plancher avant poussee est la liste tests/socle_poussee.txt de main, pas celle de
l'arbre de la branche : une branche qui reduit la liste ne reduit pas son propre plancher. Ici le repli du lanceur (outil absent ou en echec : liste entiere) ; la lecture de la liste par
`echappements.py socle` est testee dans tests/echappements/test_passe_1217.py.
Hypothese H-1 (Pénélope, reversible oui) : « main » est la branche locale main de la racine du lanceur (celle que partage le worktree), avec origin/main au meme commit dans cette fausse racine.

    python3 -m unittest discover -s tests/run_all -v
"""
import unittest

from aide_avant_poussee import DepotFaux


class PlancherLuAMain(DepotFaux):
    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")
        self.ecrire("tests/socle_poussee.txt", "# plancher de main\nbeta\ngamma\n")
        self.valider("le plancher de main")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "feat/x")
        self.git("-c", "user.email=t@example.org", "-c", "user.name=test", "rebase", "-q", "main")
        self.ecrire("tests/socle_poussee.txt", "# la branche reduit le plancher\nbeta\n")
        self.valider("la branche reduit le plancher")

    def test_outil_absent_la_liste_entiere_est_celle_de_main(self):
        self.ecrire_durees({"alpha": 100, "beta": 60, "gamma": 70})
        resultat = self.lancer("--avant-poussee", RUN_ALL_PLAFOND_S="1")      # le reste, non exige, est coupe : seul le plancher lance beta et gamma
        self.assertEqual(resultat.returncode, 0, resultat.stdout)
        self.assertIn("socle : liste entière (calcul impossible)", resultat.stdout)
        self.assertTrue({"beta", "gamma"} <= self.suites_lancees(), "gamma est dans le plancher de main : la branche ne peut pas le retirer")


if __name__ == "__main__":
    unittest.main()
