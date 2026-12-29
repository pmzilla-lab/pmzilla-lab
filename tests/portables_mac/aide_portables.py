"""
Aide commune de la suite portables_mac : appel des fonctions de tools/portables_mac.sh, lecture du modèle launchd, et laboratoire factice
pour les tests du vrai script (dépôt jetable, faux lanceur, faux lecteur du train, fausse garde du matin, faux npm).

Rien ici ne lance launchctl, le vrai lanceur de tests, npm ni la base : le script tourne contre des doublures posées dans un dossier
temporaire, sous un environnement construit pièce par pièce (jamais celui de l'appelant).
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SCRIPT = RACINE / "tools" / "portables_mac.sh"
MODELE = RACINE / "tools" / "com.pmzilla.portables-mac.plist"
FINISH_LOCK = RACINE / "tools" / "finish_lock.py"
ETIQUETTE = "com.pmzilla.portables-mac"

ENTETE_RESULTATS = "debut\tfin\tsecondes\tsommet\tverdict\tetape\tsuites\trouges_confirmees\trouges_non_reproduites\tlentes"
ENTETE_LOURDE = "debut\tfin\tsecondes\tsommet\tdernier_vert\tverdict\tetape\tsuites_rouges\tinstables\tlentes\tsuites_vertes\tphases"
ENTETE_DUREES = "lancement\tidentifiant\tgenre\tposte\tsuite\ttype\tsecondes\tsecondes_unittest\tverdict\traison"
PREFIXE = "portables_mac : "
PATH_SYSTEME = os.environ.get("PATH", "/usr/bin:/bin")


HORODATAGE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} ", re.M)


def sans_horodatage(texte):  # noqa: D103 (voir la docstring ci-dessous)
    """Le texte sans l'horodatage `AAAA-MM-JJTHH:MM:SS ` que `pm_dire` met au début de chaque ligne (test-runner-rerun-failed-only, D5) : les tests qui comparent
    une ligne entière comparent ce qui suit le préfixe. Sans préfixe (avant le code) le texte reste tel quel."""
    return HORODATAGE.sub("", texte)


def ligne_durees(ident, suite, genre, secondes, verdict):
    """Une ligne du fichier des durées du lanceur : dix champs, le dixième vide (tests/run_all.sh, noter_suite)."""
    return "\t".join(["2026-01-01T04:30:00", ident, "filtré", "espace", suite, genre, str(secondes), "", verdict, ""])


def ecrire_durees(chemin, lignes):
    """Fichier des durées avec son en-tête et les lignes (déjà formées par ligne_durees)."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("\n".join([ENTETE_DUREES, *lignes]) + "\n", encoding="utf-8")
    return chemin


