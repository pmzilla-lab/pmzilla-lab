#!/usr/bin/env python3
"""PMZilla Lab : conditions de `npm ci` pour une session (change npm-ci-session).

    uv run tools/npm_ci_conditions.py --comparer-main mothra      compare les paquets du dossier à origin/main (code 0 égaux, 1 différents, 2 impossible)

Décisions R-20261030-11 (a), R-20261031-53 et R-20261031-60. Module importé par tools/npm_guard.py pour une commande réduite à `npm ci` seulement, jamais lancé.

La garde npm refuse `npm ci` à une session. Elle fait une seule exception, décidée ici : `npm ci` sans option, lancé dans le dossier
`mothra` d'un worktree de branche, quand les paquets installés seraient ceux que l'auteur a déjà installés et audités. Deux formes seulement
(design D2) : `npm ci`, le dossier courant du hook étant le dossier `mothra` d'un worktree, et `cd <dossier> && npm ci`, le dossier étant
un seul mot littéral, absolu ou relatif au dossier courant du hook. Aucune option, aucun alias, aucun lanceur, rien avant ni après.

Conditions (R-20261030-11 (a), sans ajout) :
  - le dossier est le dossier `mothra` de la racine d'un worktree lié (jamais l'espace de travail), sous le dossier des worktrees du lab ;
  - aucun verrou de fin de branche dans le dossier Git commun (périmé ou non : dans le doute, refusé) ;
  - `origin/main` lisible, tel que le dépôt l'a reçu au dernier fetch (ce module ne fetch jamais) ;
  - aucune modification non commitée dans le worktree (fichiers non suivis compris, fichiers ignorés exclus) ;
  - chaque `package.json`, `package-lock.json` et `.npmrc` sous `mothra/`, hors des dossiers `node_modules`, a le même contenu sur le disque
    et dans `origin/main` ; un `.npmrc` présent sur le disque et absent de `origin/main` est une différence.

`verifier(dossier, worktrees=None)` rend la liste ordonnée des conditions en échec, des paires (code, chemin relatif ou None) : c'est la
décision ; `message(echecs)` ne fait que l'imprimer (phrases fixes, en français, de la conception D7). `echecs(commande, cwd)` enchaîne la
forme (`forme_admise`, fonction pure sur le lecteur de shell de la garde) puis `verifier`.

Lecture seule : Git avec des arguments fixes (rev-parse, ls-tree, status, cat-file), l'entrée standard fermée, aucune variable GIT_*, le
PATH système et une borne de temps pour l'ensemble de la vérification ; un parcours de mothra/ qui saute node_modules. Ne fetch, ne pull,
n'écrit aucun fichier, ne lance ni npm ni node, n'ouvre aucune connexion, ne lit rien hors du worktree et de son dossier Git commun.
Toute exception ou tout dépassement de temps donne le motif `impossible` (refusé).

Limites énoncées (design D12), hors de la vérification : la configuration npm de l'utilisateur et globale, les variables npm de
l'environnement de la session (la garde refuse déjà une affectation `npm_config_*` dans la commande), la version de Node, un `origin/main` plus
ancien que main local, un CDPATH posé dans le profil de l'utilisateur et absent de l'environnement du hook (le `cd` relatif n'est refusé que si le hook le voit), un filtre clean de Git (lfs…) configuré par l'auteur que `git status` pourrait lancer, ou un `.gitattributes` qui en nomme un (la comparaison tient contre les paquets que l'auteur a commités et audités à ce moment), un fichier modifié entre
le contrôle du hook et le départ de npm dans le même appel, un `npm ci` lancé par un script ou un programme (aucun hook ne le voit).

Installation (R-20261130-31, levées du point 10, D4 et D10) : le même module décide aussi `npm install`, `i`, `add` et `update` dans le dossier mothra d'un worktree de branche
(forme_installation, echecs_installation : seulement le dossier et la fin en cours, pas l'égalité avec origin/main, puisque l'installation change les fichiers de paquet) et
`npm install -g @fission-ai/openspec@<version exacte>` (D10). Remplace : les règles deny de ces formes et le geste de l'auteur. Retrait : permanent tant que la session installe.

Ce que cette exception remplace : les deux règles `deny` de `npm ci` nu et de `cd … && npm ci` nu (design D8, retirées par le fichier
d'étape de l'auteur) et les gestes de l'auteur pour `npm ci` sur les worktrees neufs de la session.
Condition de retrait : tombe avec le changement qui donne à un worktree son `node_modules` sans `npm ci` de la session (cache indexé par
l'empreinte du verrou, R-20261030-39 point 2, ou runners isolés, R-20261030-15). Ce changement retire ce module, l'exception de
tools/npm_guard.py et leurs tests, et remet les deux règles de D8, dans la même branche.
"""
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

