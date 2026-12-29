"""
Garde de session : la forme déléguée npm-ci (change guard-delegation-colima-pinned-shape, tâche 1.8 ; design D9 ; spec tooling-session-guard, exigence « The session guard admits the npm-ci
form exactly » ; règle A8). Écrits AVANT le code, depuis la spec seule.

    uv run tools/pilot.py freeze --check && bash tests/run_all.sh garde_session

La forme admise : l'enveloppe gestes.sh, « npm-ci --worktree <un dossier absolu littéral> », seule dans son appel Bash. Toute autre forme est refusée (clé E-enveloppe). Les décisions de
tools/npm_guard.py sur les npm lancés directement ne changent pas : la suite npm_guard existante reste verte, inchangée. La garde décide sur le texte, aucun processus n'est lancé.
Remplace : rien. Retrait : avec le bac à sable.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aide import Arbre  # noqa: E402

_ARBRE = Arbre()


def tearDownModule():
    _ARBRE.fermer()


H = _ARBRE.home
PREFIXE = f"/bin/bash --noprofile --norc -p {H}/.pmzilla-lab/outils-figes/"
ENVELOPPE = PREFIXE + "gestes.sh "
DOSSIER = f"{H}/PMZilla-Lab/worktrees/wt-x"
ADMISE = ENVELOPPE + f"npm-ci --worktree {DOSSIER}"
HOME_ACCOLADES = "$" + "{HOME}"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = _ARBRE

    def refuse(self, commandes, cle=None):
        for commande in commandes:
            with self.subTest(commande=commande):
                obtenu = self.a.cle(commande, self.a.wt)
                self.assertIsNotNone(obtenu, "admise à tort")
                if cle is not None:
                    self.assertEqual(obtenu, cle)


class FormeAdmise(Base):
    def test_la_forme_unique_passe(self):
        self.assertIsNone(self.a.cle(ADMISE, self.a.wt))
        self.assertIsNone(self.a.cle(ADMISE, self.a.espace))

    def test_lire_ou_nommer_n_est_pas_appeler(self):
        for commande in ("cat ~/.pmzilla-lab/outils-figes/gestes.sh", "grep -n npm-ci ~/.pmzilla-lab/outils-figes/gestes.sh"):
            with self.subTest(commande=commande):
                self.assertIsNone(self.a.cle(commande, self.a.wt))


class FormesRefusees(Base):
    def test_l_enveloppe_hors_de_sa_forme_est_refusee(self):
        forme = ADMISE
        self.refuse((forme.replace(H, "~", 1), f"cd /x && {forme}", f"{forme}; ls", f"{forme} | cat", f"{forme} && ls", f"X=1 {forme}", f"env {forme}", f"{forme} $(id)",
                     f"nohup {forme}", f"exec {forme}", f"time {forme}", f"bash -c '{forme}'", forme.replace("/bin/bash --noprofile --norc -p ", "bash "),
                     forme.replace("/bin/bash --noprofile --norc -p ", "/bin/bash -p --noprofile --norc "), forme.replace(f"{H}/.pmzilla-lab/outils-figes/", f"{H}/.pmzilla-lab/outils-figes/./"),
                     forme.replace("gestes.sh", "../outils-figes/gestes.sh"), forme.replace(H, "$HOME", 1), forme.replace(H, HOME_ACCOLADES, 1)), cle="E-enveloppe")

    def test_les_arguments_hors_de_la_forme_sont_refuses(self):
        self.refuse((ENVELOPPE + "npm-ci", ENVELOPPE + "npm-ci --worktree", ENVELOPPE + f"npm-ci {DOSSIER}", ENVELOPPE + f"npm-ci --worktree={DOSSIER}",
                     ENVELOPPE + f"npm-ci --worktree {DOSSIER} {DOSSIER}", ENVELOPPE + f"npm-ci --worktree {DOSSIER} extra", ENVELOPPE + f"npm-ci --worktree {DOSSIER} install",
                     ENVELOPPE + f"npm-ci --worktree {DOSSIER} add", ENVELOPPE + f"npm-ci --worktree {DOSSIER} --ignore-scripts", ENVELOPPE + f"npm-ci --worktree {DOSSIER} left-pad",
                     ENVELOPPE + f"npm-ci --ignore-scripts --worktree {DOSSIER}", ENVELOPPE + f"npm-ci install --worktree {DOSSIER}", ENVELOPPE + f"npm-ci add --worktree {DOSSIER}",
                     ENVELOPPE + "npm-ci --worktree wt-x", ENVELOPPE + "npm-ci --worktree ../worktrees/wt-x", ENVELOPPE + "npm-ci --worktree ~/PMZilla-Lab/worktrees/wt-x",
                     ENVELOPPE + "npm-ci --worktree $HOME/PMZilla-Lab/worktrees/wt-x", ENVELOPPE + "npm-ci --worktree " + HOME_ACCOLADES + "/PMZilla-Lab/worktrees/wt-x",
                     ENVELOPPE + f"npm-ci --worktree {DOSSIER}/../wt-y", ENVELOPPE + f"npm-ci --worktree {DOSSIER};ls", ENVELOPPE + f"npm-ci --worktree {DOSSIER}/*",
                     ENVELOPPE + f"npm-ci --worktree $(echo {DOSSIER})", ENVELOPPE + f"npm-ci --worktree \"{DOSSIER}\" x", ENVELOPPE + f"npm-ci --worktree {DOSSIER} > /tmp/x",
                     ENVELOPPE + f"npm-ci -- --worktree {DOSSIER}", ENVELOPPE + f"npm-ci --worktree  {DOSSIER}   x"), cle="E-enveloppe")


if __name__ == "__main__":
    unittest.main()
