"""
Aide de la suite famille_outillage (change train-proof-time-tooling-family, design D1, D2, interface I1) : un dépôt Git jetable qui porte un faux arbre `tests/` et `tools/`, et l'appel du
vrai module `tools/famille_outillage.py` (jamais exécuté sur le vrai dépôt, qui n'est jamais lu : les fichiers du faux arbre sont lus au sommet, par Git).

Le module n'existe pas avant le code : `module()` fait échouer le test sur son absence, pour la bonne raison, test par test.
"""
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "famille_outillage.py"
sys.path.insert(0, str(RACINE / "tools"))
RAISON = "lectures non déterminées"

# la forme d'une aide de tests (ancien tests/l'ancien train retiré/aide) : une déclaration COPIES, un copieur de la classe, une boucle `for nom in COPIES`
AIDE_FORME_REELLE = '''import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
COPIES = ("copie_a.py", "sous/copie_b.sh")
COPIES = COPIES + ("copie_c.py",)


class Depot:
    def copier(self, source, chemin):
        shutil.copy(source, self.dossier / chemin)

    def poser(self):
        for nom in COPIES:
            self.copier(OUTILS / nom, f"tools/{nom}")
'''


def module():
    """Le module testé, ou un échec net quand tools/famille_outillage.py n'existe pas encore."""
    try:
        return importlib.import_module("famille_outillage")
    except ImportError as erreur:
        raise AssertionError(f"tools/famille_outillage.py absent ou illisible : {erreur}")


class AvecArbre(unittest.TestCase):
    """Un dépôt jetable ; `ecrire` puis `valider` ; `lectures(suite)` interroge le sommet (HEAD par défaut)."""

    def setUp(self):
        self.dossier = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-famille-")))
        self.addCleanup(shutil.rmtree, self.dossier, True)
        self.depot = self.dossier / "depot"
        self.depot.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *arguments, depot=None):
        return subprocess.run(["git", "-c", "user.email=t@example.org", "-c", "user.name=test", "-c", "commit.gpgsign=false", *arguments], cwd=depot or self.depot,
                              capture_output=True, text=True, check=True).stdout.strip()

    def ecrire(self, chemin, texte):
        f = self.depot / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")

    def valider(self, message="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def lectures(self, suite, tip="HEAD"):
        return module().lectures(self.depot, tip, suite)

    def indetermine(self, suite, tip="HEAD"):
        self.assertEqual(self.lectures(suite, tip), (None, RAISON))

    def cli(self, *arguments, cwd=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PMZILLA_LAB_", "GIT_"))}
        return subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], cwd=cwd or self.depot, env=env, capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL)