# Source du nom du verrou : tools/finish_lock.py (LOCK_NAME). Un test compare les deux ; un écart échoue en nommant les deux valeurs.
NOM_VERROU = "pmzilla-fin-en-cours"
FICHIERS_PAQUET = {"package-lock.json": "verrou", "package.json": "paquet", ".npmrc": "npmrc"}
LECTURES_GIT = ("rev-parse", "ls-tree", "status", "cat-file")
DELAI_TOTAL = 8.0   # secondes pour toute la vérification ; le hook de la garde a une borne de 10 secondes
ENV_GIT = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LC_ALL": "C"}   # le PATH système, aucune variable GIT_*

# Ordre des conditions, celui des phrases de la conception D7.
ORDRE = ("forme", "worktree", "fin", "origine", "non-commite", "verrou", "paquet", "npmrc", "impossible")

PHRASES = {
    "forme": "forme non admise (aucune option, aucun alias, rien avant ni après)",
    "worktree": "pas dans le dossier mothra d'un worktree (espace de travail, dossier d'exécution ou autre dossier)",
    "fin": "fin en cours (verrou de fin présent)",
    "origine": "état Git illisible ou origin/main introuvable",
    "non-commite": "modification non commitée dans le worktree",
    "verrou": "package-lock.json différent de origin/main : <chemin>",
    "paquet": "package.json différent de origin/main : <chemin>",
    "npmrc": ".npmrc absent de origin/main ou différent : <chemin>",
    "impossible": "vérification impossible",
}
# Condition propre à l'installation (D1 de reduire-gestes-auteur-session) : hors de PHRASES et de ORDRE, qui restent ceux de `npm ci`.
PHRASE_ESPACE = "espace npm hors des paquets du dépôt (-w ou --workspace : un dossier de workspaces du package.json, ou le nom de son paquet)"
PREFIXE = "garde npm : npm ci refusé : "
FIN_DE_MESSAGE = (". Une session lance npm ci seulement sous la forme « npm ci » ou « cd <dossier> && npm ci », dans le dossier mothra "
                  "d'un worktree propre, sans fin en cours, avec les package.json, package-lock.json et .npmrc de mothra/ identiques à "
                  "origin/main. Un verrou modifié passe par tools/npm_verrou_session.py (bornes, sources, audit) ; hors de ses bornes, "
                  "il reste à l'auteur.")

MARQUEURS_DU_LECTEUR = "\x01\x02\x03\x04\x05\x06\x07"
INTERDITS_DANS_UN_MOT = set(MARQUEURS_DU_LECTEUR) | set("~*?[]{}$`\\!#<>|&;()'\"") | {"\n", "\r", "\t", "\x00"}


def _cle(nom: str) -> str:
    """Nom comparé comme le disque du Mac : normalisation NFC puis casefold (`.NPMRC`, `package.jſon` valent `.npmrc`, `package.json`)."""
    return unicodedata.normalize("NFC", nom).casefold()


class Impossible(Exception):
    """Une lecture qui ne peut pas aboutir (temps écoulé, Git illisible) : la vérification est refusée."""


# --- La forme ---------------------------------------------------------------------------------------------------------------------------

def _mot_litteral(mot: str) -> bool:
    return bool(mot) and not any(c in INTERDITS_DANS_UN_MOT for c in mot)


