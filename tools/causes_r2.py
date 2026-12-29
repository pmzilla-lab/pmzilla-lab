#!/usr/bin/env python3
"""Les causes de retour à la route R2 (change test-strategy-trunk-push, design D9 ; R-20261210-136) : le module AUTONOME extrait de tools/finish_checks.py, la source unique de la règle de chemin de la route R2 et des causes de retour.

    causes_de_retour(repo, bases, tip, chemins) -> [« renvoi au train R2 : <cause> », ...]      chemin_r2, chemin_atelier      GARDE_ROUTES, PREFIXE_RETOUR

Bibliothèque standard seulement, tous les imports en tête, aucun autre module du dépôt : la copie figée du tronc direct (tools/outils_figes/liste.txt, ligne C) lance tools/route_r2.py sous `python3 -I` avec ce
seul module à côté, sans tools/finish_checks.py. tools/finish_checks.py l'importe et n'en garde aucune copie ; les gardes de tools/finish_checks.py lisent les ensembles de ce fichier (FICHIERS_R2, GARDE_ROUTES) comme
des fichiers, par `ast`, sans l'importer ni l'exécuter. L'ensemble réservé CHEMINS_RESERVES (vide depuis E3) reste dans tools/finish_checks.py et n'entre plus dans la règle de chemin.
Remplace : le code de ces symboles dans tools/finish_checks.py. Retrait : avec le tronc direct.
"""
from __future__ import annotations

import ast
import fnmatch
import json
import os
import posixpath
import re
import subprocess

# Variables de l'environnement qui changent ce que Git lit (dépôt, arbre de travail, index, lecture des chemins) : jamais transmises.
_GIT_RETIREES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_DIR", "GIT_WORK_TREE",
                 "GIT_COMMON_DIR", "GIT_INDEX_FILE")


class LigneNonClassee(Exception):
    """Une ligne de frontmatter que le contrôle ne sait pas classer ; rattrapée par `_causes_frontmatter`, qui en fait une cause avec le chemin (revue d'Argus, N9)."""


class Impossible(Exception):
    """Un calcul impossible (code 4) : le message est la raison, déjà dite en une phrase."""


def _git(repo, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_RETIREES}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    except OSError:
        raise Impossible("git en échec")


def _afficher(repo, rev: str, chemin: str) -> str | None:
    """Le texte du fichier à une révision, ou None quand il n'y est pas. Un `git show` en échec n'est None que si `git ls-tree` confirme l'absence du chemin à cette révision ; sinon c'est un calcul impossible."""
    fait = _git(repo, "show", f"{rev}:{chemin}")
    if fait.returncode == 0:
        return fait.stdout.decode("utf-8", errors="replace")
    absent = _git(repo, "ls-tree", "--name-only", rev, "--", chemin)
    if absent.returncode == 0 and not absent.stdout.strip():
        return None
    raise Impossible("git en échec")


# --- la règle de chemin de la route R2 (change workflow-pruning, design E-D11 ; R-20261204-09) ---------------------------------------------------------------------
# UNE seule règle de chemin, appelée par route_r2, train_de_l_auteur, l'admission du train (champ r2_paths) et la décision de tools/finish_checks.py : aucune copie ailleurs.
PREFIXES_R2_CLAUDE = (".claude/deny/",)   # guard-r2-postures-out, D1 : les skills de postures, la fiche critique et l'ancienne quarantaine ne sont plus de la route R2 par leur nom
FICHIERS_R2_CLAUDE = ()   # vide (D1), gardé tant que ses lecteurs existent (tools/route_r2.py, la copie figée, les tests de source unique)
FICHIERS_R2 = ("tools/journal_lab.py", "tools/roadmap.py")   # guard-r2-postures-out, D1 : les scripts des crochets SessionStart que ni leur nom ni une règle deny Edit ne gardaient ; un retrait est un desserrement. Limite déclarée (revue d'Argus, D-3) : les modules que ces scripts importent au démarrage de la session restent hors route R2 ; le change de retrait des gardes du 22/12 les reprend
CHEMINS_CAUSES_R2 = ("tools/causes_r2", "tools/__pycache__/")   # préfixes de chaîne : tools/causes_r2.py, tools/causes_r2/…, tools/causes_r2*.so ; jamais un voisin (tools/causes_rare.py)
SECTION_CONFIDENTIALITE = "Confidentiality"
PREFIXE_RETOUR = "renvoi au train R2 : "

