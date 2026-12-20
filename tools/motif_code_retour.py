"""Garde-fou contre le motif `$?` des tests shell (#282).

Motif fautif : `[ condition ]; SORTIE="..."; verifie "description" $?`.
Le `$?` transmis à `verifie` est celui de l'affectation qui précède, pas celui
du test : l'assertion est verte quel que soit le résultat. La forme sûre garde
le code juste après le test (`rc=$?`) ou affecte avant le test.

Le module n'a pas de ligne de commande : il expose `occurrences`, qui lit un
texte de script, et `fichiers_fautifs`, qui parcourt les `*.sh` de `tests/`.
"""
import re
from pathlib import Path

_AFFECTATION = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_]*=")
_VERIFIE = re.compile(r"^\s*verifie(\s|$)")
_CODE_COURANT = re.compile(r"\$\?|\$\{\?\}")


def _segments(ligne):
    """Découpe une ligne sur les `;` hors guillemets et hors substitution."""
    segments = []
    courant = []
    pile = []  # contextes ouverts : "'", '"' ou "(" (substitution ou groupe)
    i = 0
    n = len(ligne)
    while i < n:
        c = ligne[i]
        contexte = pile[-1] if pile else None
        if contexte == "'":
            if c == "'":
                pile.pop()
        elif c == "\\" and i + 1 < n:
            courant.append(ligne[i:i + 2])
            i += 2
            continue
        elif c == "$" and i + 1 < n and ligne[i + 1] == "(":
            pile.append("(")
            courant.append("$(")
            i += 2
            continue
        elif contexte == '"':
            if c == '"':
                pile.pop()
        elif c in "'\"":
            pile.append(c)
        elif c == "(":
            pile.append("(")
        elif c == ")" and pile:
            pile.pop()
        elif c == ";" and not pile:
            segments.append("".join(courant))
            courant = []
            i += 1
            continue
        courant.append(c)
        i += 1
    segments.append("".join(courant))
    return segments


def _ligne_fautive(ligne):
    segments = _segments(ligne)
    for position, segment in enumerate(segments):
        if position == 0 or not _VERIFIE.match(segment):
            continue
        if not _CODE_COURANT.search(segment):
            continue
        precedent = segments[position - 1]
        if _AFFECTATION.match(precedent) and not _CODE_COURANT.search(precedent):
            return True
    return False


def occurrences(texte):
    """Liste des (numéro de ligne dès 1, ligne telle quelle) portant le motif fautif."""
    return [
        (numero, ligne)
        for numero, ligne in enumerate(texte.splitlines(), start=1)
        if _ligne_fautive(ligne)
    ]


def fichiers_fautifs(racine):
    """`<chemin relatif>:<ligne>` pour chaque occurrence des `*.sh` sous `racine/tests/`, trié."""
    racine = Path(racine)
    resultat = []
    for chemin in (racine / "tests").rglob("*.sh"):
        if not chemin.is_file():
            continue
        texte = chemin.read_text(encoding="utf-8", errors="replace")
        relatif = chemin.relative_to(racine).as_posix()
        for numero, _ligne in occurrences(texte):
            resultat.append((relatif, numero))
    return ["%s:%d" % (relatif, numero) for relatif, numero in sorted(resultat)]