def _lecteur_de_shell():
    """Le lecteur de shell (`decouper`) de la garde de npm, tel que le processus qui appelle ce module le porte déjà (la garde lancée comme script, ou importée) ;
    None quand aucune garde n'est chargée : le chemin `--comparer-main` de la copie figée n'en a ni besoin ni import, et toute forme est alors refusée."""
    for nom in ("npm_guard", "__main__"):
        lecteur = getattr(sys.modules.get(nom), "decouper", None)
        if callable(lecteur):
            return lecteur
    return None


def forme_admise(commande, cwd):
    """Le dossier visé (chemin absolu résolu) quand la commande est exactement `npm ci` ou `cd <dossier> && npm ci`, sinon None.
    Fonction pure sur le lecteur de shell de la garde (decouper, segments) : aucune expression régulière sur le texte de la commande.
    `npm ci` nu demande le dossier courant du hook ; `cd` accepte un mot littéral, absolu ou relatif à ce dossier."""
    decouper = _lecteur_de_shell()
    if decouper is None:
        return None
    if not isinstance(commande, str) or "\n" in commande or "#" in commande:
        return None
    sous_commandes = []
    try:
        jetons = decouper(commande, sous_commandes)
    except Exception:   # Syntaxe comprise : illisible, refusé
        return None
    if sous_commandes:
        return None
    cwd_utile = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else None
    if jetons == [("w", "npm"), ("w", "ci")]:
        return os.path.realpath(cwd_utile) if cwd_utile else None
    if (len(jetons) == 5 and jetons[0] == ("w", "cd") and jetons[2] == ("op", "&&")
            and jetons[3:] == [("w", "npm"), ("w", "ci")] and jetons[1][0] == "w"):
        return _dossier_du_cd(jetons[1][1], cwd_utile)
    return None


def _dossier_du_cd(dossier, cwd_utile):
    """Le dossier (chemin absolu résolu) que désigne le mot d'un `cd` littéral, ou None : mot non littéral, « . » ou « .. » dans le chemin, cd relatif sans dossier
    courant du hook ou sous un CDPATH. Source unique de `npm ci` et de l'installation (R-20261130-31)."""
    if not _mot_litteral(dossier) or dossier.startswith(("-", "+", "=")):
        return None
    if {".", ".."} & set(dossier.split("/")):   # « .. » est physique ici et logique pour le shell (lien symbolique) : refusé
        return None
    if os.path.isabs(dossier):
        return os.path.realpath(dossier)
    if os.environ.get("CDPATH") or not cwd_utile:   # sous bash, CDPATH peut envoyer « cd mothra » ailleurs : cd relatif refusé
        return None
    return os.path.realpath(os.path.join(cwd_utile, dossier))


# --- Les lectures de Git ------------------------------------------------------------------------------------------------------------------

class _Git:
    def __init__(self, dossier: str, fin: float):
        self.dossier, self.fin = dossier, fin

    def lire(self, sous_commande: str, *arguments: str):
        """(code, sortie, erreur) d'une lecture de Git, la sortie en octets."""
        if sous_commande not in LECTURES_GIT:
            raise Impossible
        reste = self.fin - time.monotonic()
        if reste <= 0:
            raise Impossible
        r = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", self.dossier, sous_commande, *arguments],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=reste, env=ENV_GIT)
        return r.returncode, r.stdout, r.stderr


def _dossier_des_worktrees(commun: str, worktrees):
    """Le dossier des worktrees du lab, résolu par le module des chemins du lab (jamais écrit ici), liens suivis."""
    if worktrees is not None:
        return os.path.realpath(str(worktrees))
    import lab_paths
    contenu = lab_paths.content_root()   # depuis la racine de code de la garde (ou PMZILLA_LAB_WORKSPACE), jamais depuis le dépôt visé
    if os.path.realpath(str(Path(commun).parent)) != os.path.realpath(str(contenu)):
        return None   # un dépôt hors du lab : aucun dossier de worktrees ne lui convient
    return os.path.realpath(str(lab_paths.worktrees_folder(contenu)))


def _sous(dossier: str, parent) -> bool:
    return parent is not None and dossier != parent and os.path.commonpath([dossier, parent]) == parent