# La garantie du masquage reste le train de l'auteur (design D1 et D7 ; R-20261128-30 (2) : la garantie ne change pas). Les migrations (`db/migrations/`) en sont sorties (change guard-delegation-migrations-envelope, D11, Q1 de l'auteur du 21/12 08:53) :
# elles passent par la voie sensible de pousser_main.sh (revue d'Argus de l'arbre exact et mesure du masquage ; la liste tools/finish_masking_paths.txt les garde). Lue avec `couvert` (de ce module) sur les chemins CHANGÉS de la branche, jamais par la liste de masquage : retirer le seuil de cette liste n'en sort pas le chemin. Un élément RETIRÉ est un desserrement.
# Remplace : rien (ces chemins étaient le train de l'auteur comme chemins de masquage ; ils le restent hors de la porte du masquage). Retrait : sur la décision de l'auteur seule ; pour les migrations, déjà retirées (D11 du change guard-delegation-migrations-envelope).
GARANTIE_MASQUAGE = ("tools/mutation_masking_seuil.txt", "tools/mutation_masking.py", "tests/oracle_masquage/",
                      "tools/porte_masquage.py", "tools/porte_masquage_messages.py", "tests/porte_masquage/")   # reduire-gestes-auteur, D1 : la porte du masquage décide d'une branche de masquage, elle protège les données réelles (R-41 Q3) ; lue par chemin, un déplacement sous l'oracle reste un train de l'auteur


def couvert(chemin: str, motifs: list[str]) -> bool:
    """Un chemin est couvert par un motif : préfixe quand le motif finit par « / », sinon joker de type Git (« * » traverse les dossiers)."""
    for motif in motifs:
        if motif.endswith("/"):
            if chemin.startswith(motif):
                return True
        elif fnmatch.fnmatchcase(chemin, motif):
            return True
    return False


def chemin_r2(chemin: str) -> bool:
    """Vrai quand le chemin est de la route R2 par son seul nom (règle unique : voir PREFIXES_R2_CLAUDE) : un fichier CLAUDE.md à toute profondeur (mothra/CLAUDE.md compris, entier), .claude/settings*.json, .claude/deny/,
    un chemin de FICHIERS_R2 ou de CHEMINS_CAUSES_R2. Les autres chemins de .claude/ (les fichiers de postures, la fiche critique compris) sont l'atelier délégué. Pure."""
    if posixpath.basename(chemin) == "CLAUDE.md" or chemin in FICHIERS_R2_CLAUDE or chemin in FICHIERS_R2:
        return True
    if chemin.startswith(CHEMINS_CAUSES_R2):   # revue d'Argus tour 4, H2 : ce qui peut masquer ou remplacer tools/causes_r2.py à l'import (paquet, module d'extension, variantes) et le cache d'octets
        return True
    if chemin.startswith(".claude/"):
        return chemin.startswith(PREFIXES_R2_CLAUDE) or re.fullmatch(r"\.claude/settings[^/]*\.json", chemin) is not None
    return False


def _section(texte: str, titre: str):
    """Les lignes de la section de ce titre (niveau quelconque, jusqu'au titre suivant de niveau égal ou supérieur), ou None quand le titre est absent."""
    lignes, debut, niveau = texte.splitlines(), None, 0
    for i, ligne in enumerate(lignes):
        if debut is None:
            m = re.fullmatch(r"(#{1,6})\s+" + re.escape(titre) + r"\s*", ligne)
            if m:
                debut, niveau = i, len(m.group(1))
        else:
            m = re.match(r"(#{1,6})\s", ligne)
            if m and len(m.group(1)) <= niveau:
                return lignes[debut + 1:i]
    return None if debut is None else lignes[debut + 1:]



