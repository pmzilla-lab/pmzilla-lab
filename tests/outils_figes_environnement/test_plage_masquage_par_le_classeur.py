"""
Change test-strategy-switchover-follow-up, item 3 (design D3 ; spec tooling-simple-push) : la plage du masquage et le sélecteur donnent la réponse du classeur.
Scénarios : « Masking range through the classifier », « Same answer for every reader ».
Banc : dépôt jetable avec origin/main ; clearance_masquage.py est copié SEUL (avec registre.py, lab_paths.py et voie_protegee.py, que la copie figée détient déjà) et lancé sous python -I ;
le sélecteur (tools/select_suites.py --passe-mac-exigee) et le classeur (tools/voie_protegee.py --json, champ "masquage") jugent la même plage.

    python3 tests/outils_figes_environnement/test_plage_masquage_par_le_classeur.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(os.environ["PMZILLA_RACINE"]) if os.environ.get("PMZILLA_RACINE") else Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
EXIGEE = "select_suites : passe Mac : exigée\n"
NON_EXIGEE = "select_suites : passe Mac : non exigée\n"


class Banc(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dossier = Path(self._tmp.name).resolve()
        self.repo = self.dossier / "depot"
        self.copie = self.dossier / "copie" / "tools"
        self.copie.mkdir(parents=True)
        self.repo.mkdir()
        for m in ("clearance_masquage.py", "registre.py", "lab_paths.py", "voie_protegee.py"):
            shutil.copy(OUTILS / m, self.copie / m)
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.ecrire("tools/finish_masking_paths.txt", "db/migrations/\ntools/flow_views.py\n")
        self.ecrire("tools/voie_protegee_paths.txt", "tools/seul_unique.py\n")
        self.ecrire("README.md", "base\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", *args], cwd=self.repo, env={**ENV, "HOME": str(self.dossier)},
                              capture_output=True, text=True, check=True).stdout.strip()

    def ecrire(self, chemin, texte="x\n"):
        p = self.repo / chemin
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte, encoding="utf-8")

    def sommet(self, *chemins):
        for c in chemins:
            self.ecrire(c, "modifié\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "m")
        return self.git("rev-parse", "HEAD")

    def lancer(self, outil, *args):
        return subprocess.run([sys.executable, "-I", str(outil), *args], cwd=self.repo, capture_output=True, text=True, env={**ENV, "HOME": str(self.dossier)})

    def plage(self, sommet):
        r = self.lancer(self.copie / "clearance_masquage.py", "masking-range", f"{self.base}...{sommet}", "--repo", str(self.repo), "--json")
        return r.returncode, json.loads(r.stdout)["paths"] if r.stdout.strip() else None

    def classeur(self, sommet):
        r = self.lancer(OUTILS / "voie_protegee.py", f"{self.base}...{sommet}", "--json")
        return r.returncode, json.loads(r.stdout)

    def selecteur(self, sommet):
        r = subprocess.run([sys.executable, str(OUTILS / "select_suites.py"), "--root", str(self.repo), "--passe-mac-exigee", f"{self.base}...{sommet}"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout


class PlageParLeClasseur(Banc):
    def test_scenario_la_plage_du_masquage_est_le_champ_masquage_du_classeur(self):
        sommet = self.sommet("db/migrations/002.sql", "tools/seul_unique.py")
        code, paths = self.plage(sommet)
        _, j = self.classeur(sommet)
        self.assertEqual(code, 1)
        self.assertEqual(paths, j["masquage"])
        self.assertEqual(paths, ["db/migrations/002.sql"])

    def test_la_plage_sans_chemin_du_masquage_donne_0_et_aucun_chemin(self):
        sommet = self.sommet("tools/seul_unique.py", "docs/a.md")
        self.assertEqual(self.plage(sommet), (0, []))
        self.assertEqual(self.classeur(sommet)[1]["masquage"], [])


class MemeReponsePourTousLesLecteurs(Banc):
    def test_scenario_le_selecteur_exige_la_passe_exactement_quand_le_classeur_liste_un_chemin(self):
        cas = {"masquage seul": ("db/migrations/003.sql",), "liste unique seule": ("tools/seul_unique.py",), "ordinaire": ("docs/a.md",), "les deux": ("db/migrations/004.sql", "tools/seul_unique.py")}
        for nom, chemins in cas.items():
            with self.subTest(cas=nom):
                sommet = self.sommet(*chemins)
                code, j = self.classeur(sommet)
                self.assertEqual(self.selecteur(sommet), EXIGEE if j["chemins"] else NON_EXIGEE)
                code_plage, paths = self.plage(sommet)
                self.assertEqual(paths, j["masquage"])
                self.base = sommet


if __name__ == "__main__":
    unittest.main()