def _fichiers_du_disque(top: str, fin: float, noms=FICHIERS_PAQUET) -> dict:
    """{chemin relatif à la racine du worktree : contenu} des fichiers de paquet sous mothra/, hors node_modules."""
    trouves = {}
    for racine, dossiers, fichiers in os.walk(os.path.join(top, "mothra")):
        if time.monotonic() > fin:
            raise Impossible
        dossiers[:] = [d for d in dossiers if d != "node_modules"]
        for nom in fichiers:
            if _cle(nom) in noms:   # le disque du Mac ne distingue pas .NPMRC de .npmrc : npm lit l'un comme l'autre
                chemin = os.path.join(racine, nom)
                with open(chemin, "rb") as f:
                    trouves[os.path.relpath(chemin, top)] = f.read()
    return trouves


def _fichiers_de_origine(git: _Git, ref="refs/remotes/origin/main", noms=FICHIERS_PAQUET) -> dict:
    """{chemin : contenu} des mêmes fichiers dans origin/main (ou dans <ref>)."""
    code, sortie, _ = git.lire("ls-tree", "-r", "-z", "--full-tree", ref, "--", "mothra")
    if code != 0:
        raise Impossible
    trouves = {}
    for entree in sortie.split(b"\0"):
        meta, _, chemin = entree.partition(b"\t")
        if not chemin:
            continue
        texte = os.fsdecode(chemin)
        morceaux = texte.split("/")
        if _cle(morceaux[-1]) not in noms or "node_modules" in morceaux[:-1]:
            continue
        code, contenu, _ = git.lire("cat-file", "blob", meta.split()[2].decode("ascii"))
        if code != 0:
            raise Impossible
        trouves[texte] = contenu
    return trouves


def _verifier(dossier, worktrees, complet=True):
    fin = time.monotonic() + DELAI_TOTAL
    cible = os.path.realpath(str(dossier))
    if not os.path.isdir(cible):
        return [("worktree", None)]
    git = _Git(cible, fin)
    code, sortie, erreur = git.lire("rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir", "--git-common-dir")
    if code != 0:
        return [("worktree", None)] if b"not a git repository" in erreur else [("origine", None)]
    lignes = sortie.decode("utf-8", "surrogateescape").split("\n")
    if len(lignes) < 3 or not all(lignes[:3]):
        return [("origine", None)]
    top, gitdir, commun = (os.path.realpath(ligne) for ligne in lignes[:3])
    if cible != os.path.join(top, "mothra") or gitdir == commun or not _sous(top, _dossier_des_worktrees(commun, worktrees)):
        return [("worktree", None)]
    echecs = []
    if os.path.lexists(os.path.join(commun, NOM_VERROU)):
        echecs.append(("fin", None))
    if not complet:   # l'installation (R-20261130-31) change les fichiers de paquet : seuls le dossier et la fin en cours comptent, pas l'égalité avec origin/main
        return echecs
    code, _, _ = git.lire("rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}")
    origine_lisible = code == 0
    if not origine_lisible:
        echecs.append(("origine", None))
    code, sortie, _ = git.lire("status", "--porcelain=v1", "--untracked-files=normal")
    if code != 0:
        if origine_lisible:
            echecs.append(("origine", None))
    elif sortie.strip():
        echecs.append(("non-commite", None))
    if origine_lisible:
        sur_disque, dans_origine = _fichiers_du_disque(top, fin), _fichiers_de_origine(git)
        for chemin in sorted(set(sur_disque) | set(dans_origine)):
            if sur_disque.get(chemin) != dans_origine.get(chemin):
                echecs.append((FICHIERS_PAQUET[_cle(chemin.rsplit("/", 1)[-1])], chemin))
    return sorted(echecs, key=lambda e: ORDRE.index(e[0]))   # le tri est stable : les chemins gardent leur ordre alphabétique


def verifier(dossier, worktrees=None, complet=True) -> list:
    """Les conditions en échec, dans l'ordre de la conception D7, sous forme de paires (code, chemin relatif ou None) ; [] si `npm ci`
    est admis dans ce dossier. `worktrees` remplace le dossier des worktrees du lab (tests). `complet` faux : seulement le dossier mothra d'un worktree et la fin
    en cours (installation, R-20261130-31). Toute exception : `impossible`."""
    try:
        return _verifier(dossier, worktrees, complet)
    except Exception:   # Impossible, TimeoutExpired, OSError, MemoryError : dans le doute, refusé
        return [("impossible", None)]


