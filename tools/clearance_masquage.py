#!/usr/bin/env python3
"""PMZilla Lab : la plage de masquage et la clearance du masquage, module autonome de la copie figée de l'enveloppe de la poussée (change test-strategy-protected-merge, design D5 ; arbitrage d'Ulysse du 10/12 : jamais finish_checks.py depuis la copie figée).

    python3 -I clearance_masquage.py masking-range <base>...<sommet> [--repo <dépôt>] [--json]
    python3 -I clearance_masquage.py clearance --branch <nom> --tip <sommet> [--json]

Exemple :

    python3 -I tools/clearance_masquage.py masking-range origin/main.''..HEAD --json

masking-range : les chemins de la plage (depuis la base commune) que la liste de masquage du DÉPÔT couvre : la réponse du classeur tools/voie_protegee.py (`chemins_masquage`, change test-strategy-switchover-follow-up, design D3), qui lit
la liste dans le dépôt, à origin/main, à main local ET au sommet (union : un sommet qui retire un motif de sa propre liste reste couvert par celle de main) ; ce module ne lit plus la liste pour la plage, jamais un fichier posé à côté de lui. Code 0 aucun chemin, 1 au moins un (avec --json : `{"format": 1, "paths": [triés]}`), 2 plage mal formée, 4 liste de masquage
absente partout ou sans entrée, ou Git illisible. Lecture par chemin seulement : tout chemin changé que la liste couvre compte, un fichier déplacé au contenu inchangé aussi (plus strict que le calcul de contenu de finish_checks.py).
clearance : les lignes du registre des décisions d'une branche de masquage (`masking_clearance`, fonction pure sur les lignes lues par registre.lignes_registre) : 0 admise, 1 non admise, 2 usage, 4 registre absent ou illisible.

Autonome : bibliothèque standard, registre.py (qui importe lab_paths.py) et voie_protegee.py, tous déjà dans la copie figée, tous les imports en tête, aucun import de finish_checks.py. Appelant restant de la plage du masquage : la copie figée de
l'enveloppe pousser_main.sh, qui lance ce module seul, sous python -I ; `tools/finish_checks.py` importe encore `masking_paths`, `masking_rows` et `masking_clearance` (le sous-commande `clearance` n'a plus d'autre appelant que lui).
Remplace : les fonctions de tools/finish_checks.py nommées ci-dessus. Retrait : avec tools/finish_checks.py, par le change test-strategy-old-finish-removal, qui retire aussi le sous-commande `clearance` ; la plage du masquage reste tant que l'enveloppe pousser_main.sh l'appelle.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
import os
from pathlib import Path

sys.dont_write_bytecode = True   # lecture seule : l'import du module voisin n'écrit aucun fichier .pyc
sys.path.insert(0, str(Path(__file__).resolve().parent))   # sous python -I le dossier du script n'est pas dans sys.path
import registre  # noqa: E402
import voie_protegee  # noqa: E402   le classeur unique, déjà dans la copie figée : la plage du masquage est sa réponse (change test-strategy-switchover-follow-up, design D3)

PREFIXE = "clearance_masquage : "
FORMAT = 1
ORIGINE = "refs/remotes/origin/main"
LISTE_MASQUAGE = voie_protegee.LISTE_MASQUAGE   # le nom de la liste est celui du classeur ; lue dans le dépôt, jamais à côté du module (seul `masking_paths`, pour tools/finish_checks.py, la lit encore)


class Impossible(Exception):
    """Un calcul impossible (code 4) : le message est la raison, déjà dite en une phrase."""


def couvert(chemin: str, motifs: list[str]) -> bool:
    """Un chemin est couvert par un motif : préfixe quand le motif finit par « / », sinon joker de type Git (« * » traverse les dossiers)."""
    for motif in motifs:
        if motif.endswith("/"):
            if chemin.startswith(motif):
                return True
        elif fnmatch.fnmatchcase(chemin, motif):
            return True
    return False


def motifs_proteges(texte: str) -> list[str]:
    """Les motifs de tools/finish_protected.txt, finish_e2e_paths.txt et finish_db_paths.txt (même format) : un par ligne, « # » commence un
    commentaire, lignes vides ignorées."""
    motifs = []
    for ligne in texte.splitlines():
        ligne = ligne.split("#", 1)[0].strip()
        if ligne:
            motifs.append(ligne)
    return motifs


_GIT_RETIREES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_DIR", "GIT_WORK_TREE",
                 "GIT_COMMON_DIR", "GIT_INDEX_FILE")


def _env() -> dict:
    env = dict(os.environ)
    for nom in _GIT_RETIREES:
        env.pop(nom, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def _git(repo, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=_env())
    except OSError:
        raise Impossible("git en échec")


def _sortie(repo, *args: str) -> str:
    """La sortie de la commande Git, sans le saut de ligne final ; un échec de Git est un calcul impossible."""
    fait = _git(repo, *args)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    return fait.stdout.decode("utf-8", errors="replace").strip()


def _commit(repo, rev: str) -> str | None:
    fait = _git(repo, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}")
    return fait.stdout.decode().strip() if fait.returncode == 0 else None


def _arbre(repo, rev: str) -> str | None:
    fait = _git(repo, "rev-parse", "--verify", "-q", f"{rev}^{{tree}}")
    return fait.stdout.decode().strip() if fait.returncode == 0 else None


def _afficher(repo, rev: str, chemin: str) -> str | None:
    """Le texte du fichier à une révision, ou None quand il n'y est pas. Un `git show` en échec n'est None que si `git ls-tree` confirme l'absence du chemin à cette révision ; sinon (objet illisible,
    révision inconnue) c'est un calcul impossible : l'échec de Git refuse, il ne vaut jamais « rien à perdre » (trains-sans-auteur, réserve R2 de la contre-relecture)."""
    fait = _git(repo, "show", f"{rev}:{chemin}")
    if fait.returncode == 0:
        return fait.stdout.decode("utf-8", errors="replace")
    absent = _git(repo, "ls-tree", "--name-only", rev, "--", chemin)
    if absent.returncode == 0 and not absent.stdout.strip():
        return None
    raise Impossible("git en échec")


def _chemins_changes(repo, de: str, vers: str, specs: list[str] | None = None) -> list[str]:
    commande = ["diff", "--name-only", "--no-renames", "-z", de, vers]
    if specs is not None:
        commande += ["--", *specs]
    fait = _git(repo, *commande)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    return [p.decode("utf-8", errors="replace") for p in fait.stdout.split(b"\0") if p]



def _depot_lisible(repo) -> None:
    if _git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise Impossible("git en échec")


def _base_commune(repo, origine: str, sommet: str) -> str:
    fait = _git(repo, "merge-base", origine, sommet)
    if fait.returncode != 0 or not fait.stdout.strip():
        raise Impossible("base commune introuvable")
    return fait.stdout.decode().strip()


def _chemins_union(repo, bases: list[str], vers: str, specs: list[str] | None = None) -> list[str]:
    """L'union (dans l'ordre) des chemins changés entre chaque base et `vers`."""
    return _union(*(_chemins_changes(repo, base, vers, specs) for base in bases))


def _union(*listes) -> list[str]:
    vus, resultat = set(), []
    for liste in listes:
        for entree in liste:
            if entree not in vus:
                vus.add(entree)
                resultat.append(entree)
    return resultat


def _liste_union(repo, revs, chemin: str, analyse) -> tuple[list[str], bool]:
    """L'union des entrées d'une liste lues à chaque révision, et si elle a pu être lue quelque part."""
    entrees, lue = [], False
    for rev in revs:
        texte = _afficher(repo, rev, chemin)
        if texte is None:
            continue
        lue = True
        entrees.append(analyse(texte))
    return _union(*entrees), lue


def masking_paths(repo, tip: str = "HEAD") -> list[str]:
    """Les entrées de tools/finish_masking_paths.txt (la garde du passage automatique, D2) : union des lectures à origin/main, à main local et à `tip`, comme les autres
    listes ; absente partout ou sans aucune entrée : Impossible (jamais une liste vide, qui ne garderait aucun masquage)."""
    revs = _union(*([r] for r in (ORIGINE, "refs/heads/main", tip) if _commit(repo, r) is not None))
    motifs, lue = _liste_union(repo, revs, LISTE_MASQUAGE, motifs_proteges)
    if not lue or not motifs:
        raise Impossible("liste des chemins de masquage absente ou illisible")
    return motifs



_NON_DELIMITEUR = r"[^\s`,;().]"   # un nom ou un sommet est un mot entier : le début ou la fin de la cellule, un blanc, une apostrophe inverse, une virgule, un point-virgule, une parenthèse ou un point
_IDENTIFIANT_DE_LIGNE = re.compile(r"(?<![\w-])R-\d{8}-\d+(?!\d)")   # R-AAAAMMJJ-n… : un ou plusieurs chiffres, en mot entier (R-…-10 n'est jamais lu dans R-…-107)


def masking_rows(texte: str) -> list[list[str]]:
    """Les lignes `| R-…` du registre des décisions, une liste de cellules (blancs retirés) chacune ; le nombre de cellules n'est pas jugé ici (change finish-train-bounded-wait, D9)."""
    lignes = []
    for ligne in texte.splitlines():
        if not ligne.startswith("| R-"):
            continue
        interieur = ligne.strip()
        interieur = interieur[1:-1] if interieur.endswith("|") else interieur[1:]
        lignes.append([cellule.strip() for cellule in interieur.split("|")])
    return lignes


