"""
Aide commune des tests du lancement avant poussée (change test-strategy-simple-push, tâches 1.3 et 1.4 ; design D2, D3) : une fausse racine (dépôt Git jetable) avec
le lanceur COPIÉ, un faux dossier personnel, un faux tools/ci_local.sh qui note ses appels, un faux sélecteur et une doublure de tools/porte_masquage.py
(`verifier <branche> --json`). Les vraies suites, la vraie base, le vrai Docker et le vrai dossier de données ne sont jamais touchés.

Chaque suite jetable note son début et sa fin (horloge en nanosecondes) dans un journal hors du dépôt : l'ordre des suites se lit sur ce journal.
Le fichier des durées (RUN_ALL_DURATIONS) donne les estimations qui fixent l'ordre ; RUN_ALL_PLAFOND_S (secondes entières) ne borne plus que la relance sur la base.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RACINE_DEPOT = Path(__file__).resolve().parents[2]
RUN_ALL = RACINE_DEPOT / "tests" / "run_all.sh"
APPEL_GETPWUID = "/usr/bin/perl -e 'print((getpwuid($<))[7])'"
TOUJOURS = ("secret_scan", "identifiants_personnels")
MASQUAGE = ("porte_masquage", "mutation_masking", "oracle_masquage")
AUTRES_GARDES = ("voie_protegee", "migrations_groupees")
GARDES = TOUJOURS + MASQUAGE + AUTRES_GARDES
PRODUIT = ("alpha", "beta", "gamma")
LIGNE_RELEVE_VERT = r"run_all : relevé avant poussée écrit pour l'arbre ([0-9a-f]{7,40}) \(vert\)"
LIGNE_RELEVE_ROUGE = r"run_all : relevé avant poussée écrit pour l'arbre ([0-9a-f]{7,40}) \(rouge\)"
LIGNE_NON_ECRIT = "run_all : relevé avant poussée non écrit (arbre non propre ou changé pendant le lancement)"
LIGNE_SALE = "run_all : --avant-poussee exige une branche de travail et un worktree propre"
# change test-strategy-test-database-mark (design D2, D3, D6) : la règle de tools/db.py lit la marque dans la base ; le lanceur l'appelle par `uv run ... python -I`.
# La fausse racine appose, après la copie du vrai tools/db.py, une doublure de la lecture (rend MARQUE) : toutes les autres vérifications de la vraie règle restent.
# Un faux `uv` (dans PATH) ne garde que l'interpréteur et ses arguments ; avec UV_EN_ECHEC il sort en erreur (la règle ne peut pas tourner).
DOUBLURE_MARQUE = "\n\n# doublure de la lecture de la marque (tests)\ndef marque_jetable_lue(env, role=None, connecter=None):\n    return %s\n"
FAUX_UV = """#!/bin/bash
# faux uv : ignore les options de `uv run`, lance l'interpréteur Python du système avec les arguments qui suivent le mot python
if [ -n "$UV_EN_ECHEC" ]; then echo 'faux uv en echec' >&2; exit 1; fi
while [ $# -gt 0 ] && [ "$1" != python ]; do shift; done
shift
exec python3 "$@"
"""
FAUX_CI = """#!/bin/bash
# faux tools/ci_local.sh : note ses appels (seul « cle » du prérequis image est appelé quand la plage touche le masquage)
ici=$(cd "$(dirname "$0")" && pwd)
printf '%s\\n' "$*" >> "$ici/ci_appels"
exit 0
"""


def suite_tracee(nom, journal, pause=0.0, ok=True, effet=""):
    """Le texte d'une suite Python jetable : note debut/fin, dort, applique un effet de bord, puis réussit ou échoue."""
    return (
        "import time, unittest\n"
        f"JOURNAL = {str(journal)!r}\n"
        "def noter(evenement):\n"
        f"    open(JOURNAL, 'a').write(f'{{evenement}} {nom} {{time.time_ns()}}\\n')\n"
        "class T(unittest.TestCase):\n"
        "    def test_a(self):\n"
        "        noter('debut')\n"
        f"        time.sleep({pause})\n"
        + "".join(f"        {ligne}\n" for ligne in effet.splitlines())
        + "        noter('fin')\n"
        f"        self.assertTrue({ok})\n"
    )


def selecteur(noms, code=0):
    """Le faux sélecteur : une ligne par nom ; avec le code 3, une exécution complète est exigée."""
    if code == 3:
        return "import sys\nprint('select_suites : exécution complète exigée')\nsys.exit(3)\n"
    lignes = "".join(f"print('select_suites : {nom} : fichier x')\n" for nom in noms)
    return f"import sys\n{lignes}sys.exit(0)\n"


def doublure_porte_masquage(journal_appels, etat="conforme"):
    """La doublure de `python3 -I tools/porte_masquage.py verifier <branche> --json` : note ses arguments, imprime le résultat de la porte (forme réelle de
    tools/porte_masquage.py : format, branche, sommet, etat, raisons, impossible, comparaison) et sort avec le code de la porte (0 conforme, 1 refusée)."""
    refuse = etat != "conforme"
    resultat = {"format": 1, "branche": "feat/x", "sommet": "0" * 40, "etat": etat,
                "raisons": ["masquage-mesure-ecart"] if refuse else [], "impossible": None,
                "comparaison": {"format": 1, "vues": [{"vue": "v_exemple", "ecart_pct": 40.0 if refuse else 0.0, "dans_la_bande": not refuse,
                                                       "demasquees": "aucune", "cause": "hors-bande" if refuse else None}]}}
    return ("import json, sys\n"
            f"open({str(journal_appels)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
            f"print(json.dumps({resultat!r}))\n"
            f"sys.exit({1 if refuse else 0})\n")


class DepotFaux(unittest.TestCase):
    """Fausse racine : suites de garde et de produit jetables, branche de travail propre à un commit de la base."""
    MARQUE = True        # la doublure de la lecture de la marque rend cette valeur
    UV_EN_ECHEC = False  # vrai : le faux uv sort en erreur

    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        self.racine = self.base / "depot"
        self.home = self.base / "home"
        self.home.mkdir()
        self.journal = self.base / "journal.log"
        self.appels_porte = self.base / "appels_porte.log"
        self.durees = self.base / "durees.tsv"
        self.donnees = self.home / ".pmzilla-lab"
        for nom in GARDES + PRODUIT:
            self.ecrire(f"tests/{nom}/test_{nom}.py", suite_tracee(nom, self.journal))
        self.ecrire("tests/suites_shell.txt", "# aucune suite shell dans la fausse racine\n")
        self.ecrire("tests/suites_mac.txt", "# aucune suite propre au Mac\n")
        self.ecrire("tests/suites_protection.txt", "".join(f"{nom} # garde\n" for nom in GARDES))
        self.ecrire("tests/suites_protectrices.txt", "# aucune suite protectrice dans la fausse racine\n")
        self.ecrire("tools/finish_masking_paths.txt", "mothra/masquage/\n")
        # la liste neuve du classeur : un motif inerte (le classeur se ferme, code 4, quand elle manque, et le lanceur tient alors le masquage pour touché)
        self.ecrire("tools/voie_protegee_paths.txt", "# liste fictive : un motif qui ne correspond à aucun chemin de la fausse racine\ntools/zz-motif-inerte-jamais-touche\n")
        self.ecrire("tools/select_suites.py", selecteur(("secret_scan", "identifiants_personnels", "alpha")))
        self.ecrire("tools/porte_masquage.py", doublure_porte_masquage(self.appels_porte))
        self.ecrire("tools/ci_local.sh", FAUX_CI)
        self.ecrire("notes.txt", "base\n")
        self.ecrire(".gitignore", "__pycache__/\ntools/ci_appels\n")   # le faux ci_local.sh note ses appels ici : l'appel « cle » du prérequis image (test-strategy-run-prerequisites) ne doit pas salir l'arbre
        shutil.copy(RACINE_DEPOT / "tools" / "suite_order.py", self.racine / "tools" / "suite_order.py")
        shutil.copy(RACINE_DEPOT / "tools" / "db.py", self.racine / "tools" / "db.py")   # la règle unique que la garde de base du lanceur appelle (verifier_url) ; stdlib seule, aucune connexion
        with open(self.racine / "tools" / "db.py", "a", encoding="utf-8") as fichier:
            fichier.write(DOUBLURE_MARQUE % self.MARQUE)
        (self.base / "bin").mkdir()
        (self.base / "bin" / "uv").write_text(FAUX_UV, encoding="utf-8")
        (self.base / "bin" / "uv").chmod(0o755)
        shutil.copy(RACINE_DEPOT / "tools" / "voie_protegee.py", self.racine / "tools" / "voie_protegee.py")   # le classeur que lance touche_masquage du lanceur
        moteur = RACINE_DEPOT / "tools" / "suite_engine.sh"   # lot 3, étape 2 : le lanceur coupé charge le moteur posé à côté de lui ; absent avant la coupe
        if moteur.exists():
            shutil.copy(moteur, self.racine / "tools" / "suite_engine.sh")
        texte = RUN_ALL.read_text(encoding="utf-8")
        self.assertIn(APPEL_GETPWUID, texte)
        texte = texte.replace("\nSUITES_NPM=(mothra:mothra)\n", "\nSUITES_NPM=()\n")
        self.ecrire("tests/run_all.sh", texte.replace(APPEL_GETPWUID, f"printf %s {str(self.home)!r}"))
        self.git("init", "-q", "-b", "main")
        self.valider("base")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "-q", "-b", "feat/x")
        self.ecrire("tests/alpha/test_alpha.py", suite_tracee("alpha", self.journal) + "\n")
        self.valider("un fichier de produit")

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.racine, capture_output=True, text=True, check=True).stdout.strip()

    def valider(self, message):
        self.git("add", "-A")
        self.git("-c", "user.email=t@example.org", "-c", "user.name=test", "commit", "-q", "-m", message)

    def ecrire(self, relatif, texte):
        chemin = self.racine / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")

    def arbre(self):
        return self.git("rev-parse", "HEAD^{tree}")

    def ecrire_durees(self, secondes):
        """Le fichier des durées du lanceur : une ligne verte de passage complet par suite nommée (dix champs séparés par une tabulation)."""
        lignes = ["lancement\tidentifiant\tgenre\tposte\tsuite\ttype\tsecondes\tsecondes_unittest\tverdict\traison\n"]
        for nom, duree in secondes.items():
            lignes.append(f"2026-12-15T22:00:00\tid1\tcomplet\tespace\t{nom}\tpython\t{duree}\t{duree}\tok\t\n")
        self.durees.write_text("".join(lignes), encoding="utf-8")

    def lancer(self, *arguments, session="1", **variables):
        retirees = ("PMZILLA_ENTREES_JUGE_CHANGEES", "PMZILLA_NO_EVALS", "RUN_ALL_ROOT", "FINISH_LOCK_TOKEN", "DBTEST_PORT", "CLAUDECODE",
                    "PMZILLA_FINISH_LOCK_MAX_AGE", "PMZILLA_LAB_DATA", "CI_LOCAL_DOCKER", "RUN_ALL_SUITE_TIMEOUT", "RUN_ALL_PLAFOND_S", "UV_EN_ECHEC")
        env = {k: v for k, v in os.environ.items() if k not in retirees}
        env["PATH"] = f"{self.base / 'bin'}:{env.get('PATH', '')}"
        env.pop("UV_EN_ECHEC", None)
        if self.UV_EN_ECHEC:
            env["UV_EN_ECHEC"] = "1"
        env.update({"RUN_ALL_DEPS": "", "PMZILLA_LAB_DATA": str(self.donnees), "RUN_ALL_DURATIONS": str(self.durees), "PYTHONDONTWRITEBYTECODE": "1"})
        if session is not None:
            env["CLAUDECODE"] = session
        env.update(variables)
        env = {k: v for k, v in env.items() if v is not None}
        return subprocess.run(["bash", str(self.racine / "tests" / "run_all.sh"), *arguments], env=env, cwd=self.racine, capture_output=True, text=True, timeout=180)

    def evenements(self):
        """{(evenement, suite): nanosecondes} lus sur le journal des suites ; vide quand aucune suite n'a tourné."""
        if not self.journal.exists():
            return {}
        sortie = {}
        for ligne in self.journal.read_text().splitlines():
            evenement, suite, instant = ligne.split()
            sortie[(evenement, suite)] = int(instant)
        return sortie

    def suites_lancees(self):
        return {suite for (evenement, suite) in self.evenements() if evenement == "debut"}

    def appels_ci(self):
        fichier = self.racine / "tools" / "ci_appels"
        return fichier.read_text().splitlines() if fichier.exists() else []

    @property
    def dossier_releves(self):
        return self.donnees / "ci" / "avant-poussee"

    def releve(self):
        """Le relevé de l'arbre de HEAD, ou None."""
        fichier = self.dossier_releves / f"{self.arbre()}.json"
        return json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else None
