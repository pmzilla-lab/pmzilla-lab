"""
Stratégie de tests, lot 1 (change test-strategy-trunk-push, design D9, tâches 1.6 et 2.3 ; arbitrage d'Ulysse du 10/12, revue d'Argus R1, R13, R16) : la VRAIE copie figée de la route R2, SANS finish_checks.py.

Contrat posé par ce test : dans une copie figée qui ne porte que tools/route_r2.py et tools/causes_r2.py (jamais tools/finish_checks.py), sous `python3 -I` :
  - plage ordinaire sans garde touchée : code 0, aucune cause (scénario « Frozen copy without the checks module ») ; la forme atelier (--listes-depuis) de même ;
  - règle deny retirée : code 1 et la cause « règle deny retirée : ... » (scénario « A deny rule removed ») ; jamais le code 4 d'un module de contrôles absent ;
  - l'enveloppe pousser_main.sh avec ces DEUX outils réels (les trois autres restent de fausses réponses) : une plage ordinaire est poussée (pas de 92 partout) ; une règle deny retirée donne 92 avec la cause et main inchangé ;
  - tools/causes_r2.py est une ligne C de tools/outils_figes/liste.txt (sans tools/finish_checks.py) et une empreinte vérifiée par l'enveloppe : absent ou modifié dans la copie, 97.

    uv run python tests/outils_figes_worktree/test_copie_figee_route_r2.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _racine() -> Path:
    if os.environ.get("PMZILLA_RACINE"):
        return Path(os.environ["PMZILLA_RACINE"])
    return Path(__file__).resolve().parents[2]


RACINE = _racine()
sys.path.insert(0, str(RACINE / "tests" / "outils_figes"))
import test_outils_figes as base  # noqa: E402
from test_enveloppe_pousser_main import BRANCHE, ENVELOPPE, Banc  # noqa: E402

REELS = ("route_r2", "causes_r2")


def git(*args, cwd):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(cwd), "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def copier_reels(dossier: Path):
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in REELS:
        source = RACINE / "tools" / f"{nom}.py"
        assert source.is_file(), f"tools/{nom}.py est à poser (design D9)"
        shutil.copyfile(source, dossier / f"{nom}.py")


class CopieSansControles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.copie = self.base / "copie" / "tools"
        copier_reels(self.copie)
        self.assertFalse((self.copie / "finish_checks.py").exists())
        self.repo = self.base / "depot"
        (self.repo / ".claude" / "deny").mkdir(parents=True)
        git("init", "-q", cwd=self.repo)
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.repo)
        (self.repo / ".claude" / "deny" / "01-a.txt").write_text("Bash(dd:*)\nBash(rm:*)\n", encoding="utf-8")
        (self.repo / "a.txt").write_text("a\n", encoding="utf-8")
        git("add", "-A", cwd=self.repo)
        git("commit", "-q", "-m", "i", cwd=self.repo)
        git("checkout", "-q", "-b", "feat/x", cwd=self.repo)

    def lance(self, *args):
        return subprocess.run([sys.executable, "-I", str(self.copie / "route_r2.py"), *args], cwd=str(self.repo), capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "HOME": str(self.repo)})

    def valider(self):
        git("add", "-A", cwd=self.repo)
        git("commit", "-q", "-m", "m", cwd=self.repo)

    def test_plage_ordinaire_les_causes_sont_calculees_et_aucune_n_est_nommee(self):
        (self.repo / "a.txt").write_text("b\n", encoding="utf-8")
        self.valider()
        r = self.lance("main...feat/x", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout), {"format": 1, "causes": [], "raison": None, "chemins_r2": []})   # R-20261210-151 : le champ chemins_r2 est toujours émis

    def test_chemins_r2_est_emis_sans_finish_checks(self):
        (self.repo / "CLAUDE.md").write_text("x\n", encoding="utf-8")
        self.valider()
        r = self.lance("main...feat/x", "--json")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["chemins_r2"], ["CLAUDE.md"])

    def test_une_regle_deny_retiree_est_une_cause(self):
        (self.repo / ".claude" / "deny" / "01-a.txt").write_text("Bash(rm:*)\n", encoding="utf-8")
        self.valider()
        r = self.lance("main...feat/x", "--json")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["causes"], ["règle deny retirée : Bash(dd:*)"])

    def test_un_skill_de_posture_ne_renvoie_rien_par_la_copie_figee(self):
        # guard-r2-postures-out, H-13, scénario « Posture skill through the frozen copy » : avant, ce chemin était de la route R2 (code 1)
        (self.repo / ".claude" / "skills" / "pmzilla-discovery").mkdir(parents=True)
        (self.repo / ".claude" / "skills" / "pmzilla-discovery" / "SKILL.md").write_text("une instruction sans commande refusée\n", encoding="utf-8")
        self.valider()
        r = self.lance("main...feat/x", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout), {"format": 1, "causes": [], "raison": None, "chemins_r2": []})

    def test_la_forme_atelier_sans_finish_checks(self):
        (self.repo / "a.txt").write_text("b\n", encoding="utf-8")
        self.valider()
        r = self.lance("main...feat/x", "--json", "--listes-depuis", str(self.repo))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["causes"], [])

    def test_la_forme_atelier_nomme_la_meme_regle_retiree(self):
        (self.repo / ".claude" / "deny" / "01-a.txt").write_text("Bash(rm:*)\n", encoding="utf-8")
        self.valider()
        r = self.lance("main...feat/x", "--json", "--listes-depuis", str(self.repo))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("règle deny retirée : Bash(dd:*)", json.loads(r.stdout)["causes"])


class ListeFermee(unittest.TestCase):
    def lignes(self):
        texte = (RACINE / "tools" / "outils_figes" / "liste.txt").read_text(encoding="utf-8")
        return [l.strip() for l in texte.splitlines() if l.strip() and not l.lstrip().startswith("#")]

    def test_causes_r2_est_une_ligne_c_et_finish_checks_n_y_est_pas(self):
        lignes = self.lignes()
        self.assertIn("C tools/causes_r2.py", lignes)
        self.assertIn("C tools/route_r2.py", lignes)
        self.assertNotIn("C tools/finish_checks.py", lignes)

    def test_l_enveloppe_verifie_l_empreinte_de_causes_r2(self):
        texte = (RACINE / "tools" / "outils_figes" / ENVELOPPE).read_text(encoding="utf-8")
        ligne = next(l for l in texte.splitlines() if l.startswith("fige_verifier "))
        self.assertIn("copie/tools/causes_r2.py", ligne.split())


class BancReel(Banc):
    """Le banc de l'enveloppe, avec la route R2 et son module de causes REELS dans la copie figée (les trois autres outils : fausses réponses)."""

    def installer(self, texte=None):
        super().installer(texte)
        copier_reels(self.figes / "copie" / "tools")
        self.releve()

    def deny_sur_main(self):
        self.git("checkout", "-q", "main")
        self.ecrire(self.workspace / ".claude" / "deny" / "01-a.txt", "Bash(dd:*)\nBash(rm:*)\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "deny")
        self.git("push", "-q", "origin", "main")
        self.main_avant = self.main()
        self.mettre_a_jour_vert(self.main_avant)

    def test_une_plage_ordinaire_est_poussee_pas_de_92_partout(self):
        self.prets()
        r = self.va(BRANCHE)
        self.pousse(r)
        self.assertNotIn("renvoi en route R2", self.sortie(r))

    def test_une_regle_deny_retiree_92_avec_la_cause_et_main_inchange(self):
        self.deny_sur_main()
        self.git("checkout", "-q", "-b", "feat/retrait-deny")
        self.commit(".claude/deny/01-a.txt", "Bash(rm:*)\n", "retrait")
        self.sommet = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "main")
        self.prets()
        r = self.va("feat/retrait-deny")
        self.refus(r, 92, "renvoi en route R2 : règle deny retirée : Bash(dd:*)")

    def test_causes_r2_absent_de_la_copie_97(self):
        (self.figes / "copie" / "tools" / "causes_r2.py").unlink()
        self.releve()
        self.prets()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 97, self.sortie(r))
        self.assertEqual(self.main(), self.main_avant)
        self.assertEqual(self.origine(), self.main_avant)

    def test_causes_r2_modifie_apres_le_releve_97(self):
        chemin = self.figes / "copie" / "tools" / "causes_r2.py"
        chemin.write_text(chemin.read_text(encoding="utf-8") + "\n# modifié\n", encoding="utf-8")
        self.prets()
        r = self.va(BRANCHE)
        self.assertEqual(r.returncode, 97, self.sortie(r))
        self.assertEqual(self.main(), self.main_avant)
        self.assertEqual(self.origine(), self.main_avant)


if __name__ == "__main__":
    unittest.main()
