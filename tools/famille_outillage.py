#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
PMZilla Lab : la famille de l'outillage et ce qu'une de ses suites lit vraiment (change train-proof-time-tooling-family, design D1, D2, interface I1 ; R-20261206-10, R-20261206-89).

    python3 -I tools/famille_outillage.py --lectures <suite> [--json] [--repo <dossier>] [--tip <commit>]

    python3 tools/famille_outillage.py --lectures manual

`famille(repo, tip)` rend `(noms, None)` ou `(None, "calcul impossible")` : les noms de tests/suites_outillage.txt lus au sommet par `git show`, commentaires et lignes vides ignorés, triés.
`lectures(repo, tip, suite)` rend `(frozenset de chemins relatifs à la racine, None)` ou `(None, "lectures non déterminées")` ; jamais d'exception. Tout est lu au sommet par Git
(`git ls-tree`, `git show`), jamais dans le dossier de travail, et rien n'est exécuté : les fichiers Python sont lus par leur arbre syntaxique. L'ensemble est l'union de :

  1. les fichiers que nomme une déclaration de copie (toute variable de module dont le nom contient `COPIES` : des tuples de littéraux et leurs concaténations), sous tools/ ;
  2. les modules de tools/ importés, transitivement, par les fichiers de test de la suite, par les aides de tests qu'ils importent et par les fichiers Python des points 1, 3 et 4 ;
  3. chaque chemin construit depuis la racine du dépôt par des littéraux seulement (`RACINE / "tools" / "x.sh"`) ; un dossier met tous les fichiers dessous dans l'ensemble ;
  4. les sources des appels de copie (`shutil.copy`, `copy2`, `copyfile`, `copytree`, `subprocess` dont la liste commence par `cp`) : un littéral est une lecture, une source qui ne nomme aucune racine n'en est pas
     une, une boucle sur une déclaration de copie ajoute les fichiers de la déclaration, un copieur d'un niveau est jugé à chacun de ses appels ; tout autre cas qui nomme une racine est `lectures non déterminées`.

Un fichier qui ne se lit pas, un import qui ne se résout ni dans tools/, ni sous tests/, ni dans la bibliothèque standard, une déclaration qui n'est pas faite de littéraux : `lectures non déterminées` (fermé).
Un nom importé qui porte plusieurs fichiers (deux aides homonymes de deux dossiers de tests) est lu dans tous (l'union : le côté sûr). Le texte d'un script écrit par une aide n'est jamais analysé.
Ligne de commande : `lectures : <suite> : <n> fichiers` puis un chemin par ligne, ou un objet JSON `{"suite", "lectures", "raison"}` ; codes 0 (un ensemble), 1 (`lectures non déterminées`), 2 (usage : une ligne
`famille_outillage : usage : …` sur la sortie d'erreur, rien sur la sortie standard). Bibliothèque standard seulement. N'écrit nulle part.
Appelant : tools/preuve_arbre.py (`ensemble_court`, import à la demande).
Remplace : rien (le court sélectionnait toute suite qui nomme un fichier de la plage). Retrait : avec la règle de contact de la porte courte, sur décision de l'auteur.
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True

LISTE = "tests/suites_outillage.txt"
IMPOSSIBLE = "calcul impossible"
INDETERMINE = "lectures non déterminées"
SUITE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]*")     # la règle des noms de suite de tools/ci_local.sh (comme SUITE_LEGERE de tools/preuve_arbre.py)
SOMMET = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./^~@{}-]*")
GIT_TIMEOUT = 30
ALIAS_DE_DISTRIBUTION = {"pyyaml": "yaml", "beautifulsoup4": "bs4"}   # le nom d'import que porte une distribution déclarée, quand il diffère de son nom (PyYAML s'importe yaml)
_GIT_REMOVED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS",
                "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
COPIES_NOM = "COPIES"
FONCTIONS_DE_COPIE = ("copy", "copy2", "copyfile", "copytree")
APPELS_DE_PROCESSUS = ("run", "call", "check_call", "check_output", "Popen")
ENVELOPPES = ("str", "Path", "PurePath", "fspath")


class _Racines(dict):
    """Les noms de racine d'un module (nom -> parties du chemin), avec ses constantes de module : un nom posé une seule fois, à un texte ou à un tuple de textes (§constantes§)."""

    def __init__(self):
        super().__init__()
        self.constantes = {}


class _Indetermine(Exception):
    """Le calcul ne peut pas conclure : l'appelant rend `lectures non déterminées`."""


def _git(repo, *args):
    env = {k: v for k, v in os.environ.items() if k not in _GIT_REMOVED}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=GIT_TIMEOUT, env=env, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return 127, b""
    return r.returncode, r.stdout


def _sommet_valide(tip):
    return isinstance(tip, str) and SOMMET.fullmatch(tip) is not None


def famille(repo, tip):
    """`(noms triés, None)` ou `(None, "calcul impossible")` : tests/suites_outillage.txt au sommet ; jamais d'exception."""
    try:
        if not _sommet_valide(tip):
            return None, IMPOSSIBLE
        code, sortie = _git(repo, "show", f"{tip}:{LISTE}")
        if code != 0:
            return None, IMPOSSIBLE
        noms = set()
        for ligne in sortie.decode("utf-8").splitlines():
            nom = ligne.partition("#")[0].strip()
            if nom:
                noms.add(nom)
        return tuple(sorted(noms)), None
    except Exception:   # fermé
        return None, IMPOSSIBLE


