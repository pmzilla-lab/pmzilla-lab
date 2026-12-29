"""
Stratégie de tests, lot 1 (change test-strategy-trunk-push, design D10 ; revue d'Argus tour 3, G4 ; arbitrage d'Ulysse du 10/12) : L'ENVELOPPE LANCE run_worktree.sh DEPUIS LA COPIE FIGÉE, jamais depuis la session.

Contrat posé par ce test (tools/outils_figes/pousser_main.sh) : le rattrapage et la mise à jour qui suit la poussée lancent copie/tools/run_worktree.sh (ligne C de tools/outils_figes/liste.txt, empreinte vérifiée),
le dépôt de la session étant le dossier courant ; le tools/run_worktree.sh de l'arbre de travail de la session (même modifié sans commit) n'est JAMAIS lancé ; une copie absente : refus avant toute action
(95 ou 97), rien n'est poussé, rien n'est lancé. Le banc (test_enveloppe_pousser_main.py) pose un canari au tools/run_worktree.sh du dépôt (journal run_session.txt) et le faux de la copie (run_worktree.txt).

    uv run python tests/outils_figes_pousser/test_enveloppe_pousser_main_run_fige.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# aide de l'origine (test-strategy-slow-suites-split, D5.3) : test_enveloppe_pousser_main.py et aide_porte_nouvelle.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "outils_figes"))
from test_enveloppe_pousser_main import BRANCHE, RACINE, Banc  # noqa: E402


class RunFige(Banc):
    def session(self):
        p = self.aux / "run_session.txt"
        return p.read_text(encoding="utf-8").splitlines() if p.exists() else []

    def test_le_rattrapage_et_la_mise_a_jour_viennent_de_la_copie_figee(self):
        (self.aux / "derriere").write_text("1\n", encoding="utf-8")
        self.prets()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 0, self.sortie(r))
        self.assertEqual(self.appels_run().count("update"), 2, self.appels_run())
        self.assertEqual(self.session(), [], "le run_worktree.sh de la session a été lancé")

    def test_un_run_worktree_modifie_sans_commit_dans_la_session_n_est_jamais_lance(self):
        (self.aux / "derriere").write_text("1\n", encoding="utf-8")
        (self.workspace / "tools" / "run_worktree.sh").write_text("#!/bin/bash\necho PIRATE >> " + str(self.aux / "run_session.txt") + "\nexit 0\n", encoding="utf-8")
        for cible in (BRANCHE,):
            with self.subTest(cible=cible):
                self.va(cible)
                self.assertEqual(self.session(), [], "le run_worktree.sh modifié de la session s'est exécuté")

    def test_copie_absente_refus_avant_toute_action(self):
        self.prets()
        (self.aux / "derriere").write_text("1\n", encoding="utf-8")
        (self.figes / "copie" / "tools" / "run_worktree.sh").unlink()
        self.releve()
        r = self.va(BRANCHE)
        self.assertIn(r.returncode, (95, 97), self.sortie(r))
        self.assertTrue(r.stderr.strip(), "un refus s'explique")
        self.assertEqual(self.main(), self.main_avant)
        self.assertEqual(self.origine(), self.main_avant)
        self.assertEqual(self.appels_run(), [])
        self.assertEqual(self.session(), [])
        self.assertEqual(self.appels(), [], "un contrôle a été lancé avant le refus")
        self.assertEqual(self.ligne_poussees(), [])

    def test_l_enveloppe_pose_la_variable_du_depot_a_chaque_appel_de_la_copie(self):
        (self.aux / "derriere").write_text("1\n", encoding="utf-8")
        self.prets()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 0, self.sortie(r))
        lignes = (self.aux / "depot-run.txt").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lignes), 3, lignes)   # status, update (rattrapage), update (poussée)
        self.assertEqual({str(Path(l).resolve()) for l in lignes}, {str(self.workspace.resolve())}, lignes)

    def test_un_status_code_3_refuse_l_appel_avec_un_message(self):
        # le rattrapage ne finit jamais en « ne rien faire » silencieux : code 3 (dépôt introuvable) = refus net de l'enveloppe, rien n'est poussé ni mis à jour
        (self.aux / "statut").write_text("3\n", encoding="utf-8")
        self.prets()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 95, self.sortie(r))
        self.assertTrue(r.stderr.strip(), "un refus s'explique")
        self.assertNotIn("update", self.appels_run())
        self.assertEqual(self.main(), self.main_avant)
        self.assertEqual(self.origine(), self.main_avant)
        self.assertEqual(self.ligne_poussees(), [])
        self.assertNotIn("dossier d'exécution : code 0", self.sortie(r))


class CopieFigeeReelle(unittest.TestCase):
    """Le VRAI tools/run_worktree.sh, copié hors d'un dépôt comme la copie figée, trouve le dépôt de développement par la variable PMZILLA_RUN_DEPOT, jamais par le dossier courant ; sans la variable, refus net (code 3, message), même depuis le dossier d'un dépôt."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        copie = self.base / "copie" / "tools"
        copie.mkdir(parents=True)
        for nom in ("run_worktree.sh", "lab_paths.sh"):
            shutil.copy(RACINE / "tools" / nom, copie / nom)
        self.script = copie / "run_worktree.sh"
        self.depot = self.base / "depot"
        self.depot.mkdir()
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.base), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
        for args in (["init", "-q"], ["symbolic-ref", "HEAD", "refs/heads/main"], ["commit", "-q", "--allow-empty", "-m", "i"]):
            subprocess.run(["git", *args], cwd=self.depot, env=env, check=True, capture_output=True)

    VARIABLE = "PMZILLA_RUN_DEPOT"   # nom d'exemple de l'arbitrage d'Ulysse, au choix d'Amelia : à aligner ici si elle en prend un autre

    def lance(self, cwd, *args, depot=None):
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.base), "PMZILLA_LAB_RUN": str(self.base / "run"), "PMZILLA_LAB_DATA": str(self.base / "data")}
        if depot is not None:
            env[self.VARIABLE] = str(depot)
        return subprocess.run(["/bin/bash", str(self.script), *args], cwd=str(cwd), capture_output=True, text=True, env=env)

    def test_le_depot_vient_de_la_variable_explicite(self):
        # dossier d'exécution absent (4) : le dépôt de développement a bien été pris dans la variable ; « introuvable » (3) est la défaillance de la copie figée
        r = self.lance(self.base, "status", depot=self.depot)
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)

    def test_sans_variable_code_3_meme_depuis_le_dossier_d_un_depot(self):
        # pas d'heuristique : le dossier courant n'est jamais un repli
        r = self.lance(self.depot, "status")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue((r.stdout + r.stderr).strip(), "un refus s'explique")

    def test_variable_invalide_code_3(self):
        hors = self.base / "hors"
        hors.mkdir()
        for nom, valeur in (("dossier sans dépôt", hors), ("chemin absent", self.base / "absent"), ("vide", "")):
            with self.subTest(cas=nom):
                r = self.lance(self.depot, "status", depot=valeur)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertTrue((r.stdout + r.stderr).strip(), "un refus s'explique")


if __name__ == "__main__":
    unittest.main()
