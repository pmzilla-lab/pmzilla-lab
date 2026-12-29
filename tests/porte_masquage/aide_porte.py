"""Aides des tests de la porte du masquage (change trains-sans-auteur, tranche 2, groupe 7) : un dépôt Git jetable avec un distant, une prédiction, une revue et une mesure fixes.

Faux déclaré : le tools/ci_local.sh de chaque arbre exporté est un faux script qui imprime les lignes de compte `ci_passage : mesure masquage : <vue> : <cellules> <masquees>` et de clé lues dans
tools/fixe-mesure.txt de l'arbre où il tourne (le code propre de chaque arbre, sans conteneur ni base) ; risque non couvert : le vrai mode `mesure-masquage` du conteneur, ses migrations, son chargeur
et son lecteur (tests/ci_local, et la mesure de la tâche 7.5).
"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tools"))

CHANGE = "demo-change"
BRANCHE = f"feat/{CHANGE}-t2"
PREDICTION = f"openspec/changes/{CHANGE}/prediction-masquage.json"

FAUX_CI_LOCAL = """#!/bin/bash
# faux déclaré : imprime la mesure fixée par l'arbre où il tourne
racine="$(cd "$(dirname "$0")/.." && pwd)"
cat "$racine/tools/fixe-mesure.txt"
exit "$(cat "$racine/tools/fixe-code.txt" 2>/dev/null || echo 0)"
"""


def outil():
    """Le module sous test, importé dans chaque test : tant qu'il n'existe pas, chaque test échoue seul."""
    return importlib.import_module("porte_masquage")


def prediction(vues=None, decision=None):
    vues = vues if vues is not None else [{"vue": "v_demo", "masquees_ecart_pct": {"min": 0, "max": 15}, "demasquees": "aucune"}]
    return {"format": 1, "vues": vues, "decision": decision}


def texte(objet):
    return json.dumps(objet, indent=2) + "\n"


def _empreinte(n):
    return f"{n:064x}"


def entree(vue="v_demo", cellules=100, main=27, branche=30, demasquees=0, inconnues=0, dans_contrat=True):
    """Une vue de la mesure (format par clé de masking-cross-measure) : `main` clés masquées sur main (1 à main) ; au sommet, `demasquees` de ces clés publiées, `inconnues` absentes, le reste
    masqué, puis des clés nouvelles jusqu'à `branche` masquées. `branche` ne peut pas être inférieur aux clés de main restées masquées."""
    restantes = main - demasquees - inconnues
    if branche < restantes:
        raise ValueError("branche trop petit pour les clés de main restées masquées")
    cle = lambda n, etat: ("tickets", _empreinte(n), etat)
    cles_main = [cle(n, "masquee") for n in range(1, main + 1)]
    cles_branche = ([cle(n, "publiee") for n in range(1, demasquees + 1)]
                    + [cle(n, "masquee") for n in range(demasquees + inconnues + 1, main + 1)]
                    + [cle(10_000 + n, "masquee") for n in range(branche - restantes)])
    return {"vue": vue, "cellules": cellules, "masquees_main": main, "masquees_branche": branche, "cles_main": cles_main, "cles_branche": cles_branche, "dans_contrat": dans_contrat}


def mesure(vue="v_demo", cellules=100, main=27, branche=30, demasquees=0, inconnues=0, vues=None):
    """La mesure de D9, en mémoire : une entrée par vue."""
    entrees = vues if vues is not None else [entree(vue, cellules, main, branche, demasquees, inconnues)]
    return {"format": 1, "sommet": "0" * 40, "arbre": "1" * 40, "main": "2" * 40, "donnees": "synthetiques", "vues": entrees}


def lignes_de_mesure(vue="v_demo", cellules=100, masquees=27, publiees=0, absentes=0):
    """Les lignes d'un arbre : la ligne de compte puis une ligne par clé. Clés numérotées : `publiees` d'abord (publiées), `absentes` ensuite (sans ligne), `masquees` masquées ; l'arbre de main
    (27 masquées, aucune publiée) porte les clés 1 à 27 : un sommet à `masquees` ≥ 27 sans publiées ni absentes les garde toutes masquées, `publiees` p en publie p, `absentes` s en laisse s sans ligne."""
    cles = [f"ci_passage : cle masquage : {vue} : tickets : {_empreinte(n)} : publiee" for n in range(1, publiees + 1)]
    cles += [f"ci_passage : cle masquage : {vue} : tickets : {_empreinte(n)} : masquee" for n in range(publiees + absentes + 1, publiees + absentes + masquees + 1)]
    return f"ci_passage : mesure masquage : {vue} : {cellules} {masquees}\n" + "".join(c + "\n" for c in cles)