def chemin_atelier(chemin: str) -> bool:
    """Vrai pour un chemin de l'atelier délégué : sous .claude/ et hors route R2. Pure."""
    return chemin.startswith(".claude/") and not chemin_r2(chemin)



def _regles_deny(repo, rev: str) -> set[str]:
    """L'ensemble assemblé des règles deny à une révision : les lignes de .claude/deny/<nn>-<sujet>.txt, comparées en ensemble (une règle déplacée d'un fichier à l'autre n'est pas retirée). Git en échec : calcul impossible."""
    fait = _git(repo, "ls-tree", "-r", "--name-only", rev, "--", ".claude/deny/")
    if fait.returncode != 0:
        raise Impossible("git en échec")
    regles = set()
    for nom in fait.stdout.decode("utf-8", errors="replace").splitlines():
        if re.fullmatch(r"\.claude/deny/\d{2}-[a-z0-9-]+\.txt", nom):
            texte = _afficher(repo, rev, nom)
            regles.update(ligne for ligne in (texte or "").splitlines() if ligne.strip())
    return regles


def _reglages(repo, rev: str, chemin: str) -> dict:
    texte = _afficher(repo, rev, chemin)
    if texte is None:
        return {}
    try:
        valeur = json.loads(texte)
    except ValueError:
        raise Impossible(f"{chemin} illisible")
    if not isinstance(valeur, dict):
        raise Impossible(f"{chemin} illisible")
    return valeur


def _litteral_deny(regle: str) -> tuple[str, str] | None:
    """(genre, texte littéral) d'une règle deny Bash ou Read : le plus long morceau sans joker d'une commande, le chemin avant son premier joker ; None quand le littéral est trop court pour nommer quelque chose (moins de 5 caractères)."""
    m = re.fullmatch(r"(Bash|Read)\((.*)\)", regle.strip())
    if m is None:
        return None
    if m.group(1) == "Bash":
        litteral = max((morceau.strip() for morceau in m.group(2).replace(":*", "*").split("*")), key=len, default="")
    else:
        litteral = re.sub(r"^(//|~/|\./|/)", "", m.group(2)).split("*", 1)[0].strip()
    return (m.group(1), litteral) if len(litteral) >= 5 else None


CHAMPS_FRONTMATTER = ("allowed-tools", "hooks", "permissionMode", "mcpServers")
RACINES_FRONTMATTER = (".claude/agents/", ".claude/skills/", ".claude/commands/")


def _frontmatter(texte: str | None) -> dict[str, str]:
    """Les champs lus du frontmatter (le bloc entre les deux premières lignes « --- ») : pour chaque champ surveillé, son bloc de texte brut (la ligne et ses lignes indentées). Vide quand le texte est absent ou sans bloc ;
    un bloc qui s'ouvre sans se fermer ne peut pas être lu : Impossible (une cause qui ne se calcule pas est une cause) ; de même une ligne d'en-tête que le contrôle ne sait pas classer (clé échappée, style flux, texte sans clé) : LigneNonClassee, une cause avec le chemin (revue d'Argus, N6 et N9)."""
    if texte is None:
        return {}
    lignes = texte.splitlines()
    if not lignes or lignes[0].strip() != "---":
        return {}
    try:
        fin = next(i for i in range(1, len(lignes)) if lignes[i].strip() == "---")
    except StopIteration:
        raise Impossible("frontmatter illisible")
    champs: dict[str, str] = {}
    courant = None
    for ligne in lignes[1:fin]:
        if not ligne.strip() or ligne[0].isspace() or ligne.lstrip().startswith("#") or re.match(r"-(\s|$)", ligne):
            m = None   # ligne vide, commentaire, suite indentée ou élément de liste : classée
        elif not re.match(r"""(["']?)([A-Za-z][\w-]*)\1\s*:""", ligne):
            raise LigneNonClassee()   # clé échappée, style flux, texte sans clé : une cause (revue d'Argus, N6)
        m = re.match(r"""(["']?)([A-Za-z][\w-]*)\1\s*:""", ligne)   # clé nue, entre guillemets doubles ou simples (revue d'Argus, B1)
        if m and not ligne[0].isspace():
            courant = m.group(2)
            if courant in CHAMPS_FRONTMATTER:
                champs[courant] = ligne
        elif courant in CHAMPS_FRONTMATTER and courant in champs:
            champs[courant] += "\n" + ligne
    return champs


