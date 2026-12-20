"""Aides communes de la suite revue_vers_json (change review-json-converter, tâche 1). Pas de préfixe `test_` : le module n'est pas collecté seul.

Un dépôt Git jetable (deux commits, deux arbres distincts, auteur sentinelle) et un dossier de travail jetable ; l'outil est lancé comme Janus le lance :
`python3 -I tools/revue_vers_json.py <revue> <arbre> --sortie FICHIER [--repo D]`. Jamais le vrai dépôt, jamais le vrai lab.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTILS = RACINE / "tools"
OUTIL = OUTILS / "revue_vers_json.py"
PREFIXE = "revue vers json : "
CONSTAT_1 = ("bug", "tools/a.py", "la borne est fausse")
CONSTAT_2 = ("faille", "tools/b.py", "le chemin n'est pas vérifié")


def exiger_outil():
    """Échoue (rouge) tant que l'outil n'existe pas : sans cela `python3` rendrait 2 pour un script absent et les tests d'usage passeraient à tort."""
    if not OUTIL.is_file():
        raise AssertionError(f"tools/revue_vers_json.py est absent : {OUTIL}")


def env_propre():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    return env


def git(depot, *arguments):
    sortie = subprocess.run(["git", "-c", "user.name=Zorglub Sentinelle", "-c", "user.email=zorglub@example.invalid", "-c", "commit.gpgsign=false", *arguments],
                            cwd=str(depot), env=env_propre(), capture_output=True, text=True, check=True)
    return sortie.stdout.strip()


def entete(forme="complete", modele="opus", sommet="", verdict="passe", bloquants=0):
    return f"revue : forme={forme} ; modele={modele} ; sommet={sommet} ; verdict={verdict} ; bloquants={bloquants}"


def ligne_constat(nature, chemin, raison):
    return f"constat : {nature} ; {chemin} ; {raison}"


class AvecDepot(unittest.TestCase):
    """Un dépôt jetable : self.commit1/self.arbre1 (premier commit), self.commit2/self.arbre2 (second, arbre différent), un dossier self.tmp pour les fichiers."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name).resolve()
        self.depot = self.tmp / "depot"
        self.depot.mkdir()
        git(self.depot, "init", "-q")
        (self.depot / "a.txt").write_text("un\n")
        git(self.depot, "add", "a.txt")
        git(self.depot, "commit", "-q", "-m", "un")
        self.commit1 = git(self.depot, "rev-parse", "HEAD")
        self.arbre1 = git(self.depot, "rev-parse", "HEAD^{tree}")
        (self.depot / "a.txt").write_text("deux\n")
        git(self.depot, "commit", "-q", "-am", "deux")
        self.commit2 = git(self.depot, "rev-parse", "HEAD")
        self.arbre2 = git(self.depot, "rev-parse", "HEAD^{tree}")
        self.sortie = self.tmp / "sortie" / "verdict.json"
        self.sortie.parent.mkdir()

    def revue(self, lignes, nom="revue-argus.md"):
        chemin = self.tmp / nom
        chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        return chemin

    def lancer(self, revue, arbre=None, sortie=None, repo=True, extra=()):
        """Lance l'outil sous python3 -I ; rend le CompletedProcess (texte)."""
        exiger_outil()
        commande = [sys.executable, "-I", str(OUTIL), str(revue), self.arbre1 if arbre is None else arbre, "--sortie", str(self.sortie if sortie is None else sortie)]
        if repo:
            commande += ["--repo", str(self.depot)]
        commande += list(extra)
        return subprocess.run(commande, cwd=str(self.tmp), env=env_propre(), capture_output=True, text=True, timeout=60)

    def lancer_brut(self, *arguments):
        exiger_outil()
        return subprocess.run([sys.executable, "-I", str(OUTIL), *arguments], cwd=str(self.tmp), env=env_propre(), capture_output=True, text=True, timeout=60)

    def verte(self, **champs):
        return self.revue([entete(sommet=champs.pop("sommet", self.commit1), **champs), "Rien à signaler."])

    def rouge(self, constats, bloquants=None, sommet=None):
        n = len(constats) if bloquants is None else bloquants
        return self.revue([entete(sommet=sommet or self.commit1, verdict="a-corriger", bloquants=n), "Constats :", *[ligne_constat(*c) for c in constats]])

    def contenu(self):
        return json.loads(self.sortie.read_text(encoding="utf-8"))

    def assertRefus(self, r, cause=None):
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertFalse(self.sortie.exists(), "un refus ne doit rien écrire")
        self.assertEqual(r.stdout, "")
        if cause is not None:
            self.assertEqual(r.stderr.strip(), f"{PREFIXE}refus : {cause}")