def _mot_entier(cellule: str, mot: str) -> bool:
    return re.search(rf"(?<!{_NON_DELIMITEUR}){re.escape(mot)}(?!{_NON_DELIMITEUR})", cellule) is not None


def masking_clearance(rows, branch: str, tip: str) -> dict:
    """La garde des lignes du registre pour une branche de masquage (change finish-train-bounded-wait, D9 ; R-20261126-18), fonction pure : lignes données, rien de lu.

    Une ligne compte quand elle a exactement cinq cellules (identifiant, date, règle, source, statut) et que son statut ne commence pas par `remplacée`. Revue : la cellule de règle
    porte `masquage : revue Opus complète`, `bon pour le train`, le nom de la branche et les douze premiers caractères du sommet. Mesure : `masquage : mesure lue`, le nom et les
    douze caractères ; ou `masquage : exception écrite`, le nom et l'identifiant d'une AUTRE ligne du registre. Une ligne peut porter la revue et la mesure. Rend l'enregistrement du
    JSON (format 1) ; aucun texte du registre n'y entre, seulement des identifiants."""
    sha12 = tip[:12]
    cinq = [r for r in rows if len(r) == 5 and r[0].startswith("R-")]
    identifiants = {r[0] for r in cinq}
    revue, mesure = None, None
    for identifiant, _date, regle, _source, statut in cinq:
        if statut.lstrip().startswith("remplacée") or not _mot_entier(regle, branch):
            continue
        if revue is None and "masquage : revue Opus complète" in regle and "bon pour le train" in regle and _mot_entier(regle, sha12):
            revue = identifiant
        if mesure is None:
            if "masquage : mesure lue" in regle and _mot_entier(regle, sha12):
                mesure = {"kind": "lue", "row": identifiant}
            elif "masquage : exception écrite" in regle:
                citees = [c for c in _IDENTIFIANT_DE_LIGNE.findall(regle) if c != identifiant and c in identifiants]
                if citees:
                    mesure = {"kind": "exception", "row": identifiant, "cites": citees[0]}
    raisons = []
    if revue is None:
        raisons.append(f"revue Opus complète absente du registre pour le sommet {sha12}")
    if mesure is None:
        raisons.append("mesure lue ou exception écrite absente du registre")
    return {"format": FORMAT, "branch": branch, "tip": tip, "cleared": not raisons, "review": revue, "measure": mesure, "reasons": raisons}



