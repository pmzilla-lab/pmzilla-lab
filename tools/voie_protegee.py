#!/usr/bin/env python3
"""La voie protégée : quels chemins d'une différence ne passent pas par le tronc direct (change test-strategy-trunk-push, design D4 ; R-20261210-76, -77).

    voie_protegee(repo, base, tip) -> (chemins, None) | (None, raison)
    chemins_masquage(repo, base, tip) -> (chemins du masquage seul, None) | (None, raison)
    chemins_couverts(repo, chemins, tip=None) -> (parmi les chemins donnés, ceux que classe la voie, None) | (None, raison)
    python3 -I tools/voie_protegee.py <base>...<tip> --json      le dépôt est le dossier courant
    python3 -I tools/voie_protegee.py <base>...<tip> --json --listes-depuis <dépôt du produit>      forme atelier (design D4, D7)

Exemple (le point de la plage est écrit avec une paire de guillemets vides, que le shell retire : trois points consécutifs sont un marqueur de gabarit pour le manuel) :

    python3 -I tools/voie_protegee.py origin/main.''..HEAD --json

La forme atelier calcule la différence dans le dépôt courant (l'atelier) mais lit les deux listes dans le dépôt du produit, à origin/main et au main local seulement (jamais dans l'atelier, jamais sur une
branche, pas de sommet) : l'union des deux lectures. Un dépôt du produit sans Git, une liste illisible aux deux lectures : code 4.

La sortie JSON est {"format": 1, "chemins": [...], "masquage": [...], "raison": null} (masquage : les chemins de la liste de masquage seule, triés, null quand le calcul est impossible) ; codes de sortie : 0 aucun chemin dans la voie, 1 au moins un, 2 usage, 4 calcul impossible (la raison est non vide,
les chemins sont null : jamais une liste vide qui ressemblerait à « hors voie »).

La voie est l'union de deux listes : l'ensemble du masquage (tools/finish_masking_paths.txt) et la liste neuve tools/voie_protegee_paths.txt, qui porte seule le reste (projet interdit, base réelle,
ancienne classe `sensible` de tools/finish_protected.txt, ancienne garde Jira de tools/finish_checks.py, outillage de la poussée : change test-strategy-simple-push, design D1 ; R-20261216-14). Ces deux
dernières sources ne sont plus lues. Chaque liste est lue aux trois lectures (origin/main, main local, le sommet) : un chemin classé à l'une d'elles est classé. La différence se calcule sans détection de
renommage (les deux chemins comptent) ; une suppression compte. Échec fermé : une liste absente aux trois lectures, une révision inconnue : code 4.

Bibliothèque standard seulement : l'enveloppe figée du tronc le lance depuis sa copie, sous `python3 -I`, sans aucun autre module du dépôt.
Remplace : rien (outil neuf). Retrait : avec le tronc direct.
"""
from __future__ import annotations

import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path

FORMAT = 1
ORIGINE = "refs/remotes/origin/main"
LOCAL = "refs/heads/main"
OPTION_LISTES = "--listes-depuis"
LISTE_MASQUAGE = "tools/finish_masking_paths.txt"
LISTE_PROTEGEE = "tools/finish_protected.txt"
LISTE_NEUVE = "tools/voie_protegee_paths.txt"
_GIT_RETIREES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


class Impossible(Exception):
    """Un calcul impossible (code 4) : le message est la raison, en une phrase."""


def _git(repo, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_RETIREES}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    except OSError:
        raise Impossible("git en échec")


def _commit(repo, rev: str) -> str | None:
    if not rev or rev.startswith("-"):
        return None
    fait = _git(repo, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}")
    return fait.stdout.decode().strip() if fait.returncode == 0 else None


def _afficher(repo, rev: str, chemin: str) -> str | None:
    """Le texte du fichier à une révision, ou None quand il n'y est pas ; un échec de git sans absence confirmée est un calcul impossible."""
    fait = _git(repo, "show", f"{rev}:{chemin}")   # rev vide : l'index
    if fait.returncode == 0:
        return fait.stdout.decode("utf-8", errors="replace")
    absent = _git(repo, "ls-files", "--cached", "--", chemin) if not rev else _git(repo, "ls-tree", "--name-only", rev, "--", chemin)
    if absent.returncode == 0 and not absent.stdout.strip():
        return None
    raise Impossible("git en échec")


