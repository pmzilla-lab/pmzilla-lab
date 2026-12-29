#!/usr/bin/env python3
"""PMZilla Lab : ce que le tronc direct refuse en 91 en plus des chemins protégés, module autonome de la copie figée de pousser_main.sh (change test-strategy-protection-specs, lignes G1 à G5 et H49 à H54 de l'audit du 12/12 ; décision de l'auteur du 12/12 12:33, Q2).

    python3 -I refus_tronc.py desserre --repo <dépôt> --base <base> --tip <sommet> [--json]

Exemple :

    python3 -I tools/refus_tronc.py desserre --repo . --base main --tip 0123456789abcdef0123456789abcdef01234567 --json

Imprime les éléments que la plage <base> -> <sommet exact> desserre ou touche et que la voie par chemins (voie_protegee.py) ne voit pas : `listes` (une liste de données de l'outillage (dont la liste unique des chemins sensibles) ou un ensemble de garde qui perd une entrée, une
prédiction de masquage changée, retirée ou créée avec des cellules publiées) et `garde_jira` (un symbole de la garde d'écriture de Jira dont une ligne change, un import réseau ajouté
hors des tests, un test de la garde dont une ligne est retirée, le contenu de GARDE_JIRA qui change). Avec --json : `{"format": 1, "listes": [...], "garde_jira": [...], "raison": null}`. Code 0 : rien ; 1 : au moins un élément ou un calcul
impossible (la `raison` est alors une phrase fixe et les deux listes peuvent être vides : le doute refuse, il n'ouvre jamais la voie) ; 2 : usage. Lecture seule : rien n'est écrit.

Autonome : bibliothèque standard seulement, aucun import de finish_checks.py (absent de la copie figée, design D9). LISTES_DE_DONNEES est la liste propre de ce module, testée par tests/refus_tronc/test_refus_tronc.py ; seuls les ENSEMBLES_DONT_* suivent ceux de tools/finish_checks.py ; la garde de Jira
(GARDE_JIRA, TESTS_GARDE_JIRA, MODULES_HTTP) est lue à la base, dans le texte de tools/finish_checks.py, par `ast` : jamais copiée ici. Le test de ce module (tests/refus_tronc/) compare les ensembles ENSEMBLES_DONT_* à ceux de finish_checks.py et
les résultats à ceux de ses fonctions sur des dépôts jetables. Version volontairement prudente : un calcul qui diffère de celui de finish_checks.py refuse plus, jamais moins.
Remplace : rien (le tronc ne lisait ni les listes desserrées ni la garde Jira). Retrait : quand tools/finish_checks.py importera ce module (une seule source).
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True   # lecture seule : aucun fichier .pyc

PREFIXE = "refus_tronc : "
FORMAT = 1
_HEX40 = re.compile(r"[0-9a-f]{40}")

LISTE_UNIQUE = "tools/voie_protegee_paths.txt"   # la liste unique des chemins sensibles (change test-strategy-simple-push, design D5 et D6) ; remplace tools/finish_protected.txt, qui n'est plus surveillée
LISTES_DE_DONNEES = (LISTE_UNIQUE, "tools/finish_masking_paths.txt", "tools/finish_db_paths.txt", "tools/finish_e2e_paths.txt", "tests/suites_classe_a.txt", "tests/suites_protection.txt", "tests/suites_protectrices.txt")
FICHIER_DES_ENSEMBLES = "tools/finish_checks.py"
FICHIERS_DES_ENSEMBLES = (FICHIER_DES_ENSEMBLES, "tools/causes_r2.py")
ENSEMBLES_DONT_L_AJOUT_DESSERRE = ("CHEMINS_ADMIS",)
ENSEMBLES_DONT_LE_RETRAIT_DESSERRE = ("CHEMINS_SANS_ATTESTATION", "GARANTIE_MASQUAGE", "RACINES_FERMETURE", "GRAINES_FERMETURE", "TESTS_VOISINS_JUGES_B", "RACINES_GARDES_A", "TESTS_GARDE_JIRA", "MODULES_HTTP", "FICHIERS_R2",
                                      "GARDES_REVUE_OPUS")
NOM_DERIVE = "CHEMINS_ADMISSIBLES"   # dérivé de CHEMINS_ADMIS | CHEMINS_ESSAI à la base tant que main le porte ; absent après le retrait de l'ancien : sa disparition reste un refus prudent
FICHIER_PREDICTION = "prediction-masquage.json"
DOSSIER_DES_CHANGES = "openspec/changes/"
_DATE_ARCHIVE = re.compile(r"^\d{4}-\d{2}-\d{2}-")
_BLOC_DIFF = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)
_ILLISIBLE = object()   # une affectation présente mais qui n'est pas un ensemble littéral : le doute

_GIT_RETIREES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


class Impossible(Exception):
    """Un calcul impossible : Git en échec ou texte illisible. Il refuse."""


def _git(repo, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_RETIREES}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    except OSError:
        raise Impossible("git en échec")


def _afficher(repo, rev: str, chemin: str) -> str | None:
    """Le texte du fichier à une révision, ou None quand le chemin n'y est pas (confirmé par `git ls-tree`) ; tout autre échec de Git est un calcul impossible."""
    fait = _git(repo, "show", f"{rev}:{chemin}")
    if fait.returncode == 0:
        return fait.stdout.decode("utf-8", errors="replace")
    absent = _git(repo, "ls-tree", "--name-only", rev, "--", chemin)
    if absent.returncode == 0 and not absent.stdout.strip():
        return None
    raise Impossible("git en échec")


