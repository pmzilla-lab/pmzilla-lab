#!/usr/bin/env python3
"""
PMZilla Lab : producteur des noms jugés pour le serveur de Mothra (décision L14, comptes locaux).

    python3 -I -X utf8 tools/judged_names_feed.py <chemin de la liste>
    python3 tools/judged_names_feed.py liste-fictive.txt

Le serveur de Mothra est en Node et ne peut pas appeler `load_judged_names` de `tools/sensitive_names.py`, la source unique des noms jugés : il lance
ce producteur une fois au démarrage et garde sa sortie. Le producteur n'assemble rien lui-même et ne lit aucun fichier autrement que par
`load_judged_names`. Il imprime sur la sortie standard les noms de la liste puis les noms distinctifs de l'extrait des équipes voisin (moins les
noms génériques voisins), un par ligne, en UTF-8, rien d'autre : la sortie est celle de `load_judged_names`, ligne pour ligne. Code 0. Un extrait
absent n'est pas un refus : les noms de la liste seuls (R-20261115-89 (1)).

Refus, sur la sortie d'erreur, jamais le chemin ni un nom, rien sur la sortie standard :
  - extrait présent mais illisible (`check_extract_readable`), ou présent et sans aucun nom distinctif une fois les noms génériques retirés (fichier
    vide, sans les deux sections, ou aux noms tous génériques) : code 5, `noms jugés : extrait indisponible`. La présence de l'extrait est un test
    d'existence du chemin `<dossier de la liste>/equipes-lisibles.yaml`, sans lecture ; le producteur n'assemble rien lui-même ;
  - liste absente, illisible ou sans aucun nom : code 3, `noms jugés : liste indisponible` ;
  - en session Claude Code (`CLAUDECODE` non vide), une liste dont le chemin réel ne tombe pas dans `mothra/server/test/listes/`, ou qui a plus d'un
    lien dur : code 4, `noms jugés : liste réelle refusée en session`, avant toute lecture ;
  - erreur d'usage : le mode d'emploi d'`argparse`, code 2.

Bibliothèque standard seulement, comme `tools/sensitive_names.py` : l'interpréteur du serveur (`MOTHRA_PYTHON`) le lance sans dépendance.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Le mode isolé (-I) n'ajoute pas le dossier du script : le dossier de ce producteur passe d'abord, comme dans tools/sensitive_names.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sensitive_names  # noqa: E402

PROG = "judged_names_feed"
RACINE = Path(__file__).resolve().parents[1]
DOSSIER_DES_LISTES_FICTIVES = RACINE / "mothra" / "server" / "test" / "listes"

MESSAGES = {
    "list_unavailable": "noms jugés : liste indisponible",
    "real_list_refused_in_session": "noms jugés : liste réelle refusée en session",
    "extract_unavailable": "noms jugés : extrait indisponible",
}

EXIT_OK, EXIT_USAGE, EXIT_LISTE, EXIT_SESSION, EXIT_EXTRAIT = 0, 2, 3, 4, 5


class Analyseur(argparse.ArgumentParser):
    """Le mode d'emploi seul sur une erreur d'usage : `argparse` répéterait la valeur refusée, qui peut être un chemin."""

    def error(self, message):
        self.print_usage(sys.stderr)
        raise SystemExit(EXIT_USAGE)


def parser() -> argparse.ArgumentParser:
    p = Analyseur(prog=PROG, description="Imprime les noms jugés (la liste puis l'extrait voisin) pour le serveur de Mothra.")
    p.add_argument("liste", metavar="chemin-de-la-liste", help="chemin de la liste des noms sensibles (l'extrait des équipes est lu dans son dossier)")
    return p


def liste_reelle_en_session(liste: str, dossier_autorise: Path) -> bool:
    """Le chemin réel (liens suivis) de la liste n'est pas dans le dossier des listes fictives, ou le fichier a plus d'un lien dur (règle d'A-62).
    Aucune lecture du contenu."""
    reel = Path(os.path.realpath(liste))
    try:
        reel.relative_to(os.path.realpath(dossier_autorise))
    except ValueError:
        return True
    try:
        return reel.is_file() and reel.stat().st_nlink > 1
    except OSError:
        return True


def main(argv=None, env=None, dossier_autorise=None) -> int:
    env = os.environ if env is None else env
    dossier_autorise = DOSSIER_DES_LISTES_FICTIVES if dossier_autorise is None else Path(dossier_autorise)
    args = parser().parse_args(argv)
    reel = os.path.realpath(args.liste)      # calculé une seule fois : le contrôle et la lecture portent sur la même valeur
    if env.get("CLAUDECODE") and liste_reelle_en_session(reel, dossier_autorise):
        print(MESSAGES["real_list_refused_in_session"], file=sys.stderr)
        return EXIT_SESSION
    try:
        sensitive_names.check_extract_readable(reel)             # extrait absent : rien ; présent mais illisible : refus fermé
    except sensitive_names.SensitiveNamesUnavailable:
        print(MESSAGES["extract_unavailable"], file=sys.stderr)
        return EXIT_EXTRAIT
    try:
        liste, extrait = sensitive_names.load_judged_split(reel)  # L14 : l'extrait voisin du chemin réel, celui que le contrôle a jugé
    except sensitive_names.SensitiveNamesUnavailable:
        print(MESSAGES["list_unavailable"], file=sys.stderr)      # ni le chemin ni la raison : la phrase seule
        return EXIT_LISTE
    # Présent et sans nom distinctif : refus ; absent : la liste seule. Existence du chemin seulement, sans lecture.
    if not extrait and (Path(reel).parent / sensitive_names.NOM_EXTRAIT).exists():
        print(MESSAGES["extract_unavailable"], file=sys.stderr)
        return EXIT_EXTRAIT
    sys.stdout.write("".join(f"{nom}\n" for nom in liste + extrait))   # écrit d'un bloc, après tous les refus : rien sur la sortie standard sinon
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