class Depot:
    """lab/travail (main, avec un distant), prêt à recevoir des branches."""

    def __init__(self, dossier):
        self.racine = Path(dossier).resolve()
        self.lab = self.racine / "lab"
        self.contenu = self.lab / "travail"
        self.distant = self.racine / "distant.git"
        self.gitconfig = self.racine / "gitconfig"
        self.gitconfig.write_text("[user]\n\tname = Testeur\n\temail = testeur@example.invalid\n[init]\n\tdefaultBranch = main\n", encoding="utf-8")
        self.env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.racine), "GIT_CONFIG_GLOBAL": str(self.gitconfig), "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
        self.contenu.mkdir(parents=True)
        self.git("init", "-q", "--bare", str(self.distant), cwd=self.racine)
        self.git("init", "-q", "-b", "main", cwd=self.contenu)
        self.git("remote", "add", "origin", str(self.distant))

    def git(self, *args, cwd=None):
        fait = subprocess.run(["git", *args], cwd=cwd or self.contenu, env=self.env, capture_output=True, text=True)
        if fait.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} : {fait.stderr}")
        return fait.stdout.strip()

    def ecrire(self, chemin, contenu, racine=None):
        fichier = (racine or self.contenu) / chemin
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(contenu, encoding="utf-8")
        if chemin.endswith(".sh"):
            fichier.chmod(0o755)

    def valider(self, fichiers, message, racine=None):
        racine = racine or self.contenu
        for chemin, contenu in fichiers.items():
            if contenu is None:
                (racine / chemin).unlink()
            else:
                self.ecrire(chemin, contenu, racine)
        self.git("add", "-A", cwd=racine)
        self.git("commit", "-q", "--allow-empty", "-m", message, cwd=racine)
        return self.git("rev-parse", "HEAD", cwd=racine)

    def main(self, fichiers, message="main"):
        """Un commit sur main, poussé : origin/main avance."""
        if self.git("branch", "--list", "main"):
            self.git("checkout", "-q", "main")
        sommet = self.valider(fichiers, message)
        self.git("push", "-q", "origin", "main")
        return sommet

    def branche(self, nom, fichiers):
        """La branche depuis main, avec un commit ; rend son sommet exact ; revient sur main."""
        self.git("checkout", "-q", "-b", nom, "main")
        sommet = self.valider(fichiers, f"travail de {nom}")
        self.git("checkout", "-q", "main")
        return sommet

    def archiver_le_change(self, change=CHANGE):
        """Les fichiers d'une branche qui archive le change (masking-gate-simple-flow, D1 : le change propre est lu dans la plage, jamais dans le nom de la branche) : la prédiction de main quitte
        son premier chemin et se retrouve, aux mêmes octets, sous le dossier d'archive ; le change devient propre à la plage et la prédiction lue à origin/main est celle qui s'applique."""
        premier = f"openspec/changes/{change}/prediction-masquage.json"
        return {premier: None, f"openspec/changes/archive/2026-12-20-{change}/prediction-masquage.json": (self.contenu / premier).read_text(encoding="utf-8")}

    def suite(self, nom, fichiers):
        self.git("checkout", "-q", nom)
        sommet = self.valider(fichiers, f"suite de {nom}")
        self.git("checkout", "-q", "main")
        return sommet

    def revue(self, sommet, forme="complete", modele="opus", verdict="passe", bloquants="0", nom="revue-x.md", dossier=None, court=12):
        """Un fichier de revue dont la première ligne est l'en-tête de D6 (tests/revues_entetes) ; rend le dossier des revues."""
        dossier = dossier or (self.racine / "revues")
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / nom).write_text(f"revue : forme={forme} ; modele={modele} ; sommet={sommet[:court]} ; verdict={verdict} ; bloquants={bloquants}\n\nCorps.\n", encoding="utf-8")
        return dossier


class AvecDepot(unittest.TestCase):
    def setUp(self):
        self.temp = Path(os.path.realpath(tempfile.mkdtemp(prefix="porte-masquage-")))
        self.addCleanup(shutil.rmtree, self.temp, ignore_errors=True)
        self.depot = Depot(self.temp)
        self.depot.main({
            "README.md": "base\n",
            "tools/ci_local.sh": FAUX_CI_LOCAL,
            "tools/fixe-mesure.txt": lignes_de_mesure(masquees=27),
            PREDICTION: texte(prediction()),
        }, "main de départ")

    def porte(self, sommet, branche=BRANCHE, **options):
        return outil().porte(self.depot.contenu, branche, sommet, **options)