def _chemins_changes(repo, base: str, tip: str) -> list[str]:
    fait = _git(repo, "diff", "--name-only", "--no-renames", "-z", base, tip)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    return [p.decode("utf-8", errors="replace") for p in fait.stdout.split(b"\0") if p]


# --- les listes de données -------------------------------------------------------------------------------------------------------------

def _motifs(texte: str) -> list[str]:
    return [m for m in (ligne.split("#", 1)[0].strip() for ligne in texte.splitlines()) if m]


def _liste_desserree(repo, base: str, tip: str, chemin: str) -> bool:
    avant = _afficher(repo, base, chemin)
    if avant is None:
        return False
    apres = _afficher(repo, tip, chemin)
    return not set(_motifs(avant)) <= set(_motifs(apres or ""))


# --- les ensembles de garde de finish_checks.py et de causes_r2.py ------------------------------------------------------------------------------

def _ensembles_du_texte(texte: str):
    """({nom : liste d'éléments, ou _ILLISIBLE}, {nom : nombre de liaisons}) des ensembles surveillés, lus par `ast` ; None quand le texte ne s'analyse pas. Seule une affectation de tête de module à un ensemble,
    un tuple ou une liste littéral (ou `frozenset(...)` de l'un d'eux) est lue ; un nom lié plus d'une fois, ou autrement que par cette affectation, est illisible."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    voulus = ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE + (NOM_DERIVE,)
    liaisons = {nom: 0 for nom in voulus}
    etoile = False
    for noeud in ast.walk(arbre):
        noms = []
        if isinstance(noeud, ast.Name) and isinstance(noeud.ctx, (ast.Store, ast.Del)):
            noms = [noeud.id]
        elif isinstance(noeud, (ast.Global, ast.Nonlocal)):
            noms = list(noeud.names)
        elif isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            noms = [noeud.name]
        elif isinstance(noeud, ast.alias):
            if noeud.name == "*":
                etoile = True
            noms = [(noeud.asname or noeud.name).split(".")[0]]
        elif isinstance(noeud, ast.ExceptHandler) and noeud.name:
            noms = [noeud.name]
        for nom in noms:
            if nom in liaisons:
                liaisons[nom] += 1
    resultat: dict = {}
    attendue = ast.dump(ast.parse("CHEMINS_ADMIS | CHEMINS_ESSAI", mode="eval").body)
    for noeud in arbre.body:
        if isinstance(noeud, ast.Assign) and len(noeud.targets) == 1:
            cible, valeur = noeud.targets[0], noeud.value
        elif isinstance(noeud, ast.AnnAssign) and noeud.value is not None:
            cible, valeur = noeud.target, noeud.value
        else:
            continue
        if not isinstance(cible, ast.Name) or cible.id not in voulus:
            continue
        if cible.id == NOM_DERIVE:
            resultat[NOM_DERIVE] = [] if ast.dump(valeur) == attendue and resultat.get(NOM_DERIVE, []) is not _ILLISIBLE else _ILLISIBLE
            continue
        if cible.id in resultat:
            continue
        try:
            if isinstance(valeur, ast.Call) and isinstance(valeur.func, ast.Name) and valeur.func.id == "frozenset" and not valeur.keywords and len(valeur.args) <= 1:
                elements = ast.literal_eval(valeur.args[0]) if valeur.args else ()
            else:
                elements = ast.literal_eval(valeur)
            if not isinstance(elements, (tuple, list, set, frozenset)) or not all(isinstance(e, str) for e in elements):
                raise ValueError
            resultat[cible.id] = list(elements)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            resultat[cible.id] = _ILLISIBLE
    for nom, n in liaisons.items():
        if nom == NOM_DERIVE:
            continue
        if n > 1 or (n == 1 and nom not in resultat):
            resultat[nom] = _ILLISIBLE
    if etoile:
        for nom in voulus:
            resultat[nom] = _ILLISIBLE
    return resultat, liaisons


def _ensembles_a(repo, rev: str):
    """(lu, {nom : liste ou _ILLISIBLE}, total des liaisons par nom) à une révision : un nom lisible dans un seul des deux fichiers est celui-là, dans les deux ou dans aucun il est illisible. Un texte qui ne s'analyse
    pas : (vrai, None, {})."""
    lectures: dict = {}
    total: dict = {}
    lu = False
    for fichier in FICHIERS_DES_ENSEMBLES:
        texte = _afficher(repo, rev, fichier)
        if texte is None:
            continue
        lu = True
        paire = _ensembles_du_texte(texte)
        if paire is None:
            return True, None, {}
        ensembles, liaisons = paire
        for nom, valeur in ensembles.items():
            lectures.setdefault(nom, []).append(valeur)
        for nom, n in liaisons.items():
            total[nom] = total.get(nom, 0) + n
    fusion = {}
    for nom, valeurs in lectures.items():
        lisibles = [v for v in valeurs if v is not _ILLISIBLE]
        fusion[nom] = lisibles[0] if len(lisibles) == 1 else _ILLISIBLE
    return lu, fusion, total


def _importes_sans_source(repo, rev: str) -> set[str]:
    """Les noms surveillés que tools/finish_checks.py ne lie que par un import nommé, sans renommage, de causes_r2 alors que tools/causes_r2.py n'existe pas à la révision (dépôt sans ce fichier : il n'y a rien à lire ni rien à
    desserrer à la base ; un nom lié autrement, ou deux fois, reste illisible, et le doute refuse toujours). Vide dès que causes_r2.py est là."""
    if _afficher(repo, rev, "tools/causes_r2.py") is not None:
        return set()
    texte = _afficher(repo, rev, FICHIER_DES_ENSEMBLES)
    try:
        arbre = ast.parse(texte) if texte is not None else None
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return set()
    if arbre is None:
        return set()
    voulus = set(ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE + (NOM_DERIVE,))
    importes: dict[str, int] = {}
    autres: dict[str, int] = {}
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module == "causes_r2":
            for a in noeud.names:
                if a.name != "*" and a.asname is None:
                    importes[a.name] = importes.get(a.name, 0) + 1
                else:
                    autres[a.asname or a.name] = autres.get(a.asname or a.name, 0) + 1
        elif isinstance(noeud, ast.Name) and isinstance(noeud.ctx, (ast.Store, ast.Del)) and noeud.id in voulus:
            autres[noeud.id] = autres.get(noeud.id, 0) + 1
        elif isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and noeud.name in voulus:
            autres[noeud.name] = autres.get(noeud.name, 0) + 1
        elif isinstance(noeud, ast.alias) and noeud.name == "*":
            autres["*"] = 1
    if autres.get("*"):
        return set()
    return {nom for nom, n in importes.items() if nom in voulus and n == 1 and not autres.get(nom)}


def _ensembles_desserres(repo, base: str, tip: str) -> set[str]:
    noms: set[str] = set()
    lu_base, avant, liaisons_base = _ensembles_a(repo, base)
    if not lu_base or avant is None:
        raise Impossible("ensembles surveillés illisibles à la base")   # le doute refuse : jamais un passage
    sans_source = _importes_sans_source(repo, base)
    for nom in ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE + (NOM_DERIVE,):
        if avant.get(nom) is _ILLISIBLE and nom not in sans_source:
            raise Impossible("ensemble surveillé illisible à la base")
    lu_tip, apres, liaisons_tip = _ensembles_a(repo, tip)
    if lu_tip and apres is None:
        raise Impossible("ensembles surveillés non analysables au sommet")
    if not lu_tip:
        apres = {}
    for nom in ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE:
        if apres is not None and liaisons_tip.get(nom, 0) > liaisons_base.get(nom, 0):
            noms.add(nom)   # une liaison de plus (affectation, alias, `del`…) : prudent, elle refuse même quand elle serait inoffensive
    if NOM_DERIVE in avant and avant[NOM_DERIVE] is not _ILLISIBLE and (apres is None or NOM_DERIVE not in apres or apres[NOM_DERIVE] is _ILLISIBLE):
        noms.add("CHEMINS_ADMIS")
    for nom in ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE:
        if nom not in avant or avant[nom] is _ILLISIBLE:
            continue
        if apres is None or nom not in apres or apres[nom] is _ILLISIBLE:
            noms.add(nom)
        elif nom in ENSEMBLES_DONT_L_AJOUT_DESSERRE and not set(apres[nom]) <= set(avant[nom]):
            noms.add(nom)
        elif nom in ENSEMBLES_DONT_LE_RETRAIT_DESSERRE and not set(avant[nom]) <= set(apres[nom]):
            noms.add(nom)
    return noms


# --- les prédictions de masquage ---------------------------------------------------------------------------------------------------------

def _predictions_a(repo, rev: str) -> dict[str, str]:
    fait = _git(repo, "ls-tree", "-r", "--name-only", rev, "--", DOSSIER_DES_CHANGES)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    resultat = {}
    for chemin in fait.stdout.decode("utf-8", errors="replace").splitlines():
        if chemin.endswith("/" + FICHIER_PREDICTION):
            texte = _afficher(repo, rev, chemin)
            if texte is not None:
                resultat[chemin] = texte
    return resultat


def change_du_chemin(chemin: str) -> str:
    """Le nom du change d'un chemin sous openspec/changes/ : le dossier d'archive perd son préfixe de date ; la règle unique, lue aussi par tools/porte_masquage.py."""
    morceaux = chemin[len(DOSSIER_DES_CHANGES):].split("/")
    nom = morceaux[1] if morceaux[0] == "archive" and len(morceaux) > 2 else morceaux[0]
    return _DATE_ARCHIVE.sub("", nom) if morceaux[0] == "archive" else nom


def _permet_des_cellules_publiees(texte: str) -> bool:
    try:
        return any(v.get("demasquees") != "aucune" for v in json.loads(texte)["vues"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return True   # illisible : le doute desserre


def _predictions_desserrees(repo, base: str, tip: str) -> set[str]:
    noms = set()
    au_sommet = _predictions_a(repo, tip)
    a_la_base = _predictions_a(repo, base)
    for chemin, texte in a_la_base.items():
        change = change_du_chemin(chemin)
        if chemin in au_sommet:
            if au_sommet[chemin] != texte:
                noms.add(f"prediction-masquage:{change}")
        elif not any(autre != chemin and change_du_chemin(autre) == change and ligne == texte for autre, ligne in au_sommet.items() if autre.startswith(DOSSIER_DES_CHANGES + "archive/")):
            noms.add(f"prediction-masquage:{change}")
    for chemin, texte in au_sommet.items():
        if chemin not in a_la_base and not any(change_du_chemin(chemin) == change_du_chemin(c) for c in a_la_base) and _permet_des_cellules_publiees(texte):
            noms.add(f"prediction-masquage:{change_du_chemin(chemin)}")
    return noms


# --- la garde d'écriture de Jira --------------------------------------------------------------------------------------------------------

def _tuple_litteral(texte: str | None, nom: str):
    """La liste des chaînes du tuple littéral `nom` affecté en tête du texte (lue par `ast`), ou None."""
    if texte is None:
        return None
    try:
        for noeud in ast.parse(texte).body:
            if isinstance(noeud, ast.Assign) and len(noeud.targets) == 1 and isinstance(noeud.targets[0], ast.Name) and noeud.targets[0].id == nom:
                valeur = ast.literal_eval(noeud.value)
                if isinstance(valeur, tuple) and all(isinstance(e, str) for e in valeur):
                    return list(valeur)
                return None
    except (SyntaxError, ValueError, TypeError, MemoryError, RecursionError):
        return None
    return None


def _portees_de_tete(texte: str):
    """{symbole : (première ligne, dernière ligne)} des symboles de tête du texte, décorateurs compris ; None quand il ne s'analyse pas."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    portees = {}
    for noeud in arbre.body:
        noms, debut = [], noeud.lineno
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            noms = [noeud.name]
            debut = min([noeud.lineno] + [d.lineno for d in noeud.decorator_list])
        elif isinstance(noeud, ast.Assign):
            cibles = list(noeud.targets)
            while cibles:
                c = cibles.pop()
                if isinstance(c, ast.Name):
                    noms.append(c.id)
                elif isinstance(c, (ast.Tuple, ast.List)):
                    cibles.extend(c.elts)
        elif isinstance(noeud, ast.AnnAssign) and isinstance(noeud.target, ast.Name):
            noms = [noeud.target.id]
        for nom in noms:
            portees[nom] = (debut, noeud.end_lineno or noeud.lineno)
    return portees


