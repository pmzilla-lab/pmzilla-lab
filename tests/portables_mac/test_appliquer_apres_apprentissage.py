"""
Passe de nuit avancee du 17/12 (argus-bugs.md N1 et argus-couverture.md N4), repris apres la revue d'Argus au sommet 4428735d1 (constat 2) : le design D2 de test-strategy-escapes fait foi. La nuit ECRIT les liens en attente
(`echappements.py apprendre`, dans le dossier de donnees, sans Git) ; `appliquer` est lance ensuite par Janus dans un worktree de la branche apprentissage/<AAAAMMJJ>, puis run_all --avant-poussee et pousser_main.sh.
La nuit ne cree donc ni branche ni commit d'apprentissage, jamais sur main ni dans l'arbre de travail ; ce qu'elle a ecrit est atteignable par ce calcul suivant. Niveau suite (portables_mac) ;
meme montage que test_apprentissage_echappements.py (vrai script, vrai selecteur, racine jetable). Aucun test existant n'est touche.

Hypotheses (Pénélope, reversibles oui) : H-1 la branche est celle que nomme appliquer (apprentissage/<AAAAMMJJ>, jour de la nuit sans tirets), dans le depot de la racine du lab ;
H-2 (ANCIENNE, REPRISE : la nuit cree le worktree et commite) : renversee par D2, ecart d'Amelia releve par Argus ; H-3 une nuit verte ou sans lien ne cree aucun commit d'apprentissage.

    bash tests/run_all.sh portables_mac
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aide_portables import RACINE  # noqa: E402
from test_apprentissage_echappements import CHEMIN, AvecApprentissage  # noqa: E402
from test_nuit_sans_gel import ROUGE_CONTENEUR  # noqa: E402


class AppliquerApresApprendre(AvecApprentissage):
    def setUp(self):
        super().setUp()
        e = self.lab.espace
        (e / "tests" / "socle_poussee.txt").write_text("# plancher\nalpha\n", encoding="utf-8")   # lue par appliquer (le plancher de la fausse racine)
        self.lab.git("add", "-A")
        self.lab.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "un plancher")
        self.branche = "apprentissage/" + self.jour.replace("-", "")
        self.tete = self.lab.git("rev-parse", "HEAD")

    def table(self):
        try:
            texte = self.lab.git("show", self.branche + ":tests/select_suites_appris.tsv")
        except Exception:
            return None
        return [l for l in texte.splitlines() if l.strip() and not l.startswith("#")]

    def test_la_nuit_ne_cree_ni_branche_ni_commit_d_apprentissage(self):                    # N1, D2 : Janus applique, pas la nuit
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.liens(), [(CHEMIN, "beta")], "le lien en attente est ecrit dans le dossier de donnees")
        self.assertEqual(self.lab.git("branch", "--list", "apprentissage/*"), "")
        self.assertEqual(self.lab.git("worktree", "list", "--porcelain").count("worktree "), 1, "aucun worktree laisse")

    def test_ce_que_la_nuit_ecrit_est_atteignable_par_appliquer_de_janus(self):            # N1, N4 : le calcul suivant
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        dossier = Path(tempfile.mkdtemp(prefix="apprentissage-"))
        shutil.rmtree(dossier)
        existe = self.lab.git("branch", "--list", self.branche) != ""     # la nuit d'avant D2 la creait ; apres, c'est Janus qui la cree sur main
        self.lab.git("worktree", "add", "-q", *(["-b", self.branche, str(dossier), "main"] if not existe else [str(dossier), self.branche]))
        self.addCleanup(lambda: self.lab.git("worktree", "remove", "--force", str(dossier)))
        env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "janus", "GIT_AUTHOR_EMAIL": "janus@example.invalid",
               "GIT_COMMITTER_NAME": "janus", "GIT_COMMITTER_EMAIL": "janus@example.invalid"}
        r = subprocess.run(["python3", "-I", str(RACINE / "tools" / "echappements.py"), "appliquer", "--donnees", str(self.lab.donnees), "--jour", self.jour, "--root", str(dossier)],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.table(), [CHEMIN + "\tbeta"])
        self.assertIn("apprentissage : 1 liens", self.lab.git("log", "-1", "--format=%s", self.branche))

    def test_main_et_l_arbre_de_travail_de_la_nuit_ne_sont_pas_touches(self):             # N1
        self.lab.doublure("conteneur", ROUGE_CONTENEUR)
        self.lancer()
        self.assertEqual(self.lab.git("rev-parse", "main"), self.tete)
        self.assertEqual(self.lab.git("status", "--porcelain"), "")

    def test_une_nuit_verte_ne_cree_aucun_commit_d_apprentissage(self):                   # temoin
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0, sortie)
        self.assertEqual(self.lab.git("branch", "--list", "apprentissage/*"), "")


if __name__ == "__main__":
    unittest.main()