class _Arbre:
    """L'arbre d'un sommet : la liste de ses fichiers et leur texte, lus par Git."""

    def __init__(self, repo, tip):
        if not _sommet_valide(tip):
            raise _Indetermine("sommet")
        code, sortie = _git(repo, "ls-tree", "-r", "-z", "--name-only", tip)
        if code != 0:
            raise _Indetermine("arbre")
        self.repo, self.tip = repo, tip
        self.fichiers = frozenset(p for p in sortie.decode("utf-8").split("\0") if p)
        self._textes = {}
        self._modules = {}
        for chemin in self.fichiers:
            if chemin.endswith(".py") and (chemin.startswith("tests/") or (chemin.startswith("tools/") and chemin.count("/") == 1)):
                self._modules.setdefault(chemin.rsplit("/", 1)[1][:-3], []).append(chemin)

    def texte(self, chemin):
        if chemin not in self._textes:
            code, sortie = _git(self.repo, "show", f"{self.tip}:{chemin}")
            if code != 0:
                raise _Indetermine(chemin)
            self._textes[chemin] = sortie.decode("utf-8")
        return self._textes[chemin]

    def sous(self, chemin):
        """Les fichiers du chemin : lui-même quand c'est un fichier, tous ceux dessous quand c'est un dossier, sinon lui seul (un chemin absent du sommet reste dans l'ensemble)."""
        if chemin in self.fichiers:
            return {chemin}
        dessous = {p for p in self.fichiers if p.startswith(chemin + "/")}
        return dessous or {chemin}

    def est_dossier(self, chemin):
        return chemin not in self.fichiers and any(p.startswith(chemin + "/") for p in self.fichiers)

    def modules(self, nom):
        """Les fichiers `<nom>.py` de tools/ (au premier niveau) et de tests/ (à toute profondeur)."""
        return self._modules.get(nom, [])


# --- les valeurs de chemin : un chemin relatif à la racine du dépôt, ou rien -----------------------------------------------------------------------

def _est_path(noeud):
    return (isinstance(noeud, ast.Name) and noeud.id in ("Path", "PurePath")) or (isinstance(noeud, ast.Attribute) and noeud.attr in ("Path", "PurePath"))


def _du_fichier(noeud, parties):
    """Les parties du dossier que désigne `Path(__file__)` suivi de .resolve(), .absolute(), .parent, .parents[n] ; None quand l'expression n'est pas de cette forme."""
    if isinstance(noeud, ast.Call) and _est_path(noeud.func) and len(noeud.args) == 1 and not noeud.keywords \
            and isinstance(noeud.args[0], ast.Name) and noeud.args[0].id == "__file__":
        return tuple(parties)
    if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute) and noeud.func.attr in ("resolve", "absolute") and not noeud.args and not noeud.keywords:
        return _du_fichier(noeud.func.value, parties)
    if isinstance(noeud, ast.Attribute) and noeud.attr == "parent":
        base = _du_fichier(noeud.value, parties)
        return base[:-1] if base else None
    if isinstance(noeud, ast.Subscript) and isinstance(noeud.value, ast.Attribute) and noeud.value.attr == "parents" \
            and isinstance(noeud.slice, ast.Constant) and isinstance(noeud.slice.value, int) and noeud.slice.value >= 0:
        base = _du_fichier(noeud.value.value, parties)
        n = noeud.slice.value + 1
        return base[:len(base) - n] if base is not None and len(base) >= n else None
    return None


def _valeur(noeud, racines, parties):
    """`(parties, enracine)` : le chemin relatif à la racine du dépôt que désigne l'expression, `enracine` vrai quand il part de la racine (un nom de racine, ou Path(__file__)... qui y arrive) ; None sinon."""
    if isinstance(noeud, ast.Name):
        return (racines[noeud.id], True) if noeud.id in racines else None
    base = _du_fichier(noeud, parties)
    if base is not None:
        return base, len(base) == 0
    if isinstance(noeud, ast.BinOp) and isinstance(noeud.op, ast.Div):
        droite = noeud.right.value if isinstance(noeud.right, ast.Constant) and isinstance(noeud.right.value, str) else None
        if droite is None and isinstance(noeud.right, ast.Name) and isinstance(getattr(racines, "constantes", {}).get(noeud.right.id), str):
            droite = racines.constantes[noeud.right.id]   # une constante de module : un littéral posé une fois
        gauche = _valeur(noeud.left, racines, parties) if droite is not None else None
        if gauche is None:
            return None
        return gauche[0] + tuple(p for p in droite.split("/") if p), gauche[1]
    if isinstance(noeud, ast.Call) and _est_path(noeud.func) and len(noeud.args) == 1 and not noeud.keywords:
        return _valeur(noeud.args[0], racines, parties)
    if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute) and not noeud.keywords:
        suite = noeud.args[1:] if noeud.func.attr == "join" and _est_os_path(noeud.func.value) and noeud.args else noeud.args if noeud.func.attr == "joinpath" else None
        gauche = (_valeur(noeud.args[0] if noeud.func.attr == "join" else noeud.func.value, racines, parties)) if suite is not None else None
        if gauche is None or not all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in suite):
            return None
        return gauche[0] + tuple(p for a in suite for p in a.value.split("/") if p), gauche[1]
    return None


def _est_os_path(noeud):
    return (isinstance(noeud, ast.Attribute) and noeud.attr == "path" and isinstance(noeud.value, ast.Name) and noeud.value.id == "os") \
        or (isinstance(noeud, ast.Name) and noeud.id in ("path", "posixpath"))


