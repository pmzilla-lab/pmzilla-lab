#!/usr/bin/env python3
"""« Sans code » : une plage ne porte aucun code quand chaque chemin modifié correspond à une ligne de la liste fermée (change test-strategy-merge-judge, design D8, décision Q-N6).

    python3 -I tools/sans_code.py -h
    python3 -I tools/sans_code.py <base>...<sommet> [--json] [--repo DOSSIER]

La liste (tools/sans_code_liste.txt : un préfixe de dossier finissant par /, ou un chemin exact, un par ligne ; # commence un commentaire) est lue au sommet de main local, jamais au sommet de la
branche : une branche ne peut pas l'élargir. Tout chemin qui ne correspond à aucune ligne, tests compris, est du code ; une liste illisible : tout chemin est du code. Un renommage compte ses deux chemins.
Une plage sans aucun chemin n'est pas « sans code » (le classement ne s'invente pas).

Fonction de service : sans_code(repo, base, sommet) rend (vrai|faux, chemins de code, None) ou (None, None, raison).
Sortie --json : {"format": 1, "sans_code": bool|null, "chemins_code": [...]|null, "raison": texte|null}.
Codes : 0 sans code, 1 avec code, 2 usage, 4 liste illisible (ou plage illisible).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

LISTE = "tools/sans_code_liste.txt"
REF_MAIN = "refs/heads/main"
DELAI = 60
_RETIRES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
_PLAGE = re.compile(r"([^\s.][^\s]*?)\.\.\.([^\s.][^\s]*)")


def _git(repo, *arguments):
    """(code, sortie) d'un appel Git à liste d'arguments fixe ; (127, "") quand il ne peut pas partir."""
    env = {k: v for k, v in os.environ.items() if k not in _RETIRES}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        r = subprocess.run(["git", "-C", str(repo), *arguments], capture_output=True, text=True, timeout=DELAI, env=env, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return 127, ""
    return r.returncode, r.stdout


def lire_liste(repo):
    """Les lignes de la liste fermée lue à main local, ou None quand elle ne se lit pas (absente, vide de toute ligne)."""
    code, texte = _git(repo, "show", f"{REF_MAIN}:{LISTE}")
    if code != 0:
        return None
    lignes = [ligne.partition("#")[0].strip() for ligne in texte.splitlines()]
    lignes = [ligne for ligne in lignes if ligne]
    return lignes or None


def _couvert(chemin, lignes):
    return any(chemin.startswith(ligne) if ligne.endswith("/") else chemin == ligne for ligne in lignes)


def sans_code(repo, base, tip):
    """(True|False, chemins de code triés, None) ou (None, None, raison) ; jamais d'exception."""
    try:
        if not all(isinstance(x, str) and x and not x.startswith("-") and not any(c.isspace() for c in x) and "..." not in x for x in (base, tip)):
            return None, None, "plage illisible"
        code, sortie = _git(repo, "diff", "--name-only", "--no-renames", "-z", f"{base}...{tip}")
        if code != 0:
            return None, None, "plage illisible"
        lignes = lire_liste(repo)
        if lignes is None:
            return None, None, f"liste illisible : {LISTE}"
        chemins = sorted({c for c in sortie.split("\0") if c}, key=lambda c: c.encode("utf-8"))
        du_code = [c for c in chemins if not _couvert(c, lignes)]
        return bool(chemins) and not du_code, du_code, None
    except Exception as erreur:   # fermé
        return None, None, f"calcul impossible : {type(erreur).__name__}"


def main(argv):
    arguments = list(argv)
    if arguments in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    json_demande = "--json" in arguments
    if json_demande:
        arguments.remove("--json")
    repo = Path.cwd()
    if "--repo" in arguments:
        i = arguments.index("--repo")
        if i + 1 >= len(arguments):
            print("sans_code : usage : --repo demande un dossier", file=sys.stderr)
            return 2
        repo = Path(arguments[i + 1])
        del arguments[i:i + 2]
    trouvee = _PLAGE.fullmatch(arguments[0]) if len(arguments) == 1 else None
    if trouvee is None:
        print("sans_code : usage : python3 -I tools/sans_code.py <base>...<sommet> [--json] [--repo DOSSIER]", file=sys.stderr)
        return 2
    resultat, chemins, raison = sans_code(str(repo), trouvee.group(1), trouvee.group(2))
    if json_demande:
        print(json.dumps({"format": 1, "sans_code": resultat, "chemins_code": chemins, "raison": raison}, ensure_ascii=False))
    elif raison is not None:
        print(f"sans_code : {raison}")
    else:
        print("sans_code : oui" if resultat else "sans_code : non, code : " + ", ".join(chemins))
    if raison is not None:
        return 4
    return 0 if resultat else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
