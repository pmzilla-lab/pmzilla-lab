"""
Aide commune de la suite echappements (change test-strategy-escapes, design D1 a D6) : depot Git jetable (racine injectee) avec un faux selecteur, dossier de donnees jetable,
fichier de preuve lourde jetable, appel de `python3 -I tools/echappements.py`. Rien ici ne touche le vrai dossier de donnees, un vrai depot, ni tests/run_all.sh : tout vit dans un
dossier temporaire ; HOME y pointe aussi.

Interface imposee a tools/echappements.py. Fixee par le design : apprendre --donnees DATA --jour AAAA-MM-JJ --root WS --lourde FICHIER --suites a,b [--connues x,y] [--instables z] ; appliquer --donnees DATA
--jour AAAA-MM-JJ --root WS ; socle --donnees DATA --root WS --json ; ligne-matin ; codes 0, 2, 4. Hypotheses du testeur, a confirmer par Ulysse (le design ne les fixe pas) :
  socle [--jour AAAA-MM-JJ] [--configuration FICHIER] : le jour de reference (defaut : aujourd'hui, Paris) et le fichier de configuration (lignes cle=valeur : socle_budget_s, socle_jours) ;
  appliquer [--configuration FICHIER] ; ligne-matin --donnees DATA --jour J [--root WS] [--configuration FICHIER] : sans --root, seules les lignes des liens et des prises ; avec --root, aussi
      les lignes des sorties du socle, recalculees a chaque appel ; code 0, une ligne par ligne de sortie ;
  apprendre ecrit DATA/echappements/<jour>.tsv (path, suite, main apres court, tabulations, sans en-tete, trie) ; le faux selecteur est WS/tools/select_suites.py lance avec --range <avant>...<apres> --root WS ;
  « debut » de la preuve lourde est l'heure locale de Paris sans fuseau ; la date de poussees.tsv est en UTC (suffixe Z) ;
  fichier de durees : DATA/mesures/run_all-durees.tsv ; liste du socle : WS/tests/socle_poussee.txt ; prises du socle : DATA/echappements/socle.tsv (date de Paris, suite, arbre court).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
OUTIL = RACINE / "tools" / "echappements.py"
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "essai", "GIT_AUTHOR_EMAIL": "essai@example.invalid",
           "GIT_COMMITTER_NAME": "essai", "GIT_COMMITTER_EMAIL": "essai@example.invalid"}
ENTETE_LOURDE = "debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\tinstables\tlentes\tsuites_vertes"
ENTETE_DUREES = "lancement\tidentifiant\tgenre\tposte\tsuite\ttype\tsecondes\tsecondes_unittest\tverdict\traison"
JOUR = "2026-12-20"
# La nuit du 2026-12-20 : la ligne precedente de la preuve lourde a debute le 19 a 01:00:04 (Paris, hiver : UTC+1), la ligne de la nuit le 20 a 01:00:04.
DEBUT_PRECEDENT = "2026-12-19T01:00:04"
DEBUT_NUIT = "2026-12-20T01:00:04"
DANS_LA_FENETRE = "2026-12-19T15:00:00Z"
AVANT_LA_FENETRE = "2026-12-18T23:00:00Z"      # 2026-12-19 00:00 a Paris : avant le debut de la ligne precedente
APRES_LA_NUIT = "2026-12-20T08:00:00Z"         # 09:00 a Paris : apres le debut de la ligne de la nuit

SELECTEUR_DOUBLE = '''#!/usr/bin/env python3
"""Faux selecteur : repond selon .git/reponses.json (cle « avant...apres » -> {"code": n, "suites": [...]}) ; note ses arguments."""
import json
import sys
from pathlib import Path

dossier = Path(__file__).resolve().parents[1] / ".git"
args = sys.argv[1:]
with open(dossier / "appels_selecteur", "a") as f:
    f.write(" ".join(args) + "\\n")
reponses = json.loads((dossier / "reponses.json").read_text())
plage = args[args.index("--range") + 1]
r = reponses.get(plage, {"code": 3, "suites": []})
if r["code"] == 0:
    for s in r["suites"]:
        print("select_suites : " + s + " : fichier touche")
elif r["code"] == 3:
    print("select_suites : execution complete requise : tools/x.py")
sys.exit(r["code"])
'''


class Resultat:
    def __init__(self, p):
        self.code, self.sortie, self.erreur = p.returncode, p.stdout, p.stderr
        self.texte = self.sortie + self.erreur

    def json(self):
        return json.loads(self.sortie)


def duree(suite, secondes, genre="python"):
    """Une ligne verte de passage complet du fichier des durees du lanceur (dix champs)."""
    return "\t".join(["2026-12-15T22:00:00", "id1", "complet", "espace", suite, genre, str(secondes), str(secondes), "ok", ""])


class Banc:
    """Racine injectee : depot Git jetable (commit de base) avec un faux selecteur, dossier de donnees jetable, fichier de preuve lourde jetable."""

    def __init__(self, test):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-echappements-")))
        test.addCleanup(shutil.rmtree, self.tmp, True)
        self.test = test
        self.depot = self.tmp / "depot"
        self.donnees = self.tmp / "donnees"
        self.preuve = self.tmp / "lab" / "portables-mac" / "preuve-lourde.tsv"
        self.conf = self.tmp / "lab" / "portables-mac" / "nuit-trunk.conf"
        self.depot.mkdir()
        self.donnees.mkdir()
        self.preuve.parent.mkdir(parents=True)
        self.reponses = {}
        self.git("init", "-q", "-b", "main")
        self.ecrire(self.depot / "tools" / "select_suites.py", SELECTEUR_DOUBLE)
        self.base = self.valider("tools/base.txt", message="base")

    def git(self, *args, env=None, dossier=None):
        e = {**os.environ, **GIT_ENV, **(env or {})}
        return subprocess.run(["git", "-C", str(dossier or self.depot), *args], check=True, capture_output=True, text=True, env=e).stdout.strip()

    def ecrire(self, chemin, texte):
        chemin = Path(chemin)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    def valider(self, *chemins, message=None, date=None):
        """Un commit qui ajoute ou prolonge les chemins donnes ; rend son identifiant complet. date : ISO avec decalage, pour l'auteur et le validateur."""
        for chemin in chemins:
            f = self.depot / chemin
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text((f.read_text(encoding="utf-8") if f.exists() else "") + chemin + "\n", encoding="utf-8")
        self.git("add", "-A")
        env = {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else None
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", message or "change " + " ".join(chemins), env=env)
        return self.git("rev-parse", "HEAD")

    def repondre(self, avant, apres, code=0, suites=()):
        """Ce que le faux selecteur repond pour la plage avant...apres."""
        self.reponses[f"{avant}...{apres}"] = {"code": code, "suites": list(suites)}
        self.ecrire(self.depot / ".git" / "reponses.json", json.dumps(self.reponses))

    def appels_selecteur(self):
        f = self.depot / ".git" / "appels_selecteur"
        return f.read_text(encoding="utf-8").splitlines() if f.exists() else []

    def poussees(self, lignes):
        """lignes : (date UTC, main avant, main apres, cause) ; <donnees>/trunk/poussees.tsv, huit colonnes comme le journal de pousser_main.sh, sans en-tete."""
        texte = "".join("\t".join([d, "push", a, b, b[:12], cause, "", "3"]) + "\n" for (d, a, b, cause) in lignes)
        return self.ecrire(self.donnees / "trunk" / "poussees.tsv", texte)

    def preuve_lourde(self, debuts=(DEBUT_PRECEDENT, DEBUT_NUIT)):
        lignes = [ENTETE_LOURDE] + ["\t".join([d, d, "2253", "e" * 40, "f" * 40, "rouge", "conteneur", "manual", "", "", ""]) for d in debuts]
        return self.ecrire(self.preuve, "\n".join(lignes) + "\n")

    def durees(self, secondes):
        """Le fichier des durees : {suite: secondes}."""
        return self.ecrire(self.donnees / "mesures" / "run_all-durees.tsv", "\n".join([ENTETE_DUREES, *(duree(s, d) for s, d in secondes.items())]) + "\n")

    def configuration(self, **cles):
        return self.ecrire(self.conf, "".join(f"{k}={v}\n" for k, v in cles.items()))

    def prises(self, *lignes):
        """lignes : (date, suite) ; DATA/echappements/socle.tsv."""
        return self.ecrire(self.donnees / "echappements" / "socle.tsv", "".join(f"{d}\t{s}\tabcdef012345\n" for d, s in lignes))

    def en_attente(self, jour, liens):
        """liens : (path, suite) ; DATA/echappements/<jour>.tsv."""
        return self.ecrire(self.donnees / "echappements" / f"{jour}.tsv", "".join(f"{p}\t{s}\tabcdef0\n" for p, s in sorted(liens)))

    def liens(self, jour=JOUR):
        """Les liens en attente ecrits par apprendre : [(path, suite, main apres court)] ; vide quand le fichier manque."""
        f = self.donnees / "echappements" / f"{jour}.tsv"
        if not f.exists():
            return []
        return [tuple(l.split("\t")) for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]

    def outil(self, *args):
        self.test.assertTrue(OUTIL.is_file(), "tools/echappements.py n'existe pas : l'outil est pose par le change")
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.tmp), "LC_ALL": "C", "TZ": "Europe/Paris", **GIT_ENV}
        p = subprocess.run([sys.executable, "-I", str(OUTIL), *map(str, args)], capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=str(self.tmp), env=env)
        return Resultat(p)

    def apprendre(self, suites="manual,outils_figes", *supplement, jour=JOUR):
        return self.outil("apprendre", "--donnees", self.donnees, "--jour", jour, "--root", self.depot, "--lourde", self.preuve, "--suites", suites, *supplement)

    def ligne_matin(self, *supplement, jour=JOUR):
        return self.outil("ligne-matin", "--donnees", self.donnees, "--jour", jour, *supplement)

    def socle(self, jour, *supplement):
        return self.outil("socle", "--donnees", self.donnees, "--root", self.depot, "--jour", jour, "--configuration", self.conf, "--json", *supplement)

    def instantane(self):
        """Chemin relatif -> (taille, date de modification) de chaque fichier du dossier de donnees."""
        return {str(p.relative_to(self.donnees)): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(self.donnees.rglob("*")) if p.is_file()}


SOCLE = ("manual", "outils_figes", "select_suites")


def installer_socle(banc, suites=SOCLE, entree="2026-12-10", table="", branche=None):
    """Pose tests/socle_poussee.txt (une suite par ligne) et tests/select_suites_appris.tsv dans un commit date de l'entree (midi, Paris) ; passe sur la branche apprentissage/<AAAAMMJJ> si demandee ;
    rend l'identifiant du commit. Les durees et les prises sont a poser par l'appelant."""
    banc.ecrire(banc.depot / "tests" / "socle_poussee.txt", "# plancher\n" + "".join(s + "\n" for s in suites))
    banc.ecrire(banc.depot / "tests" / "select_suites_appris.tsv", table)
    banc.git("add", "-A")
    date = f"{entree}T12:00:00+0100"
    banc.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "socle et table", env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    if branche:
        banc.git("checkout", "-q", "-b", branche)
    return banc.git("rev-parse", "HEAD")


def lignes_donnees(texte):
    """Les lignes d'un fichier de liste sans commentaire ni ligne vide."""
    return [l for l in texte.splitlines() if l.strip() and not l.startswith("#")]
