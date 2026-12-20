"""Aide des tests de tools/mesures_auteur.py (change reduire-gestes-auteur-mesure, design D1 à D7).

Tout se passe dans un dossier temporaire : dossier de données, dépôt Git jetable (dates d'auteur et de commit posées par variables), dossier des étapes.
Aucun réseau, aucune base, aucun vrai dossier du lab.
"""
import datetime as dt
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))
import mesures_auteur as ma  # noqa: E402

JOUR = dt.date(2026, 12, 5)


def date(jour, heure):
    """Une date Git en UTC : jour 1 = 2026-12-01."""
    return f"2026-12-{jour:02d}T{heure:02d}:00:00+0000"


class Depot(unittest.TestCase):
    """Un dépôt Git jetable sur main, un dossier de données et une variable d'environnement qui les désigne."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ws = self.tmp / "contenu"
        self.ws.mkdir()
        self.donnees = self.tmp / "donnees"
        self.donnees.mkdir()
        patch = mock.patch.dict(os.environ, {"PMZILLA_LAB_DATA": str(self.donnees), "PMZILLA_LAB_WORKSPACE": str(self.ws)})
        patch.start()
        self.addCleanup(patch.stop)
        self.git("init", "-q", "-b", "main")
        self.commit("base", "README", "x\n", date(1, 8))

    def git(self, *args, quand=None):
        env = {"PATH": os.environ["PATH"], "HOME": str(self.tmp), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
        if quand:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = quand
        r = subprocess.run(["git", "-c", "commit.gpgsign=false", "-C", str(self.ws), *args], capture_output=True, text=True, env=env, check=True)
        return r.stdout.strip()

    def commit(self, message, chemin, contenu, quand):
        fichier = self.ws / chemin
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(contenu, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, quand=quand)
        return self.git("rev-parse", "HEAD")

    def tete(self):
        return self.git("rev-parse", "refs/heads/main")

    def fusionner(self, branche, quand):
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", f"Merge branch '{branche}'", branche, quand=quand)
        return self.tete()

    def branche(self, nom):
        self.git("checkout", "-q", "-b", nom, "main")

    def journal(self):
        return self.donnees / "mesures" / "livraison.jsonl"