def echecs(commande, cwd, worktrees=None) -> list:
    """La décision pour une commande réduite à `npm ci` : la forme d'abord (elle arrête seule), puis les conditions du dossier."""
    try:
        cible = forme_admise(commande, cwd)
        if cible is None:
            return [("forme", None)]
        return verifier(cible, worktrees)
    except Exception:
        return [("impossible", None)]


# --- L'installation (R-20261130-31, levées du point 10, D4 et D10) --------------------------------------------------------------------------

# Écritures littérales admises de la sous-commande : jamais d'abréviation ni d'alias de npm (isntall, up, upgrade…), qui restent refusés par la garde.
MOTS_INSTALLATION = ("install", "i", "add", "update")
MOTS_AJOUT = ("install", "i", "add")
# Options admises : versions exactes (invariant 14 de mothra), pas de script de cycle de vie, pas de configuration par option. Ni -g, ni --prefix, ni --registry.
OPTIONS_INSTALLATION = frozenset({"--save-exact", "-E", "--save-dev", "-D", "--ignore-scripts", "--package-lock-only", "--no-audit", "--no-fund"})
NOM_PAQUET = r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*"
VERSION_EXACTE = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?"   # ni plage, ni étiquette (latest), ni alias, ni dépôt, ni URL
PAQUET_AVEC_VERSION = re.compile(rf"{NOM_PAQUET}@{VERSION_EXACTE}")
PAQUET_SANS_VERSION = re.compile(NOM_PAQUET)
PAQUET_GLOBAL = "@fission-ai/openspec"   # la seule installation globale admise (D10)


def _mots_de_la_commande(commande):
    """Les mots d'une commande réduite à `[cd <dossier> &&] npm …` sans autre opérateur, et le mot du `cd` ; None si la commande a une autre forme."""
    decouper = _lecteur_de_shell()
    if decouper is None:
        return None
    if not isinstance(commande, str) or "\n" in commande or "#" in commande:
        return None
    sous_commandes = []
    try:
        jetons = decouper(commande, sous_commandes)
    except Exception:   # Syntaxe comprise : illisible, refusé
        return None
    if sous_commandes:
        return None
    cd = None
    if len(jetons) >= 4 and jetons[0] == ("w", "cd") and jetons[2] == ("op", "&&") and jetons[1][0] == "w":
        cd, jetons = jetons[1][1], jetons[3:]
    if not jetons or any(j[0] != "w" or not _mot_litteral(j[1]) for j in jetons):
        return None
    return cd, [j[1] for j in jetons]


def _lire_installation(commande, cwd):
    """(genre, dossier, espace) d'une installation admise, sinon None ; `espace` : la valeur de l'unique option -w, --workspace ou --workspace=, ou None."""
    lu = _mots_de_la_commande(commande)
    if lu is None:
        return None
    cd, mots = lu
    if len(mots) < 2 or mots[0] != "npm" or mots[1] not in MOTS_INSTALLATION:
        return None
    sous, args = mots[1], mots[2:]
    if sous == "install" and cd is None and len(args) == 2 and args[0] == "-g":   # la seule forme : `npm install -g <paquet>@<version exacte>` (ni i, ni add, ni --global, ni ordre inverse)
        if re.fullmatch(re.escape(PAQUET_GLOBAL) + "@" + VERSION_EXACTE, args[1]):
            return ("global", None, None)
        return None
    espaces, i = [], 0
    while i < len(args):
        a = args[i]
        if a in ("-w", "--workspace"):   # une valeur séparée, jamais une autre option
            if i + 1 >= len(args) or args[i + 1].startswith("-"):
                return None
            espaces.append(args[i + 1])
            i += 2
            continue
        if a.startswith("--workspace="):
            if len(a) == len("--workspace="):
                return None
            espaces.append(a[len("--workspace="):])
        elif a.startswith("-"):
            if a not in OPTIONS_INSTALLATION:
                return None
        elif not (PAQUET_AVEC_VERSION.fullmatch(a) or (sous == "update" and PAQUET_SANS_VERSION.fullmatch(a))):
            return None
        i += 1
    if len(espaces) > 1:
        return None
    cwd_utile = cwd if isinstance(cwd, str) and os.path.isabs(cwd) else None
    dossier = _dossier_du_cd(cd, cwd_utile) if cd is not None else (os.path.realpath(cwd_utile) if cwd_utile else None)
    return ("mothra", dossier, espaces[0] if espaces else None) if dossier else None