def _blocs_du_diff(repo, base: str, tip: str, chemin: str):
    fait = _git(repo, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", base, tip, "--", chemin)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    texte = fait.stdout.decode("utf-8", errors="replace")
    blocs = [(int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1), int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)) for m in _BLOC_DIFF.finditer(texte)]
    return blocs, texte


def _se_touchent(debut: int, longueur: int, portee: tuple[int, int]) -> bool:
    premiere, derniere = portee
    if longueur == 0:
        return premiere <= debut < derniere
    return debut <= derniere and debut + longueur - 1 >= premiere


def _imports_reseau_ajoutes(texte: str, ajoutees: set[int], modules_http) -> list[str] | None:
    """Les modules réseau qu'une ligne ajoutée importe (`import`, `from … import`, `importlib.import_module("m")`, `__import__("m")` à nom littéral) ; None quand le texte ne s'analyse pas."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    trouves = set()

    def retenir(nom: str):
        for m in modules_http:
            if nom == m or nom.startswith(m + "."):
                trouves.add(m)

    for noeud in ast.walk(arbre):
        debut = getattr(noeud, "lineno", None)
        if debut is None:
            continue
        fin = getattr(noeud, "end_lineno", None) or debut
        if not any(debut <= n <= fin for n in ajoutees):
            continue
        if isinstance(noeud, ast.Import):
            for a in noeud.names:
                retenir(a.name)
        elif isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module:
            retenir(noeud.module)
            for a in noeud.names:
                retenir(noeud.module + "." + a.name)
        elif isinstance(noeud, ast.Call):
            f = noeud.func
            nom_appele = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if nom_appele in ("__import__", "import_module") and noeud.args and isinstance(noeud.args[0], ast.Constant) and isinstance(noeud.args[0].value, str):
                retenir(noeud.args[0].value)
    return sorted(trouves)


def _garde_jira_touchee(repo, base: str, tip: str) -> set[str]:
    texte_base = _afficher(repo, base, FICHIER_DES_ENSEMBLES)
    garde = _tuple_litteral(texte_base, "GARDE_JIRA")
    tests_garde = _tuple_litteral(texte_base, "TESTS_GARDE_JIRA")
    modules_http = _tuple_litteral(texte_base, "MODULES_HTTP")
    if garde is None or tests_garde is None or modules_http is None:
        raise Impossible("garde Jira illisible à la base")
    elements: set[str] = set()
    changes = _chemins_changes(repo, base, tip)
    for fichier in sorted({e.split("::", 1)[0] for e in garde}):
        if fichier not in changes:
            continue
        symboles = [e.split("::", 1)[1] for e in garde if e.split("::", 1)[0] == fichier]
        avant, apres = _afficher(repo, base, fichier), _afficher(repo, tip, fichier)
        portees_avant = _portees_de_tete(avant) if avant is not None else None
        portees_apres = _portees_de_tete(apres) if apres is not None else None
        blocs, _ = _blocs_du_diff(repo, base, tip, fichier)
        for symbole in symboles:
            element = f"{fichier}::{symbole}"
            if portees_avant is None or portees_apres is None or symbole not in portees_avant or symbole not in portees_apres:
                elements.add(element)
            elif any(_se_touchent(da, la, portees_avant[symbole]) or _se_touchent(dn, ln, portees_apres[symbole]) for da, la, dn, ln in blocs):
                elements.add(element)
    for chemin in changes:
        if chemin.endswith(".py") and not chemin.startswith("tests/"):
            apres = _afficher(repo, tip, chemin)
            if apres is None:
                continue
            blocs, _ = _blocs_du_diff(repo, base, tip, chemin)
            ajoutees = {n for _, _, dn, ln in blocs for n in range(dn, dn + ln)}
            if not ajoutees:
                continue
            modules = _imports_reseau_ajoutes(apres, ajoutees, modules_http)
            if modules is None:
                elements.add(f"{chemin}::import:?")
            else:
                elements.update(f"{chemin}::import:{m}" for m in modules)
    for chemin in tests_garde:
        if chemin in changes:
            _, texte = _blocs_du_diff(repo, base, tip, chemin)
            lignes = texte.splitlines()
            debut = next((i for i, ligne in enumerate(lignes) if ligne.startswith("@@")), len(lignes))
            if any(ligne.startswith("-") for ligne in lignes[debut:]) or "\ndeleted file mode" in texte or "\nBinary files" in texte:
                elements.add(chemin)
    if FICHIER_DES_ENSEMBLES in changes and _tuple_litteral(texte_base, "GARDE_JIRA") != _tuple_litteral(_afficher(repo, tip, FICHIER_DES_ENSEMBLES), "GARDE_JIRA"):
        elements.add(f"{FICHIER_DES_ENSEMBLES}::GARDE_JIRA")
    return elements


# --- l'ensemble -------------------------------------------------------------------------------------------------------------------------

def desserre(repo, base: str, tip: str) -> dict:
    """{"listes": [...], "garde_jira": [...], "raison": None ou une phrase fixe} : `raison` non nulle quand un calcul est impossible (le doute refuse)."""
    resultat: dict = {"listes": [], "garde_jira": [], "raison": None}
    try:
        listes = {chemin for chemin in LISTES_DE_DONNEES if _liste_desserree(repo, base, tip, chemin)}
        listes |= _ensembles_desserres(repo, base, tip)
        listes |= _predictions_desserrees(repo, base, tip)
        resultat["listes"] = sorted(listes)
        resultat["garde_jira"] = sorted(_garde_jira_touchee(repo, base, tip))
    except Impossible as erreur:
        resultat["raison"] = f"calcul impossible : {erreur}"
    except Exception as erreur:   # jamais d'exception hors de l'outil : le doute refuse
        resultat["raison"] = f"calcul impossible : erreur inattendue ({type(erreur).__name__})"
    return resultat


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="refus_tronc.py", description="Listes desserrées et garde Jira touchée entre une base et un sommet, en lecture seule.")
    sous = parser.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("desserre", help="0 rien, 1 un élément ou un calcul impossible, 2 usage")
    p.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p.add_argument("--base", required=True, help="base de la comparaison")
    p.add_argument("--tip", required=True, help="sommet exact (40 hexadécimaux minuscules)")
    p.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    args = parser.parse_args(argv)
    if _HEX40.fullmatch(args.tip) is None:
        print(PREFIXE + "usage : --tip doit être un sommet exact (40 hexadécimaux minuscules)", file=sys.stderr)
        return 2
    r = desserre(args.repo, args.base, args.tip)
    refuse = bool(r["listes"] or r["garde_jira"] or r["raison"])
    if args.json:
        print(json.dumps({"format": FORMAT, "listes": r["listes"], "garde_jira": r["garde_jira"], "raison": r["raison"]}, ensure_ascii=False))
    else:
        for nom in r["listes"]:
            print(PREFIXE + f"liste desserrée : {nom}")
        for nom in r["garde_jira"]:
            print(PREFIXE + f"garde Jira touchée : {nom}")
        if r["raison"]:
            print(PREFIXE + r["raison"])
    return 1 if refuse else 0


if __name__ == "__main__":
    sys.exit(main())