def _litteral(noeud, racines, parties):
    """Les parties d'un chemin enraciné fait de littéraux seulement, ou None."""
    valeur = _valeur(noeud, racines, parties)
    return valeur[0] if valeur is not None and valeur[1] else None


def _deballer(noeud):
    """`str(x)`, `Path(x)`, `os.fspath(x)` : x."""
    while isinstance(noeud, ast.Call) and len(noeud.args) == 1 and not noeud.keywords \
            and ((isinstance(noeud.func, ast.Name) and noeud.func.id in ENVELOPPES) or (isinstance(noeud.func, ast.Attribute) and noeud.func.attr in ENVELOPPES)):
        noeud = noeud.args[0]
    return noeud


def _tuple_litteral(noeud, noms):
    """Le tuple de textes que dit une déclaration : un tuple ou une liste de littéraux, une concaténation, ou un nom déjà déclaré ; sinon _Indetermine."""
    if isinstance(noeud, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in noeud.elts):
        return tuple(e.value for e in noeud.elts)
    if isinstance(noeud, ast.BinOp) and isinstance(noeud.op, ast.Add):
        return _tuple_litteral(noeud.left, noms) + _tuple_litteral(noeud.right, noms)
    if isinstance(noeud, ast.Name) and noeud.id in noms:
        return noms[noeud.id]
    raise _Indetermine("déclaration")


def _importations_de(arbre):
    """Les importations d'un arbre syntaxique : (module de premier niveau, niveau relatif, noms importés)."""
    trouvees = []
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            trouvees.extend((a.name.split(".")[0], 0, ()) for a in noeud.names)
        elif isinstance(noeud, ast.ImportFrom):
            trouvees.append((noeud.module.split(".")[0] if noeud.module else "", noeud.level, tuple(a.name for a in noeud.names)))
        elif _import_dynamique(noeud) and not _chargement_par_chemin(noeud):
            nom = _argument(noeud, 0, "name")
            if isinstance(nom, ast.Constant) and isinstance(nom.value, str) and nom.value.split(".")[0]:
                trouvees.append((nom.value.split(".")[0], 0, ()))
    return trouvees


def _import_dynamique(noeud):
    """Vrai pour un appel de `importlib.import_module`, `__import__` ou `importlib.util.spec_from_file_location`."""
    if not isinstance(noeud, ast.Call):
        return False
    nom = noeud.func.attr if isinstance(noeud.func, ast.Attribute) else noeud.func.id if isinstance(noeud.func, ast.Name) else None
    return nom in ("import_module", "__import__", "spec_from_file_location")


def _chargement_par_chemin(noeud):
    return (noeud.func.attr if isinstance(noeud.func, ast.Attribute) else noeud.func.id) == "spec_from_file_location"


def _argument(appel, position, mot):
    """L'argument de l'appel à cette position, ou à défaut le mot-clé ; None quand il manque."""
    if position < len(appel.args):
        return appel.args[position]
    return next((m.value for m in appel.keywords if m.arg == mot), None)


# --- un module de tests : ses déclarations, ses importations, ses noms de racine, ses copieurs ---------------------------------------------------------

