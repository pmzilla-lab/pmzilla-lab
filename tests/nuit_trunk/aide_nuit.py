"""
Aide commune de la suite nuit_trunk (change test-strategy-night-pass) : dépôt Git jetable à historique linéaire, dossier de données jetable, appel de tools/nuit_trunk.py.
Rien ici ne touche un vrai dépôt, une vraie base ni le vrai dossier de données : tout vit dans un dossier temporaire.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "nuit_trunk.py"
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "essai", "GIT_AUTHOR_EMAIL": "essai@example.invalid",
           "GIT_COMMITTER_NAME": "essai", "GIT_COMMITTER_EMAIL": "essai@example.invalid"}


def hexa(n):
    """Un identifiant de 40 caractères hexadécimaux, stable, pour les essais sans dépôt."""
    return ("%02x" % n) * 20


class Resultat:
    def __init__(self, p):
        self.code, self.sortie, self.erreur = p.returncode, p.stdout, p.stderr
        self.texte = self.sortie + self.erreur

    def json(self):
        return json.loads(self.sortie)


class Banc:
    """Un dépôt jetable (commit initial c0 puis c1..cn, chacun ajoutant un fichier tools/c<i>.txt) et un dossier de données jetable."""

    def __init__(self, test, n=0):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-nuit-trunk-")))
        test.addCleanup(shutil.rmtree, self.tmp, True)
        self.test = test
        self.depot = self.tmp / "depot"
        self.donnees = self.tmp / "donnees"
        self.depot.mkdir()
        self.donnees.mkdir()
        self.git("init", "-q", "-b", "main")
        self.commits = []
        self.valider("tools/base.txt")   # c0, le dernier vert
        for i in range(1, n + 1):
            self.valider(f"tools/c{i}.txt")

    def git(self, *args):
        env = {**os.environ, **GIT_ENV}
        return subprocess.run(["git", "-C", str(self.depot), *args], check=True, capture_output=True, text=True, env=env).stdout.strip()

    def valider(self, chemin):
        f = self.depot / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(chemin + "\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "change " + chemin)
        self.commits.append(self.git("rev-parse", "HEAD"))
        return self.commits[-1]

    def arbre(self, commit):
        return self.git("rev-parse", commit + "^{tree}")

    def ecrire(self, chemin, texte):
        chemin = Path(chemin)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    def ecrire_json(self, chemin, objet):
        return self.ecrire(chemin, json.dumps(objet))

    def bissection(self, jour, rouge, vert, suites, etapes, fautif=None, raison=None):
        """Écrit <données>/nuit/<jour>/bissection.json (format 1, design D2) ; etapes : liste de (commit, verdict)."""
        return self.ecrire_json(self.donnees / "nuit" / jour / "bissection.json",
                                {"format": 1, "sommet_rouge": rouge, "dernier_vert": vert, "suites_rouges": suites,
                                 "etapes": [{"commit": c, "verdict": v} for c, v in etapes], "fautif": fautif, "raison": raison})

    def poussees(self, lignes):
        """lignes : (date ISO, forme, main avant, main après, source du vert) ; <données>/trunk/poussees.tsv, tabulations, sans en-tête."""
        return self.ecrire(self.donnees / "trunk" / "poussees.tsv", "".join("\t".join(ligne) + "\n" for ligne in lignes))

    def selection(self, commit, suites, verdict="vert", complete=False):
        """L'enregistrement de sélection de l'arbre du commit (merge-judge D5) : <données>/selection/<arbre>.json."""
        return self.ecrire_json(self.donnees / "selection" / (self.arbre(commit) + ".json"),
                                {"format": 1, "arbre": self.arbre(commit), "mode": "actif", "verdict": verdict, "plancher": [], "ajouts": [], "coupes": [],
                                 "suites": suites, "complete": complete, "raison": None})

    def nuit(self, *args):
        p = subprocess.run([sys.executable, "-I", str(OUTIL), *map(str, args)], capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=str(self.tmp),
                           env={"PATH": os.environ.get("PATH", ""), "HOME": str(self.tmp), "LC_ALL": "C", **GIT_ENV})
        return Resultat(p)