def _causes_frontmatter(repo, bases: list[str], tip: str, chemins: list[str]) -> set[str]:
    """guard-r2-postures-out, D9 : « champ de frontmatter <champ> : <chemin> » pour un champ surveillé présent à la fin et absent ou différent au début, pour chaque fichier de .claude/agents|skills|commands/ changé.
    Un champ retiré n'est pas une cause ; le champ tools n'est pas lu."""
    causes: set[str] = set()
    for chemin in sorted(c for c in chemins if c.startswith(RACINES_FRONTMATTER) and c.endswith(".md")):
        try:
            fin = _frontmatter(_afficher(repo, tip, chemin))
            for base in bases:
                debut = _frontmatter(_afficher(repo, base, chemin))
                for champ, valeur in fin.items():
                    if debut.get(champ) != valeur:
                        causes.add(f"champ de frontmatter {champ} : {chemin}")
        except LigneNonClassee:   # une seule cause par fichier ; les autres fichiers sont calculés (D9)
            causes.add(f"ligne de frontmatter non classée : {chemin}")
    return causes


def causes_de_retour(repo, bases: list[str], tip: str, chemins: list[str]) -> list[str]:
    """Les causes de retour à la route R2 d'une branche, de chaque base au sommet (design E-D11 (3) et (4) ; R-20261204-09), chacune « renvoi au train R2 : <cause> », triées et sans doublon : une règle deny retirée de
    l'ensemble assemblé, une entrée ajoutée à permissions.allow, une autre clé de réglage ajoutée, retirée ou changée, un crochet ajouté, changé ou retiré, une ligne de la section Confidentiality du CLAUDE.md racine retirée
    (le titre absent compte comme la section entière retirée), une ligne ajoutée sous .claude/commands/ ou .claude/skills/ qui nomme la commande d'une règle Bash ou le chemin d'une règle Read de l'ensemble assemblé à la
    base (les règles deny sont la seule liste des commandes que l'auteur seul lance et des chemins fermés : aucune seconde liste). Une cause qui ne peut pas être calculée est une cause (« calcul impossible : <détail> »). Lit le
    dépôt, n'écrit rien, jamais sous .claude/. Ne lit que ce que la différence touche : une différence sans ces fichiers n'en a aucune cause."""
    causes = set()
    try:
        if any(c.startswith(".claude/deny/") for c in chemins):
            fin = _regles_deny(repo, tip)
            for base in bases:
                for regle in sorted(_regles_deny(repo, base) - fin):
                    causes.add(f"règle deny retirée : {regle}")
        for chemin in (".claude/settings.base.json", ".claude/settings.json"):
            if chemin not in chemins:
                continue
            fin = _reglages(repo, tip, chemin)
            for base in bases:
                debut = _reglages(repo, base, chemin)
                permissions_debut, permissions_fin = debut.get("permissions") or {}, fin.get("permissions") or {}
                if not isinstance(permissions_debut, dict) or not isinstance(permissions_fin, dict):
                    causes.add("clé du réglage changée : permissions")
                    continue
                autorisees = permissions_debut.get("allow") or []
                for entree in permissions_fin.get("allow") or []:
                    if entree not in autorisees:
                        causes.add(f"permissions.allow étendu : {entree}")
                for cle in sorted(set(permissions_debut) | set(permissions_fin)):
                    if cle not in ("allow", "deny") and permissions_debut.get(cle) != permissions_fin.get(cle):
                        causes.add(f"clé du réglage changée : permissions.{cle}")
                crochets_debut, crochets_fin = debut.get("hooks") or {}, fin.get("hooks") or {}
                if not isinstance(crochets_debut, dict) or not isinstance(crochets_fin, dict):
                    causes.add("crochet changé ou retiré : hooks")
                else:
                    for evenement in sorted(set(crochets_debut) | set(crochets_fin)):
                        if crochets_debut.get(evenement) != crochets_fin.get(evenement):
                            causes.add(f"crochet changé ou retiré : {evenement}")
                for cle in sorted((set(debut) | set(fin)) - {"permissions", "hooks"}):
                    if debut.get(cle) != fin.get(cle):
                        causes.add(f"clé du réglage changée : {cle}")
        if "CLAUDE.md" in chemins:
            texte_fin = _afficher(repo, tip, "CLAUDE.md")
            section_fin = None if texte_fin is None else _section(texte_fin, SECTION_CONFIDENTIALITE)
            if section_fin is None:
                causes.add("section Confidentiality de CLAUDE.md absente")
            else:
                for base in bases:
                    texte_debut = _afficher(repo, base, "CLAUDE.md")
                    section_debut = None if texte_debut is None else _section(texte_debut, SECTION_CONFIDENTIALITE)
                    if section_debut and any(ligne.strip() and ligne not in section_fin for ligne in section_debut):
                        causes.add("section Confidentiality de CLAUDE.md : ligne retirée")
        if any(c.startswith((".claude/commands/", ".claude/skills/")) and chemin_atelier(c) for c in chemins):   # seuls les fichiers délégués
            for base in bases:
                litteraux = [(regle, lit) for regle in sorted(_regles_deny(repo, base)) if (lit := _litteral_deny(regle)) is not None]
                diff = _git(repo, "diff", "-U0", "--no-color", "--no-renames", base, tip, "--", ".claude/commands", ".claude/skills")
                if diff.returncode != 0:
                    raise Impossible("git en échec")
                fichier = ""
                for ligne in diff.stdout.decode("utf-8", errors="replace").splitlines():
                    if ligne.startswith("+++ "):
                        fichier = ligne[4:].removeprefix("b/")
                    elif ligne.startswith("+") and fichier and chemin_atelier(fichier):
                        for regle, (_genre, litteral) in litteraux:
                            if litteral in ligne:
                                causes.add(f"commande ou chemin refusé nommé dans {fichier} : {regle}")
        causes.update(_causes_frontmatter(repo, bases, tip, chemins))
    except Impossible as e:
        causes.add(f"calcul impossible : {e}")
    except Exception as e:   # le doute est une cause : jamais d'exception hors de la fonction
        causes.add(f"calcul impossible : erreur inattendue ({type(e).__name__})")
    return [PREFIXE_RETOUR + c for c in sorted(causes)]