class _Module:
    def __init__(self, arbre, chemin):
        self.chemin = chemin
        self.parties = tuple(chemin.split("/"))
        try:
            self.tree = ast.parse(arbre.texte(chemin))
        except (SyntaxError, ValueError, RecursionError):
            raise _Indetermine(chemin)
        self.racines = _Racines()   # nom de module -> parties (chemin enraciné)
        self.definitions = []   # parties des noms de racine posés au niveau du module
        self.declarations = {}  # nom -> dernière valeur
        self.toutes = {}        # nom -> union des valeurs posées
        self.importations = _importations_de(self.tree)
        self.depuis = {}        # nom importé -> module de départ
        self.de_shutil = set()  # noms importés de shutil
        self.enveloppes = {}    # nom de fonction -> liste de (genre, forme, paramètres, position, base)
        self.de_subprocess = set()  # noms importés de subprocess
        self.souillees = set()  # noms posés à partir d'une expression qui nomme une racine, hors chemin littéral
        self._lire_niveau_module()
        for noeud in ast.walk(self.tree):
            if isinstance(noeud, ast.ImportFrom):
                module = noeud.module.split(".")[0] if noeud.module else ""
                for alias in noeud.names:
                    self.depuis[alias.asname or alias.name] = module
                    if module == "shutil":
                        self.de_shutil.add(alias.asname or alias.name)
                    if module == "subprocess":
                        self.de_subprocess.add(alias.asname or alias.name)
        for noeud in ast.walk(self.tree):
            if isinstance(noeud, (ast.Assign, ast.AnnAssign)) and getattr(noeud, "value", None) is not None:
                cibles = noeud.targets if isinstance(noeud, ast.Assign) else [noeud.target]
                if self.nomme_une_racine(noeud.value) and _litteral(noeud.value, self.racines, self.parties) is None:
                    self.souillees.update(c.id for c in cibles if isinstance(c, ast.Name))

    def _declarer(self, nom, valeurs):
        self.declarations[nom] = valeurs
        self.toutes[nom] = tuple(dict.fromkeys(self.toutes.get(nom, ()) + valeurs))

    def _lire_les_constantes(self):
        """Les noms de module posés UNE seule fois, à un texte ou à un tuple (ou liste) de textes : des littéraux sous un nom."""
        fois, valeurs = {}, {}
        for instruction in self.tree.body:
            if isinstance(instruction, ast.Assign):
                cibles, valeur = instruction.targets, instruction.value
            elif isinstance(instruction, (ast.AnnAssign, ast.AugAssign)):
                cibles, valeur = [instruction.target], instruction.value
            else:
                continue
            for cible in cibles:
                if not isinstance(cible, ast.Name):
                    continue
                fois[cible.id] = fois.get(cible.id, 0) + 1
                if isinstance(instruction, ast.Assign) and isinstance(valeur, ast.Constant) and isinstance(valeur.value, str):
                    valeurs[cible.id] = valeur.value
                elif isinstance(instruction, ast.Assign) and isinstance(valeur, (ast.Tuple, ast.List)) \
                        and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in valeur.elts):
                    valeurs[cible.id] = tuple(e.value for e in valeur.elts)
        self.racines.constantes = {nom: v for nom, v in valeurs.items() if fois[nom] == 1 and COPIES_NOM not in nom}

    def _lire_niveau_module(self):
        self._lire_les_constantes()
        for instruction in self.tree.body:
            if isinstance(instruction, ast.AugAssign) and isinstance(instruction.target, ast.Name) and COPIES_NOM in instruction.target.id:
                if not isinstance(instruction.op, ast.Add):
                    raise _Indetermine("déclaration")
                nom = instruction.target.id
                self._declarer(nom, self.declarations.get(nom, ()) + _tuple_litteral(instruction.value, self.declarations))
                continue
            if isinstance(instruction, ast.Assign):
                cibles, valeur = instruction.targets, instruction.value
            elif isinstance(instruction, ast.AnnAssign) and instruction.value is not None:
                cibles, valeur = [instruction.target], instruction.value
            else:
                continue
            for cible in cibles:
                if not isinstance(cible, ast.Name):
                    continue
                if COPIES_NOM in cible.id:
                    self._declarer(cible.id, _tuple_litteral(valeur, self.declarations))
                    continue
                litteral = _litteral(valeur, self.racines, self.parties)
                if litteral is not None:
                    self.racines[cible.id] = litteral
                    self.definitions.append(litteral)

    def nomme_une_racine(self, noeud):
        """Vrai quand l'expression contient un nom de racine ou un chemin qui part de la racine du dépôt (`Path(__file__)...parents[n]` qui y arrive)."""
        for n in ast.walk(noeud):
            valeur = _valeur(n, self.racines, self.parties)
            if valeur is not None and valeur[1]:
                return True
        return False

    # --- les appels de copie --------------------------------------------------------------------------------------------------------

    def genre_d_appel(self, appel):
        """`copie`, `cp` ou None."""
        f = appel.func
        if isinstance(f, ast.Attribute) and f.attr in FONCTIONS_DE_COPIE and isinstance(f.value, ast.Name) and f.value.id == "shutil":
            return "copie"
        if isinstance(f, ast.Name) and f.id in FONCTIONS_DE_COPIE and f.id in self.de_shutil:
            return "copie"
        nom = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
        if nom in APPELS_DE_PROCESSUS and appel.args and isinstance(appel.args[0], (ast.List, ast.Tuple)):
            elements = appel.args[0].elts
            if elements and isinstance(elements[0], ast.Constant) and elements[0].value == "cp":
                return "cp"
        return None

    def sources(self, appel, genre):
        """Les expressions sources d'un appel de copie ; _Indetermine quand elles ne se lisent pas."""
        if genre == "copie":
            if appel.args:
                return [appel.args[0]]
            for mot in appel.keywords:
                if mot.arg == "src":
                    return [mot.value]
            raise _Indetermine("source")
        elements = appel.args[0].elts[1:]
        if any(isinstance(e, ast.Starred) for e in elements):
            raise _Indetermine("cp")
        sans_options = [e for e in elements if not (isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value.startswith("-"))]
        return sans_options[:-1]

    def mentionne_une_racine(self, noeud):
        """Vrai quand l'expression nomme une racine, directement ou par un nom posé depuis une racine (hors chemin littéral)."""
        return self.nomme_une_racine(noeud) or any(isinstance(n, ast.Name) and n.id in self.souillees for n in ast.walk(noeud))

    def acces(self, appel):
        """`(genre, expressions de chemin)` d'une lecture ou d'un lancement hors copie (règle 5 de D2) ; None sinon."""
        f = appel.func
        if isinstance(f, ast.Name) and f.id == "open":
            premier = _argument(appel, 0, "file")
            return "lecture", [premier] if premier is not None else []
        if isinstance(f, ast.Attribute):
            if f.attr == "open" and isinstance(f.value, ast.Name) and f.value.id == "io":
                premier = _argument(appel, 0, "file")
                return "lecture", [premier] if premier is not None else []
            if f.attr in ("open", "read_text", "read_bytes"):
                return "lecture", [f.value]
            if isinstance(f.value, ast.Name) and f.value.id == "os" and (f.attr == "system" or f.attr.startswith(("exec", "spawn"))):
                return "lancement", self._arguments_de_lancement(appel)
            if isinstance(f.value, ast.Name) and f.value.id == "subprocess" and f.attr in APPELS_DE_PROCESSUS:
                return "lancement", self._arguments_de_lancement(appel)
        if isinstance(f, ast.Name) and f.id in APPELS_DE_PROCESSUS and f.id in self.de_subprocess:
            return "lancement", self._arguments_de_lancement(appel)
        return None

    @staticmethod
    def _arguments_de_lancement(appel):
        elements = []
        for argument in appel.args:
            elements.extend(argument.elts if isinstance(argument, (ast.List, ast.Tuple)) else [argument])
        return elements

    @staticmethod
    def repertoire_courant(appel):
        return next((m.value for m in appel.keywords if m.arg == "cwd"), None)

    def chercher_les_enveloppes(self):
        """Les fonctions de ce module qui passent un de leurs paramètres, tel quel ou joint à une racine, comme source d'une copie ou chemin d'une lecture ou d'un lancement."""
        for noeud in ast.walk(self.tree):
            if not isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            parametres = [a.arg for a in noeud.args.posonlyargs + noeud.args.args]
            for appel in ast.walk(noeud):
                if not isinstance(appel, ast.Call):
                    continue
                genre = self.genre_d_appel(appel)
                if genre is not None:
                    try:
                        sources = self.sources(appel, genre)
                    except _Indetermine:
                        continue
                    for source in sources:
                        if isinstance(source, ast.Name) and source.id in parametres:
                            self._enregistrer(noeud.name, ("copie", "direct", parametres, parametres.index(source.id), None))
                    continue
                acces = self.acces(appel)
                if acces is None:
                    continue
                cwd = self.repertoire_courant(appel)
                if acces[0] == "lancement" and cwd is not None and self.mentionne_une_racine(cwd):
                    continue   # jugé sur ses arguments, à l'endroit du lancement
                for expression in acces[1]:
                    expression = _deballer(expression)
                    if isinstance(expression, ast.Name) and expression.id in parametres and expression.id not in ("self", "cls"):
                        self._enregistrer(noeud.name, ("acces", "direct", parametres, parametres.index(expression.id), None))
                    elif isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.Div) and isinstance(expression.right, ast.Name) \
                            and expression.right.id in parametres:
                        base = _litteral(expression.left, self.racines, self.parties)
                        if base is not None:
                            self._enregistrer(noeud.name, ("acces", "joint", parametres, parametres.index(expression.right.id), base))

    def _enregistrer(self, nom, entree):
        entrees = self.enveloppes.setdefault(nom, [])
        if entree not in entrees:
            entrees.append(entree)