def lignes_du_registre(env=None) -> list[list[str]]:
    """Les lignes du registre des décisions, par l'unique lecteur `registre.lignes_registre` (registre.md puis registre-archive.md). Registre.md absent ou illisible : OSError ou UnicodeError."""
    return registre.lignes_registre(env)


def masking_range(repo, plage: str, en_json: bool) -> int:
    """« masking-range <base>...<sommet> » : les chemins de la plage, depuis la base commune, que couvre la liste de masquage du dépôt : la réponse du classeur tools/voie_protegee.py (`chemins_masquage`, union des lectures à origin/main, à main local et au sommet). Lecture seule.
    0 aucun, 1 au moins un, 2 plage mal formée, 4 liste de masquage ou Git illisible. Rien n'est imprimé sur la sortie standard hors code 0 ou 1."""
    base, trois_points, sommet = plage.partition("...")
    if not trois_points or not base or not sommet or "..." in sommet or base.startswith("-") or sommet.startswith("-") or any(c.isspace() for c in plage):
        print(PREFIXE + "usage : masking-range <base>...<sommet>", file=sys.stderr)
        return 2
    chemins, raison = voie_protegee.chemins_masquage(repo, base, sommet)   # le classeur unique : même réponse que son champ « masquage »
    if chemins is None:
        print(PREFIXE + f"calcul impossible ({raison})", file=sys.stderr)
        return 4
    if en_json:
        print(json.dumps({"format": FORMAT, "paths": chemins}, ensure_ascii=False))
    else:
        for chemin in chemins:
            print(chemin)
    return 1 if chemins else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clearance_masquage.py", description="Plage de masquage et clearance du masquage, en lecture seule.")
    sous = parser.add_subparsers(dest="commande", required=True)
    p_masquage = sous.add_parser("masking-range", help="chemins de masquage d'une plage <base>...<sommet> : 0 aucun, 1 il y en a, 2 usage, 4 liste illisible")
    p_masquage.add_argument("plage", help="<base>...<sommet>")
    p_masquage.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p_masquage.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    p_clearance = sous.add_parser("clearance", help="lignes du registre des décisions d'une branche de masquage : 0 admise, 1 non, 2 usage, 4 registre illisible")
    p_clearance.add_argument("--branch", required=True, help="nom de la branche")
    p_clearance.add_argument("--tip", required=True, help="sommet exact de la branche")
    p_clearance.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    args = parser.parse_args(argv)   # une erreur d'usage sort avec le code 2
    if args.commande == "masking-range":
        return masking_range(args.repo, args.plage, args.json)
    if re.fullmatch(r"[0-9a-f]{12,40}", args.tip) is None:   # un sommet vide ou court ferait compter toute ligne qui nomme la branche
        print(PREFIXE + "usage : --tip doit être un sommet exact (12 à 40 hexadécimaux minuscules)", file=sys.stderr)
        return 2
    try:
        lignes = lignes_du_registre()
    except Exception:   # registre absent, illisible, ou dossier du lab introuvable : le doute refuse
        print(PREFIXE + "calcul impossible (registre des décisions absent ou illisible)", file=sys.stderr)
        return 4
    resultat = masking_clearance(lignes, args.branch, args.tip)
    if args.json:
        print(json.dumps(resultat, ensure_ascii=False))
    elif resultat["cleared"]:
        print(PREFIXE + f"masquage admis : revue {resultat['review']}, mesure {resultat['measure']['row']}")
    else:
        for raison in resultat["reasons"]:
            print(PREFIXE + f"masquage sans lignes au registre : {raison}")
    return 0 if resultat["cleared"] else 1


if __name__ == "__main__":
    sys.exit(main())