# reduire-gestes-auteur, D10 (R-20261205-41 Q1, sur le modèle de GARDE_JIRA) : les symboles de tête de ce module qui décident de la route R2, du masquage et des revues. Un tuple littéral lu par `ast` ;
# un diff qui change le texte d'un de ces symboles, ou le tuple, est la raison « garde des routes (R2, masquage) » : le train de l'auteur, sans revue. Remplace : rien. Retrait : sur la décision de l'auteur seule.
GARDE_ROUTES = (
    "tools/causes_r2.py::chemin_r2",
    "tools/finish_checks.py::route_r2",
    "tools/causes_r2.py::causes_de_retour",
    "tools/causes_r2.py::PREFIXES_R2_CLAUDE",
    "tools/causes_r2.py::FICHIERS_R2_CLAUDE",
    "tools/causes_r2.py::FICHIERS_R2",
    "tools/finish_checks.py::controle_6",
    "tools/finish_checks.py::raisons_train_de_l_auteur",
    "tools/finish_checks.py::train_de_l_auteur",
    "tools/causes_r2.py::GARANTIE_MASQUAGE",
    "tools/causes_r2.py::liaisons_etrangeres",
    "tools/finish_checks.py::GARDE_JIRA",
    "tools/finish_checks.py::GARDES_REVUE_OPUS",
    "tools/causes_r2.py::GARDE_ROUTES",
    "tools/clearance_masquage.py::masking_paths",
    "tools/finish_checks.py::masking_touched",
    "tools/finish_checks.py::masking_content",
    "tools/clearance_masquage.py::masking_clearance",
)