def ecrire_resultats(chemin, lignes):
    """Fichier des résultats avec son en-tête ; chaque ligne est une liste de dix valeurs."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("\n".join([ENTETE_RESULTATS, *("\t".join(ligne) for ligne in lignes)]) + "\n", encoding="utf-8")
    return chemin


def ligne_resultat(sommet, verdict, etape="", suites="0", confirmees="", non_reproduites="", lentes=""):
    return ["2026-01-01T04:30:00", "2026-01-01T04:50:00", "1200", sommet, verdict, etape, suites, confirmees, non_reproduites, lentes]


REJEU = ("--release-replay",)   # test-strategy-mac-part : le rejeu complet ne joue que sur cette option ; sans argument, le lancement programmé

# Les variables de test que `environnement` pose par défaut (design D6 de test-strategy-mac-part) : un essai ne lance jamais le vrai conteneur, la vraie passe Mac, les vrais témoins,
# le vrai colima ni la vraie mise à jour de la copie épinglée.
VARIABLES_DE_DOUBLURE = ("PORTABLES_MAC_LANCEUR", "PORTABLES_MAC_LECTEUR", "PORTABLES_MAC_GARDE_MATIN", "PORTABLES_MAC_INTERVALLE", "PORTABLES_MAC_PLAFOND",
                         "PORTABLES_MAC_CONTENEUR", "PORTABLES_MAC_MAC", "PORTABLES_MAC_MECANIQUE", "PORTABLES_MAC_COLIMA", "PORTABLES_MAC_COPIE")


def sans_doublures(sauf=()):
    """Les variables de doublure à retirer pour qu'un refus sous launchd vienne de la seule variable éprouvée (`sauf` : celles qu'on laisse)."""
    return {variable: None for variable in VARIABLES_DE_DOUBLURE if variable not in sauf}


def appeler(code, *args, env=None):
    """Source le script (sans le lancer : il ne s'exécute que lancé directement), puis exécute `code` ; rend le processus terminé."""
    environnement = {"PATH": PATH_SYSTEME, "HOME": tempfile.gettempdir(), "LC_ALL": "C", "SCRIPT_PM": str(SCRIPT)}
    environnement.update(env or {})
    return subprocess.run(["bash", "-c", f'. "$SCRIPT_PM"; {code}', "bash", *map(str, args)], capture_output=True, text=True,
                          env=environnement, timeout=60)


def lire_resultats(chemin):
    """Lignes du fichier des résultats, sans l'en-tête, chacune découpée en ses champs."""
    lignes = Path(chemin).read_text(encoding="utf-8").split("\n")
    return [ligne.split("\t") for ligne in lignes[1:] if ligne]


class Laboratoire:
    """Dossier du lab factice : dépôt de travail d'une seule validation sur main, dossier de données, doublures dans faux/."""

    def __init__(self, test):
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="pmz-portables-")))
        test.addCleanup(shutil.rmtree, self.base, True)
        self.test = test
        self.lab = self.base / "lab"
        self.espace = self.lab / "workspace"
        self.donnees = self.base / "donnees"
        self.maison = self.base / "maison"
        self.faux = self.base / "faux"
        self.bin = self.faux / "bin"
        self.job = self.lab / "portables-mac"
        self.resultats = self.job / "resultats.tsv"
        for dossier in (self.lab, self.donnees, self.maison, self.bin, self.lab / "worktrees", self.lab / "run", self.lab / "contexte"):
            dossier.mkdir(parents=True, exist_ok=True)
        (self.lab / "contexte" / "note.md").write_text("une note du contexte\n", encoding="utf-8")
        (self.lab / "worktrees" / "wt.txt").write_text("un worktree\n", encoding="utf-8")
        (self.lab / "run" / "etat.txt").write_text("l'arbre d'exécution\n", encoding="utf-8")
        (self.donnees / "mesures").mkdir()
        (self.donnees / "mesures" / "run_all-durees.tsv").write_text("les durées réelles\n", encoding="utf-8")
        self.creer_depot()
        self.proc = None

    # --- dépôt de travail --------------------------------------------------------------------------------------------------------------
    def git(self, *args, dossier=None):
        env = {"PATH": PATH_SYSTEME, "HOME": str(self.maison), "GIT_AUTHOR_NAME": "essai", "GIT_AUTHOR_EMAIL": "essai@example.org",
               "GIT_COMMITTER_NAME": "essai", "GIT_COMMITTER_EMAIL": "essai@example.org", "GIT_CONFIG_NOSYSTEM": "1"}
        return subprocess.run(["git", "-C", str(dossier or self.espace), *args], capture_output=True, text=True, env=env, check=True).stdout.strip()

    def creer_depot(self):
        self.espace.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        (self.espace / "tools").mkdir()
        shutil.copy(RACINE / "tools" / "lab_paths.sh", self.espace / "tools" / "lab_paths.sh")
        (self.espace / "mothra").mkdir()
        (self.espace / "mothra" / "package.json").write_text("{}\n", encoding="utf-8")
        (self.espace / "LISEZMOI").write_text("dépôt d'essai\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", "essai")

    def sommet(self):
        return self.git("rev-parse", "main")

    def commun(self):
        return self.git("rev-parse", "--path-format=absolute", "--git-common-dir")

    # --- doublures ---------------------------------------------------------------------------------------------------------------------
    def _ecrire_script(self, nom, texte):
        chemin = self.faux / nom
        chemin.write_text("#!/bin/bash\n" + texte, encoding="utf-8")
        chemin.chmod(0o755)
        return chemin

    def suite_de_codes(self, nom, codes, attendre=None):
        """Faux lecteur ou fausse garde : un code de sortie par appel, le dernier répété ; chaque appel garde ses arguments et son environnement.
        `attendre` : {n: nom de fichier du dossier des doublures} : l'appel n ne rend son code qu'une fois ce fichier écrit (60 s au plus) : un test sans course sur un signal."""
        for n, fichier in (attendre or {}).items():
            (self.faux / f"{nom}.attendre.{n}").write_text(fichier, encoding="utf-8")
        (self.faux / f"{nom}.suite").write_text("\n".join(str(c) for c in codes) + "\n", encoding="utf-8")
        self._ecrire_script(nom, f'''d="$(dirname "$0")"
n=$(cat "$d/{nom}.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/{nom}.n"
env > "$d/{nom}.env.$n"
printf '%s\\n' "$*" >> "$d/{nom}.args"
date +%s >> "$d/{nom}.heures"
if [ -f "$d/{nom}.attendre.$n" ]; then
  for _ in $(seq 1 600); do [ -f "$d/$(cat "$d/{nom}.attendre.$n")" ] && break; sleep 0.1; done
fi
code=$(sed -n "${{n}}p" "$d/{nom}.suite"); [ -n "$code" ] || code=$(tail -n 1 "$d/{nom}.suite")
exit "$code"
''')

    def lecteur(self, codes, attendre=None):
        self.suite_de_codes("lecteur", codes, attendre)

    def garde(self, codes):
        self.suite_de_codes("garde", codes)

    def appels(self, nom):
        try:
            return int((self.faux / f"{nom}.n").read_text(encoding="utf-8"))
        except OSError:
            return 0

    def env_de(self, nom, n):
        """Environnement d'un appel d'une doublure, dictionnaire (les variables que bash ajoute lui-même sont retirées)."""
        texte = (self.faux / f"{nom}.env.{n}").read_text(encoding="utf-8")
        env = dict(ligne.split("=", 1) for ligne in texte.split("\n") if "=" in ligne)
        for ajoutee in ("_", "PWD", "SHLVL", "OLDPWD"):
            env.pop(ajoutee, None)
        return env

    def lanceur(self, invocations=None, dormir=None):
        """Faux lanceur de tests. `invocations` : une entrée par appel, {"code": n, "lignes": [lignes du fichier des durées]} ; l'identifiant
        du lancement n est ESSAI-n. `dormir` : {n: secondes} : l'appel n dort ce temps, dans son propre groupe, et note le signal TERM reçu."""
        for n, invocation in enumerate(invocations or [], 1):
            (self.faux / f"lanceur.code.{n}").write_text(str(invocation.get("code", 0)), encoding="utf-8")
            (self.faux / f"lanceur.durees.{n}").write_text("".join(ligne + "\n" for ligne in invocation.get("lignes", [])), encoding="utf-8")
        for n, secondes in (dormir or {}).items():
            (self.faux / f"lanceur.dormir.{n}").write_text(str(secondes), encoding="utf-8")
        self._ecrire_script("lanceur", f'''d="$(dirname "$0")"
n=$(cat "$d/lanceur.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/lanceur.n"
if [ -f "$d/lanceur.dormir.$n" ]; then   # le piège TERM d'abord : un TERM qui arrive avant lui tuerait le faux lanceur sans trace ; lanceur.pret.<n> dit qu'il est posé
  echo "$$" > "$d/lanceur.pid.$n"
  ps -o pgid= -p "$$" | tr -d ' ' > "$d/lanceur.pgid.$n"
  trap 'echo TERM > "$d/lanceur.term.$n"; kill $(jobs -p) 2>/dev/null; exit 143' TERM
  : > "$d/lanceur.pret.$n"
fi
env > "$d/lanceur.env.$n"
pwd > "$d/lanceur.cwd.$n"
printf '%s\\n' "$@" > "$d/lanceur.args.$n"
git rev-list --count HEAD > "$d/lanceur.commits.$n" 2>&1
git rev-parse 'HEAD^{{tree}}' > "$d/lanceur.arbre.$n" 2>&1
git ls-files > "$d/lanceur.fichiers.$n" 2>&1
bash tools/lab_paths.sh > "$d/lanceur.chemins.$n" 2>&1
if [ -f "$d/lanceur.dormir.$n" ]; then
  sleep "$(cat "$d/lanceur.dormir.$n")" &
  wait
fi
if [ -f "$d/lanceur.durees.$n" ]; then
  mkdir -p "$PMZILLA_LAB_DATA/mesures"
  [ -s "$PMZILLA_LAB_DATA/mesures/run_all-durees.tsv" ] || printf '{ENTETE_DUREES}\\n' > "$PMZILLA_LAB_DATA/mesures/run_all-durees.tsv"
  cat "$d/lanceur.durees.$n" >> "$PMZILLA_LAB_DATA/mesures/run_all-durees.tsv"
fi
exit "$(cat "$d/lanceur.code.$n" 2>/dev/null || echo 0)"
''')

    def doublure(self, nom, invocations=None, defaut=0):
        """Doublure d'une étape de la preuve lourde (conteneur, mac, mecanique, colima) : un code et des lignes de sortie par appel (le dernier code est
        répété avec `defaut`) ; chaque appel garde ses arguments, son dossier et son environnement, et s'ajoute à `ordre.txt`. `dormir` : le temps que l'appel dort."""
        for n, invocation in enumerate(invocations or [], 1):
            (self.faux / f"{nom}.code.{n}").write_text(str(invocation.get("code", 0)), encoding="utf-8")
            (self.faux / f"{nom}.sortie.{n}").write_text("".join(ligne + "\n" for ligne in invocation.get("lignes", [])), encoding="utf-8")
            if invocation.get("dormir"):
                (self.faux / f"{nom}.dormir.{n}").write_text(str(invocation["dormir"]), encoding="utf-8")
        self._ecrire_script(nom, f'''d="$(dirname "$0")"
n=$(cat "$d/{nom}.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/{nom}.n"
env > "$d/{nom}.env.$n"
pwd > "$d/{nom}.cwd.$n"
printf '%s\\n' "$@" > "$d/{nom}.args.$n"
printf '%s %s\\n' "{nom}" "$*" >> "$d/ordre.txt"
if [ -f "$d/{nom}.dormir.$n" ]; then
  trap 'kill $(jobs -p) 2>/dev/null; exit 143' TERM
  sleep "$(cat "$d/{nom}.dormir.$n")" &
  wait
fi
[ ! -f "$d/{nom}.sortie.$n" ] || cat "$d/{nom}.sortie.$n"
if [ -f "$d/{nom}.code.$n" ]; then exit "$(cat "$d/{nom}.code.$n")"; fi
exit {defaut}
''')

    def ordre(self):
        try:
            return (self.faux / "ordre.txt").read_text(encoding="utf-8").splitlines()
        except OSError:
            return []

    def ecrire_lourde(self, lignes):
        """Fichier preuve-lourde.tsv avec son en-tête ; chaque ligne est une liste de dix valeurs."""
        self.job.mkdir(parents=True, exist_ok=True)
        (self.job / "preuve-lourde.tsv").write_text("\n".join([ENTETE_LOURDE, *("\t".join(ligne) for ligne in lignes)]) + "\n", encoding="utf-8")

    def lignes_lourde(self):
        try:
            texte = (self.job / "preuve-lourde.tsv").read_text(encoding="utf-8")
        except OSError:
            return []
        return [ligne.split("\t") for ligne in texte.split("\n")[1:] if ligne]

    def npm(self, code=0, dormir=None):
        """Faux npm : note ses arguments, son dossier et son environnement ; sort avec `code`. `dormir` : le premier appel dort ce temps, dans son
        groupe, et note le signal TERM reçu."""
        dormir_ligne = (f'''if [ "$n" = 1 ]; then
  trap 'echo TERM > "$d/npm.term"; kill $(jobs -p) 2>/dev/null; exit 143' TERM
  sleep {dormir} &
  wait
fi
''' if dormir else "")
        self._ecrire_script("bin/npm", f'''d="{self.faux}"
n=$(cat "$d/npm.n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$d/npm.n"
printf '%s\\n' "$@" > "$d/npm.args.$n"
pwd > "$d/npm.cwd.$n"
env > "$d/npm.env.$n"
{dormir_ligne}exit {code}
''')

    # --- lancement ---------------------------------------------------------------------------------------------------------------------
    def environnement(self, **supplement):
        env = {"HOME": str(self.maison), "PATH": f"{self.bin}:{PATH_SYSTEME}", "LC_ALL": "C", "TMPDIR": str(self.base),
               "PMZILLA_LAB_WORKSPACE": str(self.espace), "PMZILLA_LAB_DATA": str(self.donnees),
               "PORTABLES_MAC_LANCEUR": str(self.faux / "lanceur"), "PORTABLES_MAC_LECTEUR": str(self.faux / "lecteur"),
               "PORTABLES_MAC_GARDE_MATIN": str(self.faux / "garde"), "PORTABLES_MAC_INTERVALLE": "1", "PORTABLES_MAC_PLAFOND": "60",
               "PORTABLES_MAC_CONTENEUR": str(self.faux / "conteneur"), "PORTABLES_MAC_MAC": str(self.faux / "mac"),
               "PORTABLES_MAC_MECANIQUE": str(self.faux / "mecanique"), "PORTABLES_MAC_COLIMA": str(self.faux / "colima"),
               "PORTABLES_MAC_COPIE": str(self.faux / "copie"),
               "FINISH_LOCK_TOKEN": "jeton-de-l-essai", "PMZILLA_FINISH_LOCK_MAX_AGE": "1"}
        for cle, valeur in supplement.items():
            if valeur is None:
                env.pop(cle, None)
            else:
                env[cle] = valeur
        return env

    def preparer_defauts(self):
        """Lecteur libre, garde permise, npm vert, lanceur vert : le cas où tout passe."""
        if not (self.faux / "lecteur").exists():
            self.lecteur([0])
        if not (self.faux / "garde").exists():
            self.garde([0])
        if not (self.bin / "npm").exists():
            self.npm(0)
        if not (self.faux / "lanceur").exists():
            self.lanceur([{"code": 0, "lignes": [ligne_durees("ESSAI-1", "alpha", "python", "1.0", "ok")]}])
        for nom in ("conteneur", "mac", "mecanique", "colima"):
            if not (self.faux / nom).exists():
                self.doublure(nom)
        if not (self.faux / "copie").exists():   # ne s'inscrit pas dans ordre.txt : les essais d'ordre des étapes ne posent pas de doublure de la copie
            self._ecrire_script("copie", 'd="$(dirname "$0")"\nn=$(cat "$d/copie.n" 2>/dev/null || echo 0); echo "$((n + 1))" > "$d/copie.n"\n')

    def demarrer(self, arguments=(), **supplement):
        self.preparer_defauts()
        self.proc = subprocess.Popen(["bash", str(SCRIPT), *arguments], env=self.environnement(**supplement), stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True)
        self.test.addCleanup(self.arreter)
        return self.proc

    def arreter(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()

    def lancer(self, arguments=(), delai=120, **supplement):
        """Lance le vrai script jusqu'à sa fin ; rend (code, sortie standard, sortie d'erreur)."""
        proc = self.demarrer(arguments, **supplement)
        sortie, erreur = proc.communicate(timeout=delai)
        return proc.returncode, sortie, erreur

    def rejouer(self, delai=120, **supplement):
        """Lance le rejeu complet (`--release-replay`) jusqu'à sa fin ; rend (code, sortie standard, sortie d'erreur)."""
        return self.lancer(arguments=REJEU, delai=delai, **supplement)

    def demarrer_rejeu(self, **supplement):
        return self.demarrer(arguments=REJEU, **supplement)

    # --- lectures ----------------------------------------------------------------------------------------------------------------------
    def lignes_resultats(self):
        return lire_resultats(self.resultats)

    def instantane(self, *dossiers):
        """Entrée par entrée : chemin relatif, genre, taille et date de modification de chaque fichier ; le chemin relatif des dossiers."""
        vu = {}
        for dossier in dossiers:
            dossier = Path(dossier)
            for chemin, sous, fichiers in os.walk(dossier):
                for nom in sous:
                    vu[str((Path(chemin) / nom).relative_to(dossier.parent))] = ("dossier",)
                for nom in fichiers:
                    complet = Path(chemin) / nom
                    etat = complet.lstat()
                    vu[str(complet.relative_to(dossier.parent))] = ("fichier", etat.st_size, etat.st_mtime_ns)
        return vu