def _motifs(texte: str) -> list[str]:
    """Un motif par ligne ; « # » commence un commentaire ; lignes vides ignorées."""
    sortie = []
    for ligne in texte.splitlines():
        ligne = ligne.split("#", 1)[0].strip()
        if ligne:
            sortie.append(ligne)
    return sortie


def _couvert(chemin: str, motifs: list[str]) -> bool:
    """Préfixe quand le motif finit par « / », sinon joker de type Git (« * » traverse les dossiers)."""
    for motif in motifs:
        if motif.endswith("/"):
            if chemin.startswith(motif):
                return True
        elif fnmatch.fnmatchcase(chemin, motif):
            return True
    return False


def _union(*listes) -> list:
    vus, sortie = set(), []
    for liste in listes:
        for entree in liste:
            if entree not in vus:
                vus.add(entree)
                sortie.append(entree)
    return sortie


def _lectures(repo, tip: str | None) -> list[str]:
    return _union(*([r] for r in (ORIGINE, LOCAL, tip) if r is not None and _commit(repo, r) is not None))


def _motifs_des_listes(repo, revs: list[str], index: bool = False, sommet: str | None = None) -> tuple[list[str], list[str]]:
    """(motifs du masquage, motifs de la liste unique) : l'union des lectures de chaque liste aux révisions données (et à l'index quand `index`) ; une liste absente à toutes les lectures, ou sans entrée pour le masquage : Impossible.
    `sommet` (une révision, ou « » pour l'index) : les deux listes doivent s'y lire aussi ; une liste retirée ou illisible au sommet est Impossible, même si origin/main ou main la portent (échec fermé, arbitrage d'Ulysse du 16/12)."""
    lectures = list(revs) + ([""] if index else [])   # « » : l'index (git show :chemin)
    if sommet is not None:
        for liste in (LISTE_MASQUAGE, LISTE_NEUVE):
            if _afficher(repo, sommet, liste) is None:
                raise Impossible("liste des chemins protégés retirée ou illisible au sommet")
    masquage: list[str] = []
    lue = False
    for rev in lectures:
        texte = _afficher(repo, rev, LISTE_MASQUAGE)
        if texte is not None:
            lue = True
            masquage = _union(masquage, _motifs(texte))
    if not lue or not masquage:
        raise Impossible("liste des chemins de masquage absente ou illisible")
    neuve: list[str] = []
    lue = False
    for rev in lectures:
        texte = _afficher(repo, rev, LISTE_NEUVE)
        if texte is not None:
            lue = True
            neuve = _union(neuve, _motifs(texte))
    if not lue:
        raise Impossible("liste de la voie protégée absente ou illisible")
    return masquage, neuve


def _calcul(repo, base: str, tip: str, listes_depuis=None) -> tuple[list[str], list[str]]:
    """(chemins de la voie, chemins du masquage seul) de la différence, triés."""
    if _git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise Impossible("git en échec")
    if _commit(repo, base) is None:
        raise Impossible("révision de base inconnue")
    if _commit(repo, tip) is None:
        raise Impossible("sommet inconnu")
    diff_repo = repo
    if listes_depuis is not None:
        repo = Path(listes_depuis)   # les listes : celles du produit, aux deux lectures sans sommet
        if _git(repo, "rev-parse", "--git-dir").returncode != 0:
            raise Impossible("git en échec : dépôt du produit illisible")
        revs = _lectures(repo, None)
    else:
        revs = _lectures(repo, tip)
    masquage, neuve = _motifs_des_listes(repo, revs, sommet=tip if listes_depuis is None else None)
    fait = _git(diff_repo, "diff", "--name-only", "--no-renames", "-z", f"{base}...{tip}")
    if fait.returncode != 0:
        raise Impossible("git en échec")
    changes = [os.fsdecode(p) for p in fait.stdout.split(b"\0") if p]
    return (sorted({chemin for chemin in changes if _couvert(chemin, masquage) or _couvert(chemin, neuve)}),
            sorted({chemin for chemin in changes if _couvert(chemin, masquage)}))


