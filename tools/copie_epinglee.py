#!/usr/bin/env python3
"""PMZilla Lab : « dernier vert », la fonction de service de la copie épinglée (change test-strategy-pinned-copy, design D2).

Le dernier commit vert est le plus récent commit de la ligne de premier parent de main local qui porte une ligne `vert` de la preuve lourde de nuit
(preuve-lourde.tsv du dossier de la tâche de nuit). Une source illisible n'est jamais verte : elle donne une raison, jamais un commit. Un sommet vert
hors de la ligne de premier parent de main est ignoré. Seule la ligne `vert` compte (rouge, impossible et inchangé ne comptent pas).

    python3 -I tools/copie_epinglee.py dernier-vert
    python3 -I tools/copie_epinglee.py dernier-vert [--json] [--repo DOSSIER] [--preuve-lourde FICHIER]

Sans --json, le commit (40 caractères) est écrit seul ; avec --json : {"format": 1, "commit": <40 hex>|null, "source": "nuit"|null, "raison": <texte>|null}.
Codes : 0 trouvé, 1 aucun commit vert, 2 usage, 4 source illisible.
Jamais de secret ni de donnée : seuls des identifiants de commits sont lus et écrits.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SOURCE_NUIT = "nuit"
GIT_TIMEOUT = 30
COLONNES_REQUISES = ("sommet", "verdict")


class SourceIllisible(Exception):
    """La source de preuve ne se lit pas ; le message est la raison (jamais un chemin)."""


def _verts_de_la_nuit(fichier: Path) -> set[str]:
    """Les sommets des lignes `vert` ; lève SourceIllisible (absent, dossier, binaire, en-tête étranger)."""
    try:
        texte = Path(fichier).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise SourceIllisible("preuve lourde de nuit illisible") from None
    lignes = texte.splitlines()
    entete = lignes[0].split("\t") if lignes else []
    if any(c not in entete for c in COLONNES_REQUISES):
        raise SourceIllisible("preuve lourde de nuit : en-tête inconnu")
    i_sommet, i_verdict = entete.index("sommet"), entete.index("verdict")
    verts = set()
    for ligne in lignes[1:]:
        champs = ligne.split("\t")
        if len(champs) > max(i_sommet, i_verdict) and champs[i_verdict] == "vert" and champs[i_sommet]:
            verts.add(champs[i_sommet].strip().lower())
    return verts


def _ligne_de_main(repo: Path) -> list[str]:
    """La ligne de premier parent de main local, du plus récent au plus ancien ; lève SourceIllisible si main est introuvable."""
    try:
        r = subprocess.run(["git", "-C", str(repo), "rev-list", "--first-parent", "refs/heads/main"],
                           capture_output=True, text=True, timeout=GIT_TIMEOUT, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise SourceIllisible("historique de main illisible") from None
    if r.returncode != 0:
        raise SourceIllisible("historique de main illisible")
    return r.stdout.split()


def evaluer(repo, sources) -> tuple[str | None, str | None, str | None, bool]:
    """(commit, source, raison, illisible). Premier élément trouvé : le plus récent de la ligne de main qui est vert dans une source."""
    try:
        verts = {nom: _verts_de_la_nuit(chemin) for nom, chemin in sources.items()}
        ligne = _ligne_de_main(Path(repo))
    except SourceIllisible as erreur:
        return None, None, str(erreur), True
    for commit in ligne:
        for nom, ensemble in verts.items():
            if commit in ensemble:
                return commit, nom, None, False
    return None, None, "aucun commit de la ligne de main n'a de ligne verte", False


def dernier_vert(repo, sources) -> tuple[str | None, str]:
    """(commit, source) ou (None, raison). `sources` : nom -> fichier (aujourd'hui {"nuit": preuve-lourde.tsv})."""
    commit, source, raison, _ = evaluer(repo, sources)
    return (commit, source) if commit else (None, raison)


def _defauts() -> tuple[Path, Path]:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lab_paths  # noqa: E402
    dossiers = lab_paths.resolve_or_exit()
    return dossiers["code_root"], dossiers["lab_folder"] / "portables-mac" / "preuve-lourde.tsv"


def main(argv=None) -> int:
    analyseur = argparse.ArgumentParser(prog="copie_epinglee.py", add_help=True)
    sous = analyseur.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("dernier-vert", help="écrit le plus récent commit de main qui porte une ligne vert de la preuve de nuit")
    p.add_argument("--json", action="store_true", help="imprime l'objet JSON {format, commit, source, raison} au lieu du commit seul")
    p.add_argument("--repo", help="dépôt dont la ligne de premier parent de main est lue (défaut : la racine du code)")
    p.add_argument("--preuve-lourde", dest="preuve", help="fichier preuve-lourde.tsv de la tâche de nuit (défaut : celui du dossier du lab)")
    try:
        args = analyseur.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as sortie:
        return 2 if sortie.code else 0
    repo, preuve = args.repo, args.preuve
    if repo is None or preuve is None:
        code_racine, preuve_defaut = _defauts()
        repo = repo or code_racine
        preuve = preuve or preuve_defaut
    commit, source, raison, illisible = evaluer(repo, {SOURCE_NUIT: Path(preuve)})
    if args.json:
        print(json.dumps({"format": 1, "commit": commit, "source": source, "raison": raison}, ensure_ascii=False))
    elif commit:
        print(commit)
    else:
        print(raison, file=sys.stderr)
    if commit:
        return 0
    return 4 if illisible else 1


if __name__ == "__main__":
    sys.exit(main())