# --- le calcul ---------------------------------------------------------------------------------------------------------------------------------

def _dependances_declarees(texte):
    """Les noms de module que porte la ligne `# dependencies = [...]` du bloc `# /// script` (PEP 723) ; _Indetermine quand elle ne se lit pas comme des littéraux."""
    noms = set()
    dedans = False
    for ligne in texte.splitlines():
        if not dedans:
            dedans = ligne.rstrip() == "# /// script"
            continue
        if ligne.rstrip() == "# ///":
            break
        if ligne.startswith("# dependencies"):
            try:
                declarees = ast.literal_eval(ligne.partition("=")[2].strip())
                if not isinstance(declarees, (list, tuple)) or not all(isinstance(d, str) for d in declarees):
                    raise ValueError
            except (ValueError, SyntaxError):
                raise _Indetermine("dépendances")
            for declaree in declarees:
                distribution = re.split(r"[\[<>=!~; ]", declaree.strip(), maxsplit=1)[0].lower().replace("-", "_")
                noms.add(distribution)
                if distribution in ALIAS_DE_DISTRIBUTION:
                    noms.add(ALIAS_DE_DISTRIBUTION[distribution])
    return noms


class _Calcul:
    def __init__(self, repo, tip, suite):
        self.arbre = _Arbre(repo, tip)
        self.suite = suite
        self.lectures = set()
        self.modules = {}      # chemin -> _Module (fichiers de test et aides de tests)
        self.outils = set()    # chemins des modules de tools/ déjà suivis
        self.enveloppes = {}   # nom -> liste de (genre, forme, paramètres, position, base), tous modules confondus
        self.appels = {}       # nom d'enveloppe de lecture ou de lancement -> nombre d'appels jugés
        self.tiers = []        # (fichier importeur, module) des imports qui ne se résolvent ni dans le dépôt ni dans la bibliothèque standard
        self.stdlib = set(sys.stdlib_module_names)

    # --- les fichiers de la suite et leurs importations (phase 1) --------------------------------------------------------------------------
    def _resoudre(self, chemin, module, niveau, noms):
        """Les fichiers des modules que nomme une importation ; _Indetermine quand elle ne se résout pas."""
        if niveau:
            dossier = chemin.rsplit("/", 1)[0] if "/" in chemin else ""
            for _ in range(niveau - 1):
                dossier = dossier.rsplit("/", 1)[0] if "/" in dossier else ""
            trouves = []
            for nom in ([module] if module else list(noms)):
                candidat = f"{dossier}/{nom}.py" if dossier else f"{nom}.py"
                if candidat not in self.arbre.fichiers:
                    raise _Indetermine(candidat)
                trouves.append(candidat)
            return trouves
        candidats = self.arbre.modules(module)
        if candidats:
            return candidats
        if module in self.stdlib:
            return []
        self.tiers.append((chemin, module))   # jugé à la fin, sur les déclarations du fichier importeur et des fichiers de tools/ de l'ensemble (DN2)
        return []

    def _charger_les_tests(self):
        fichiers = sorted(p for p in self.arbre.fichiers if p.startswith(f"tests/{self.suite}/"))
        if not fichiers:
            raise _Indetermine("suite sans dossier")
        if any(p.endswith(".sh") for p in fichiers):
            raise _Indetermine("tests shell : leurs lectures ne s'analysent pas")   # fermé : seuls les fichiers Python se lisent par leur arbre syntaxique
        a_voir = [p for p in fichiers if p.endswith(".py")]
        outils = []
        while a_voir:
            chemin = a_voir.pop()
            if chemin in self.modules:
                continue
            module = _Module(self.arbre, chemin)
            self.modules[chemin] = module
            module.chercher_les_enveloppes()
            for nom, entrees in module.enveloppes.items():
                for entree in entrees:
                    if entree not in self.enveloppes.setdefault(nom, []):
                        self.enveloppes[nom].append(entree)
            for nom_module, niveau, noms in module.importations:
                for trouve in self._resoudre(chemin, nom_module, niveau, noms):
                    if trouve.startswith("tools/"):
                        outils.append(trouve)
                    else:
                        a_voir.append(trouve)
                        if not trouve.startswith(f"tests/{self.suite}/"):
                            self.lectures.add(trouve)   # l'aide d'un autre dossier de tests est lue (DN4)
            for valeurs in module.toutes.values():
                for nom in valeurs:
                    self.lectures |= self.arbre.sous(f"tools/{nom}")
                    outils.append(f"tools/{nom}")
        self._suivre_les_outils(outils)

    def _suivre_les_outils(self, chemins):
        """Les modules de tools/ que nomment ces chemins, et leurs importations de tools/, transitivement."""
        a_voir = list(chemins)
        while a_voir:
            chemin = a_voir.pop()
            if chemin in self.outils or not chemin.endswith(".py") or chemin not in self.arbre.fichiers:
                continue
            try:
                arbre = ast.parse(self.arbre.texte(chemin))
            except (SyntaxError, ValueError, RecursionError):
                raise _Indetermine(chemin)
            self.outils.add(chemin)
            self.lectures.add(chemin)
            for nom_module, niveau, noms in _importations_de(arbre):
                a_voir.extend(t for t in self._resoudre(chemin, nom_module, niveau, noms) if t.startswith("tools/"))

    # --- les lectures des fichiers de test (phase 2) -----------------------------------------------------------------------------------------
    def _ajouter(self, parties):
        fichiers = self.arbre.sous("/".join(parties))
        self.lectures |= fichiers
        self._suivre_les_outils([f for f in fichiers if f.startswith("tools/")])

    def _valeurs_de_boucle(self, itere, module):
        if isinstance(itere, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in itere.elts):
            return tuple(e.value for e in itere.elts)
        if isinstance(itere, ast.Name):
            if itere.id in module.toutes:
                return module.toutes[itere.id]
            if isinstance(module.racines.constantes.get(itere.id), tuple):
                return module.racines.constantes[itere.id]
            origine = module.depuis.get(itere.id)
            if origine:
                valeurs, trouve = (), False
                for candidat in self.arbre.modules(origine):
                    autre = self.modules.get(candidat)
                    if autre is not None and itere.id in autre.toutes:
                        valeurs, trouve = valeurs + autre.toutes[itere.id], True
                if trouve:
                    return valeurs
        raise _Indetermine(f"boucle : {ast.dump(itere)[:80]}")

    def _juger_une_source(self, source, module, fonctions, boucles, par_un_copieur):
        source = _deballer(source)
        litteral = _litteral(source, module.racines, module.parties)
        if litteral is not None:
            if litteral:
                self._ajouter(litteral)
            return
        if isinstance(source, ast.Name) and fonctions and source.id in fonctions[-1]:
            if par_un_copieur:
                raise _Indetermine("copieur d'un copieur")
            return   # le corps d'un copieur n'est pas jugé : chacun de ses appels l'est
        if isinstance(source, ast.BinOp) and isinstance(source.op, ast.Div) and isinstance(source.right, ast.Name):
            base = _litteral(source.left, module.racines, module.parties)
            if base is not None:
                for cible, itere in reversed(boucles):
                    if cible == source.right.id:
                        for nom in self._valeurs_de_boucle(itere, module):
                            self._ajouter(base + tuple(p for p in nom.split("/") if p))
                        return
                raise _Indetermine(f"source non littérale : {module.chemin}:{source.lineno}")
        if module.nomme_une_racine(source) or any(isinstance(n, ast.Name) and n.id in module.souillees for n in ast.walk(source)):
            raise _Indetermine(f"source non littérale : {module.chemin}:{source.lineno}")

    def _juger_un_chemin(self, expression, module, fonctions):
        """Un chemin d'une lecture ou d'un lancement : un littéral enraciné s'ajoute, un paramètre ou un paramètre joint à une racine est jugé à chaque appel de l'enveloppe, tout autre nom de racine est indéterminé."""
        expression = _deballer(expression)
        litteral = _litteral(expression, module.racines, module.parties)
        if litteral is not None:
            if litteral:
                self._ajouter(litteral)
            return
        if fonctions:
            if isinstance(expression, ast.Name) and expression.id in fonctions[-1]:
                return
            if isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.Div) and isinstance(expression.right, ast.Name) \
                    and expression.right.id in fonctions[-1] and _litteral(expression.left, module.racines, module.parties) is not None:
                return
        if module.mentionne_une_racine(expression):
            raise _Indetermine("chemin non littéral")

    def _juger_un_lancement_depuis_la_racine(self, appel, elements, cwd, module):
        """Cas B3 : un lancement dont le répertoire courant est une racine est jugé sur ses arguments."""
        base = _litteral(_deballer(cwd), module.racines, module.parties)
        if base is None:
            raise _Indetermine("répertoire courant non littéral")
        if any(m.arg == "shell" and not (isinstance(m.value, ast.Constant) and m.value.value is False) for m in appel.keywords):
            raise _Indetermine("chaîne shell")
        for element in elements:
            element = _deballer(element)
            litteral = _litteral(element, module.racines, module.parties)
            if litteral is not None:
                if litteral:
                    self._ajouter(litteral)
            elif isinstance(element, ast.Constant) and isinstance(element.value, str):
                if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", element.value):
                    raise _Indetermine("chaîne shell")
                parties = base + tuple(p for p in element.value.split("/") if p)
                chemin = "/".join(parties)
                if parties and (chemin in self.arbre.fichiers or self.arbre.est_dossier(chemin)):
                    self._ajouter(parties)
            else:
                raise _Indetermine("argument non littéral")

    def _juger_un_acces(self, appel, genre, expressions, module, fonctions):
        cwd = module.repertoire_courant(appel)
        if genre == "lancement" and cwd is not None and module.mentionne_une_racine(cwd):
            self._juger_un_lancement_depuis_la_racine(appel, expressions, cwd, module)
            return
        for expression in expressions:
            self._juger_un_chemin(expression, module, fonctions)

    def _juger_un_import_dynamique(self, appel, module):
        if _chargement_par_chemin(appel):
            chemin = _argument(appel, 1, "location")
            chemin = _deballer(chemin) if chemin is not None else None
            if not (isinstance(chemin, ast.Constant) and isinstance(chemin.value, str)) \
                    and (chemin is None or _litteral(chemin, module.racines, module.parties) is None):
                raise _Indetermine("chargement par chemin non littéral")
            return
        nom = _argument(appel, 0, "name")
        if not (isinstance(nom, ast.Constant) and isinstance(nom.value, str)):
            raise _Indetermine("import dynamique non littéral")

    def _juger_un_appel(self, appel, module, fonctions, boucles):
        if _import_dynamique(appel):
            self._juger_un_import_dynamique(appel, module)
        genre = module.genre_d_appel(appel)
        if genre is not None:
            for source in module.sources(appel, genre):
                self._juger_une_source(source, module, fonctions, boucles, par_un_copieur=False)
            return
        acces = module.acces(appel)
        if acces is not None:
            self._juger_un_acces(appel, acces[0], acces[1], module, fonctions)
        f = appel.func
        nom = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
        if nom not in self.enveloppes:
            if acces is None:
                self._refuser_un_chemin_partiel_non_juge(appel, nom, module)
            return
        for entree in self.enveloppes[nom]:
            genre_d_entree, forme, parametres, position, base = entree
            decalage = 1 if isinstance(f, ast.Attribute) and parametres[0] in ("self", "cls") else 0
            donne = appel.args[position - decalage] if 0 <= position - decalage < len(appel.args) else None
            if donne is None:
                donne = next((mot.value for mot in appel.keywords if mot.arg == parametres[position]), None)
            if donne is None:
                raise _Indetermine("argument de l'enveloppe")
            if genre_d_entree == "acces":
                self.appels[nom] = self.appels.get(nom, 0) + 1
            if forme == "direct":
                self._juger_une_source(donne, module, fonctions, boucles, par_un_copieur=True)
            else:
                donne = _deballer(donne)
                if not (isinstance(donne, ast.Constant) and isinstance(donne.value, str)):
                    raise _Indetermine("argument non littéral d'une enveloppe")
                self._ajouter(base + tuple(p for p in donne.value.split("/") if p))

    def _refuser_un_chemin_partiel_non_juge(self, appel, nom, module):
        """Revue d'Argus, tour 2, P7 (D2, règle 5) : un chemin enraciné joint à un nom non littéral, passé à un appel que rien ne juge (ni copie, ni lecture, ni enveloppe reconnue : lambda, paramètre nommé seulement, alias local, *args), est `lectures non déterminées`."""
        if nom in ENVELOPPES:
            return   # str(...), Path(...) : l'appel qui porte le résultat le juge
        for donne in list(appel.args) + [m.value for m in appel.keywords]:
            donne = _deballer(donne.value if isinstance(donne, ast.Starred) else donne)
            if isinstance(donne, ast.BinOp) and isinstance(donne.op, ast.Div) and _litteral(donne, module.racines, module.parties) is None \
                    and _litteral(donne.left, module.racines, module.parties) is not None:
                raise _Indetermine(f"chemin partiel passé à un appel non reconnu : {module.chemin}:{appel.lineno}")

    def _parcourir(self, noeud, module, fonctions, boucles):
        if isinstance(noeud, ast.BinOp) and isinstance(noeud.op, ast.Div):
            litteral = _litteral(noeud, module.racines, module.parties)
            if litteral is not None:
                if litteral:
                    self._ajouter(litteral)
                return
            if _litteral(noeud.left, module.racines, module.parties) is not None:
                self._parcourir(noeud.right, module, fonctions, boucles)   # un chemin partiel : sa base n'est pas une lecture ; l'appel de copie qui le porte le juge
                return
        if isinstance(noeud, ast.Call):
            self._juger_un_appel(noeud, module, fonctions, boucles)
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            parametres = {a.arg for a in noeud.args.posonlyargs + noeud.args.args + noeud.args.kwonlyargs}
            for enfant in ast.iter_child_nodes(noeud):
                self._parcourir(enfant, module, fonctions + [parametres], boucles)
            return
        if isinstance(noeud, (ast.For, ast.AsyncFor)):
            self._parcourir(noeud.iter, module, fonctions, boucles)
            nouvelles = boucles + [(noeud.target.id, noeud.iter)] if isinstance(noeud.target, ast.Name) else boucles
            for enfant in noeud.body + noeud.orelse:
                self._parcourir(enfant, module, fonctions, nouvelles)
            return
        for enfant in ast.iter_child_nodes(noeud):
            self._parcourir(enfant, module, fonctions, boucles)

    def _verifier_les_valeurs(self):
        """Cas B2 : une enveloppe nommée ailleurs que comme fonction d'un appel direct (valeur passée, alias, importée sous un autre nom) donne `lectures non déterminées`."""
        noms = set(self.enveloppes)
        for module in self.modules.values():
            parents = {enfant: noeud for noeud in ast.walk(module.tree) for enfant in ast.iter_child_nodes(noeud)}
            for noeud in ast.walk(module.tree):
                if isinstance(noeud, ast.ImportFrom) and any(a.name in noms and a.asname and a.asname != a.name for a in noeud.names):
                    raise _Indetermine("enveloppe importée sous un autre nom")
                nom = noeud.id if isinstance(noeud, ast.Name) else noeud.attr if isinstance(noeud, ast.Attribute) else None
                if nom in noms:
                    parent = parents.get(noeud)
                    if not (isinstance(parent, ast.Call) and parent.func is noeud):
                        raise _Indetermine("enveloppe passée comme valeur")

    def _verifier_les_appels(self):
        """Une enveloppe de lecture ou de lancement que rien n'appelle ne se juge pas : `lectures non déterminées`."""
        for nom, entrees in self.enveloppes.items():
            if any(e[0] == "acces" for e in entrees) and not self.appels.get(nom):
                raise _Indetermine("enveloppe sans appel")

    def _verifier_les_tiers(self):
        """DN2 : un import tiers se résout quand le fichier importeur ou un fichier de tools/ de l'ensemble le déclare (PEP 723) ; un bloc illisible est indéterminé."""
        declares = {}
        outils = {p for p in self.lectures if p.startswith("tools/") and p.endswith(".py")}
        for importeur, module in self.tiers:
            resolu = False
            for chemin in {importeur} | outils:
                if chemin not in declares:
                    declares[chemin] = _dependances_declarees(self.arbre.texte(chemin))
                if module.lower().replace("-", "_") in declares[chemin]:
                    resolu = True
                    break
            if not resolu:
                raise _Indetermine(module)

    def calculer(self):
        self._charger_les_tests()
        self._verifier_les_valeurs()
        for module in list(self.modules.values()):
            for parties in module.definitions:   # la définition d'un nom de racine : un dossier de base n'est pas une lecture, un fichier l'est
                chemin = "/".join(parties)
                if parties and not self.arbre.est_dossier(chemin):
                    self._ajouter(parties)
            for instruction in module.tree.body:
                if isinstance(instruction, ast.Assign) and all(isinstance(c, ast.Name) and c.id in module.racines for c in instruction.targets) \
                        and _litteral(instruction.value, module.racines, module.parties) is not None:
                    continue
                self._parcourir(instruction, module, [], [])
        self._verifier_les_appels()
        self._verifier_les_tiers()
        return frozenset(self.lectures)