def espace_demande(commande):
    """La valeur de l'option d'espace de travail d'une installation admise, ou None (aucune option, ou forme non admise)."""
    lu = _lire_installation(commande, "/")
    return lu[2] if lu else None


def paquets_du_depot(dossier):
    """L'ensemble des valeurs admises pour -w dans ce dossier d'installation : chaque entrée du tableau `workspaces` de son package.json et le `name` du package.json de
    cette entrée. Une entrée avec `*`, un « .. », un chemin absolu, un lien symbolique ou hors du dossier (chemin réel) n'est jamais admise. None : package.json
    illisible ou invalide, ou `workspaces` qui n'est pas une liste de textes."""
    import json
    try:
        racine = os.path.realpath(str(dossier))
        with open(os.path.join(racine, "package.json"), "rb") as f:
            donnees = json.loads(f.read().decode("utf-8"))
        entrees = donnees.get("workspaces") if isinstance(donnees, dict) else None
        if not isinstance(entrees, list) or not all(isinstance(e, str) for e in entrees):
            return None
    except Exception:
        return None
    admis = set()
    for entree in entrees:
        if not entree or "*" in entree or entree.startswith("/") or ".." in entree.split("/") or not _mot_litteral(entree):
            continue
        chemin = os.path.join(racine, entree)
        if os.path.islink(chemin) or not os.path.isdir(chemin) or not _sous(os.path.realpath(chemin), racine):
            continue
        admis.add(entree)
        try:
            with open(os.path.join(chemin, "package.json"), "rb") as f:
                nom = json.loads(f.read().decode("utf-8")).get("name")
            if isinstance(nom, str) and nom:
                admis.add(nom)
        except Exception:
            pass
    return frozenset(admis)


def forme_installation(commande, cwd):
    """(genre, dossier) quand la commande est une installation admise, sinon None. Genre `mothra` : `npm install|i|add|update`, dans le dossier courant du hook ou après
    un `cd <dossier> &&` littéral, avec des options de OPTIONS_INSTALLATION et des paquets `nom@version exacte` (`nom` seul pour update) ; dossier : chemin absolu résolu.
    Genre `global` : la seule forme `npm install -g @fission-ai/openspec@<version exacte>` (ni `i`, ni `add`, ni `--global`, ni le paquet avant `-g`), sans `cd`, dossier None. Fonction pure sur le lecteur
    de shell de la garde ; aucun alias, aucune abréviation, aucun lanceur, rien avant ni après."""
    lu = _lire_installation(commande, cwd)
    return lu[:2] if lu else None


def echecs_installation(commande, cwd, worktrees=None) -> list:
    """La décision pour une commande d'installation : la forme d'abord (elle arrête seule), puis, hors installation globale, le dossier mothra d'un worktree de branche
    sans fin en cours. Même format que `echecs` ; [] : admise."""
    try:
        forme = _lire_installation(commande, cwd)
        if forme is None:
            return [("forme", None)]
        if forme[0] == "global":
            return []
        echecs = verifier(forme[1], worktrees, complet=False)
        if echecs or forme[2] is None:
            return echecs
        admis = paquets_du_depot(forme[1])   # l'espace n'est calculé qu'une fois la condition du dossier tenue
        return [] if admis is not None and forme[2] in admis else [("espace", None)]
    except Exception:
        return [("impossible", None)]


# --- La comparaison à main (npm ci délégué : gestes.sh npm-ci, design D9) -----------------------------------------------------------------