def voie_protegee(repo, base: str, tip: str, listes_depuis=None):
    """(chemins, None) : la liste triée des chemins de la différence base...tip qui sont dans la voie protégée ; (None, raison) quand le calcul est impossible."""
    chemins, _masquage, raison = _classer(repo, base, tip, listes_depuis)
    return chemins, raison


def chemins_masquage(repo, base: str, tip: str, listes_depuis=None):
    """(chemins, None) : la liste triée des chemins de la différence base...tip qui sont dans la liste de masquage seule (mêmes lectures que voie_protegee) ; (None, raison) quand le calcul est impossible.
    Le service des appelants qui ne veulent que la part du masquage (change test-strategy-switchover-follow-up, design D3) : aucun ne lit les listes."""
    _chemins, masquage, raison = _classer(repo, base, tip, listes_depuis)
    return masquage, raison


def chemins_couverts(repo, chemins: list[str], tip: str | None = None):
    """(couverts, None) : parmi les `chemins` donnés (une liste que l'appelant a déjà), ceux que classe la voie protégée (masquage ou liste unique), dans l'ordre reçu ; (None, raison) quand la classification est impossible (l'appelant tient alors tous les chemins pour classés).
    Mêmes lectures que voie_protegee : origin/main, main local et `tip` ; `tip` absent (None) : HEAD et l'index, pour les chemins de l'index. Le service du sélecteur de suites (change test-strategy-switchover-follow-up, design D3) : il ne lit aucune liste."""
    try:
        repo = Path(repo)
        if _git(repo, "rev-parse", "--git-dir").returncode != 0:
            raise Impossible("git en échec")
        if tip is not None and _commit(repo, tip) is None:
            raise Impossible("sommet inconnu")
        masquage, neuve = _motifs_des_listes(repo, _lectures(repo, tip if tip is not None else "HEAD"), index=tip is None, sommet=tip if tip is not None else "")
        return [c for c in chemins if _couvert(c, masquage) or _couvert(c, neuve)], None
    except Impossible as e:
        return None, str(e) or "calcul impossible"
    except Exception as e:   # le doute est un refus : jamais d'exception hors de la fonction
        return None, f"calcul impossible : erreur inattendue ({type(e).__name__})"


def _classer(repo, base: str, tip: str, listes_depuis=None):
    """(chemins de la voie, chemins du masquage, None) ou (None, None, raison)."""
    try:
        chemins, masquage = _calcul(Path(repo), base, tip, listes_depuis)
        return chemins, masquage, None
    except Impossible as e:
        return None, None, str(e) or "calcul impossible"
    except Exception as e:   # le doute est un refus : jamais d'exception hors de la fonction
        return None, None, f"calcul impossible : erreur inattendue ({type(e).__name__})"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    listes = None
    if len(args) == 4 and args[2] == OPTION_LISTES and args[3] and not args[3].startswith("-"):
        listes = args[3]
        args = args[:2]
    if len(args) != 2 or "--json" not in args:
        print("usage : voie_protegee.py <base>...<tip> --json [--listes-depuis <dépôt du produit>]", file=sys.stderr)
        return 2
    plage = args[0] if args[1] == "--json" else args[1]
    base, separateur, tip = plage.partition("...")
    if not separateur or not base or not tip or "..." in tip or base.startswith("-") or tip.startswith("-") or plage == "--json":
        print("usage : voie_protegee.py <base>...<tip> --json", file=sys.stderr)
        return 2
    chemins, masquage, raison = _classer(Path.cwd(), base, tip, listes)
    print(json.dumps({"format": FORMAT, "chemins": chemins, "masquage": masquage, "raison": raison}))
    if chemins is None:
        return 4
    return 1 if chemins else 0


if __name__ == "__main__":
    sys.exit(main())