def lectures(repo, tip, suite):
    """`(frozenset de chemins, None)` ou `(None, "lectures non déterminées")` ; jamais d'exception (design D2, interface I1)."""
    try:
        if not isinstance(suite, str) or not SUITE.fullmatch(suite):
            return None, INDETERMINE
        return _Calcul(repo, tip, suite).calculer(), None
    except Exception:   # fermé : toute panne, une erreur de Git comprise
        return None, INDETERMINE


# --- la ligne de commande ---------------------------------------------------------------------------------------------------------------------------

USAGE = "famille_outillage : usage : famille_outillage.py --lectures <suite> [--json] [--repo <dossier>] [--tip <commit>]"


def _usage(detail=None):
    print(USAGE if detail is None else f"famille_outillage : usage : {detail}", file=sys.stderr)
    return 2


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    suite, en_json, depot, sommet = None, False, None, None
    while arguments:
        mot = arguments.pop(0)
        if mot == "--json" and not en_json:
            en_json = True
        elif mot in ("--lectures", "--repo", "--tip") and arguments:
            valeur = arguments.pop(0)
            if mot == "--lectures" and suite is None:
                suite = valeur
            elif mot == "--repo" and depot is None:
                depot = valeur
            elif mot == "--tip" and sommet is None:
                sommet = valeur
            else:
                return _usage()
        else:
            return _usage()
    sommet = "HEAD" if sommet is None else sommet
    if suite is None or not SUITE.fullmatch(suite) or not _sommet_valide(sommet):
        return _usage()
    depot = depot or os.getcwd()
    code, sortie = _git(depot, "ls-tree", "-r", "-z", "--name-only", sommet, "--", f"tests/{suite}")
    if code != 0 or not sortie.strip(b"\0"):
        return _usage(f"pas de dossier tests/{suite}/ au sommet")
    lues, raison = lectures(depot, sommet, suite)
    chemins = sorted(lues) if lues is not None else []
    if en_json:
        print(json.dumps({"suite": suite, "lectures": chemins, "raison": raison or ""}, ensure_ascii=False))
    elif raison is not None:
        print(f"lectures : {suite} : {raison}")
    else:
        print(f"lectures : {suite} : {len(chemins)} fichiers")
        for chemin in chemins:
            print(chemin)
    return 1 if raison is not None else 0


if __name__ == "__main__":
    sys.exit(main())