ENSEMBLE_COMPARE = {**FICHIERS_PAQUET, "npm-shrinkwrap.json": "verrou"}   # l'ensemble de la comparaison à main : celui de la garde, plus le shrinkwrap que npm lit aussi
REF_MAIN = "refs/heads/main"   # la branche locale du dépôt du worktree, jamais origin/main


def comparer_main(racine) -> int:
    """0 : les fichiers de paquet de mothra/ du worktree <racine> (disque compris) sont identiques à ceux de refs/heads/main du même dépôt ; 1 : une différence
    (un fichier présent d'un seul côté en est une) ; 2 : main absent, Git ou disque illisible, dossier qui n'est pas un worktree. Lecture seule, rien n'est imprimé."""
    try:
        fin = time.monotonic() + DELAI_TOTAL
        cible = os.path.realpath(str(racine))
        if not os.path.isdir(cible):
            return 2
        git = _Git(cible, fin)
        code, sortie, _ = git.lire("rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir", "--git-common-dir")
        if code != 0:
            return 2
        lignes = sortie.decode("utf-8", "surrogateescape").split("\n")
        if len(lignes) < 3 or not all(lignes[:3]):
            return 2
        top, gitdir, commun = (os.path.realpath(ligne) for ligne in lignes[:3])
        if cible != top or gitdir == commun:
            return 2
        code, _, _ = git.lire("rev-parse", "--verify", "--quiet", REF_MAIN + "^{commit}")
        if code != 0:
            return 2
        sur_disque = _fichiers_du_disque(top, fin, ENSEMBLE_COMPARE)
        dans_main = _fichiers_de_origine(git, REF_MAIN, ENSEMBLE_COMPARE)
        return 0 if sur_disque == dans_main else 1
    except Exception:   # Impossible, TimeoutExpired, OSError : dans le doute, refusé
        return 2


if __name__ == "__main__":
    import sys
    sys.exit(comparer_main(sys.argv[2]) if len(sys.argv) == 3 and sys.argv[1] == "--comparer-main" else 2)


# --- Le message ---------------------------------------------------------------------------------------------------------------------------

def _propre(chemin) -> str:
    return "".join(c if c.isprintable() else "?" for c in str(chemin))


def phrase(code: str, chemin=None) -> str:
    if code == "espace":
        return PHRASE_ESPACE
    return PHRASES[code].replace("<chemin>", _propre(chemin) if chemin else "")


PREFIXE_INSTALLATION = "garde npm : npm install refusé : "
PHRASE_FORME_INSTALLATION = "forme non admise (npm install, i, add ou update, sans alias ni lanceur ; options -E, -D, --save-exact, --save-dev, --ignore-scripts, --package-lock-only, --no-audit, --no-fund, -w ou --workspace <paquet du dépôt> ; paquets nom@version exacte)"
FIN_INSTALLATION = (". Une session lance npm install, i, add ou update seulement dans le dossier mothra d'un worktree de branche sans fin en cours, sous la forme « npm <commande> [options] [-w <paquet du dépôt>] [paquet@version exacte] » "
                    "ou « cd <dossier> && npm <commande> … », puis npm audit sans fix ; npm install -g seulement pour @fission-ai/openspec@<version exacte>. npm ci, audit fix, publish, exec, x et npx restent refusés.")


def message_installation(liste) -> str:
    """La ligne unique d'une installation refusée : le préfixe, les phrases des conditions en échec jointes par « ; », la phrase de fin. Ni la commande, ni le chemin absolu."""
    return PREFIXE_INSTALLATION + "; ".join(PHRASE_FORME_INSTALLATION if code == "forme" else phrase(code, chemin) for code, chemin in liste) + FIN_INSTALLATION


def message(liste) -> str:
    """La ligne unique d'un `npm ci` refusé : le préfixe, les phrases des conditions en échec jointes par « ; », la phrase de fin.
    Elle n'imprime ni la commande, ni le chemin absolu du worktree, ni le contenu d'un fichier."""
    return PREFIXE + "; ".join(phrase(code, chemin) for code, chemin in liste) + FIN_DE_MESSAGE