# Les noms que tools/finish_checks.py reçoit de ce module (revue d'Argus tour 3, G1 et G2 ; arbitrage du 10/12) : tout symbole de tête public, plus les deux aides privées que le module des contrôles importe.
AIDES_IMPORTEES = ("_regles_deny", "_reglages")


def noms_partages() -> set[str]:
    """Les noms de tête de ce module que les gardes surveillent dans les autres fichiers : fonctions, classes et affectations publiques de ce fichier (lu par `ast`), et AIDES_IMPORTEES."""
    from_file = os.fspath(__file__)
    with open(from_file, "rb") as f:
        arbre = ast.parse(f.read())
    noms = set(AIDES_IMPORTEES)
    for noeud in arbre.body:
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            noms.add(noeud.name)
        elif isinstance(noeud, ast.Assign):
            noms.update(c.id for c in noeud.targets if isinstance(c, ast.Name))
        elif isinstance(noeud, ast.AnnAssign) and isinstance(noeud.target, ast.Name):
            noms.add(noeud.target.id)
    return {n for n in noms if not n.startswith("_") or n in AIDES_IMPORTEES}


def liaisons_etrangeres(texte: str, noms) -> set[str]:
    """Les noms de `noms` que le texte d'un module lie autrement que par un import nommé, sans alias, depuis causes_r2 : affectation, redéfinition, `del`, `global`, import renommé, `except … as`, `match`, et tout
    import étoile (qui peut tout lier : tous les noms), et toute cible d'attribut dont l'attribut porte le nom (objet.nom = …, del objet.nom, for objet.nom in …), quel que soit l'objet. Un texte qui ne s'analyse pas : tous les noms (le doute). Une liaison locale d'une fonction compte aussi : la garde préfère un faux refus à un nom affaibli."""
    noms = set(noms)
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return noms
    admis = {id(a) for n in arbre.body if isinstance(n, ast.ImportFrom) and n.module == "causes_r2" and n.level == 0 for a in n.names if a.asname is None and a.name != "*"}
    liees: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Name) and isinstance(noeud.ctx, (ast.Store, ast.Del)):
            liees.add(noeud.id)
        elif isinstance(noeud, ast.Attribute) and isinstance(noeud.ctx, (ast.Store, ast.Del)):   # revue d'Argus tour 4, H1 : _c.GARANTIE_MASQUAGE = () après « import causes_r2 as _c », quel que soit l'objet
            liees.add(noeud.attr)
        elif isinstance(noeud, (ast.Global, ast.Nonlocal)):
            liees.update(noeud.names)
        elif isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            liees.add(noeud.name)
        elif isinstance(noeud, ast.alias):
            if id(noeud) in admis:
                continue
            if noeud.name == "*":
                return noms
            liees.add((noeud.asname or noeud.name).split(".")[0])
        elif isinstance(noeud, ast.ExceptHandler) and noeud.name:
            liees.add(noeud.name)
        elif isinstance(noeud, (ast.MatchAs, ast.MatchStar)) and noeud.name:
            liees.add(noeud.name)
        elif isinstance(noeud, ast.MatchMapping) and noeud.rest:
            liees.add(noeud.rest)
    return liees & noms
