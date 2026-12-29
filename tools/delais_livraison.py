#!/usr/bin/env python3
"""Délai de bout en bout d'un change, de la fusion de sa spec à la fusion de son code.

Bibliothèque de service ; pas de ligne de commande. Lectures Git seulement, par l'aide Git de ce module
(`git`, verrous optionnels coupés, entrée fermée) ; aucune écriture, aucun réseau, aucune base.

    delais(ws, plage) -> dict   # plage : (début inclus, fin exclue), deux datetimes avec fuseau (méthode timestamp)

Fusions de code : les fusions de premier parent de refs/heads/main dont l'heure tombe dans la plage et dont le sujet est « Merge branch '<branche>' » avec <branche> commençant par
un des préfixes du projet (réglage code_branches de night_settings.json, à côté du module, lu par night_settings.py). Change d'une fusion, dans l'ordre : (1) le dossier openspec/changes/<change>/ (hors archive)
que la fusion change par rapport à son premier parent, quand il n'y en a qu'un ; (2) sinon le nom de la branche sans son type ni son « -t<n> » final, quand il porte le nom d'un change dont proposal.md a été
ajouté à main ; (3) sinon aucun change : la fusion est comptée dans « sans_change ». Fusion de la spec : le premier commit de l'historique de premier parent de main dont la différence avec son premier parent
ajoute openspec/changes/<change>/proposal.md ; un change sans cet ajout est compté sans change. Premier commit : la plus ancienne date d'auteur des commits de la branche que le premier parent ne
contient pas (elle survit à un rebase). Fusion : la date de commit de la fusion.

Le dictionnaire rendu : {"fusions": [{"change", "branche", "sommet", "spec", "premier", "fusion" (secondes), "spec_premier", "premier_fusion", "spec_fusion" (heures, une décimale,
signe gardé ; None sans premier commit)}], "sans_change": n, "medianes": {"spec_premier", "premier_fusion", "spec_fusion", "n"} ou None sans fusion appariée}. Les médianes portent
sur les fusions appariées de la plage. DelaisImpossible quand Git échoue ou quand les réglages sont refusés.
"""
from __future__ import annotations

import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import night_settings  # noqa: E402

GIT_TIMEOUT = 30
_GIT_REMOVED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS",
                "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")
BRANCHE_DE_FUSION = re.compile(r"^Merge branch '([^']+)'")
SUFFIXE_TRANCHE = re.compile(r"-t\d+$")
DOSSIER_DE_CHANGE = re.compile(r"^openspec/changes/([^/]+)/")
PROPOSITION = re.compile(r"^openspec/changes/([^/]+)/proposal\.md$")
SECONDES_PAR_HEURE = 3600


class DelaisImpossible(Exception):
    pass


def _code_prefixes():
    """The prefixes of the code branches of the project; DelaisImpossible when the settings are refused."""
    try:
        return tuple(night_settings.read()["code_branches"])
    except night_settings.SettingsError as error:
        raise DelaisImpossible(str(error)) from None


def __getattr__(name):
    # TYPES_DE_CODE is computed when first asked for: importing this module reads no setting.
    if name == "TYPES_DE_CODE":
        return _code_prefixes()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def git(repo, *args, timeout=GIT_TIMEOUT):
    """(code, sortie). Lecture seule : verrous optionnels coupés, entrée fermée ; 127 quand Git ne peut pas tourner ou dépasse le délai. Aide Git des lectures du dossier de nuit."""
    env = {k: v for k, v in os.environ.items() if k not in _GIT_REMOVED}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, errors="replace", env=env, timeout=timeout,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    return r.returncode, r.stdout


def _git(ws, *args):
    code, sortie = git(ws, *args)
    if code != 0:
        raise DelaisImpossible("Git")
    return sortie


def _heures(debut, fin):
    return round((fin - debut) / SECONDES_PAR_HEURE, 1)


def _fusions_de_code(ws, plage):
    """[(sommet complet, heure, premier parent, second parent, branche)] des fusions de code de la plage."""
    prefixes = _code_prefixes()
    output = _git(ws, "log", "refs/heads/main", "--first-parent", "--format=%H%x1f%ct%x1f%P%x1f%s")
    found = []
    for line in output.splitlines():
        fields = line.split("\x1f", 3)
        if len(fields) != 4 or not fields[1].isdigit():
            continue
        hour, parents = int(fields[1]), fields[2].split()
        if len(parents) < 2 or not (plage[0].timestamp() <= hour < plage[1].timestamp()):
            continue
        m = BRANCHE_DE_FUSION.match(fields[3])
        if m and m.group(1).startswith(prefixes):
            found.append((fields[0], hour, parents[0], parents[1], m.group(1)))
    return found


def _fusions_de_specs(ws):
    """{change: heure de la fusion qui a ajouté son proposal.md pour la première fois}. Le journal va du plus récent au plus ancien : la dernière occurrence est la première."""
    sortie = _git(ws, "log", "refs/heads/main", "--first-parent", "-m", "--no-renames", "--diff-filter=A", "--name-only", "--format=%x1e%H%x1f%ct", "--", "openspec/changes")
    specs = {}
    for bloc in sortie.split("\x1e"):
        tete, _, fichiers = bloc.partition("\n")
        champs = tete.split("\x1f")
        if len(champs) != 2 or not champs[1].isdigit():
            continue
        for chemin in fichiers.splitlines():
            m = PROPOSITION.match(chemin.strip())
            if m and m.group(1) != "archive":
                specs[m.group(1)] = int(champs[1])
    return specs


def _change_de_la_fusion(ws, premier_parent, sommet, branche, specs):
    dossiers = {m.group(1) for chemin in _git(ws, "diff", "--name-only", "--no-renames", premier_parent, sommet).splitlines()
                for m in [DOSSIER_DE_CHANGE.match(chemin)] if m and m.group(1) != "archive"}
    if len(dossiers) == 1:
        return next(iter(dossiers))
    nom = SUFFIXE_TRANCHE.sub("", branche.split("/", 1)[1])
    return nom if nom in specs else None


def delais(ws, plage):
    """Le dictionnaire décrit dans la docstring du module ; DelaisImpossible quand Git échoue."""
    code_merges = _fusions_de_code(ws, plage)
    specs = _fusions_de_specs(ws) if code_merges else {}
    mesures, sans_change = [], 0
    for sommet, heure, premier_parent, second_parent, branche in code_merges:
        change = _change_de_la_fusion(ws, premier_parent, sommet, branche, specs)
        if change is None or change not in specs:
            sans_change += 1
            continue
        dates = [int(x) for x in _git(ws, "log", "--format=%at", f"{premier_parent}..{second_parent}").split() if x.isdigit()]
        premier = min(dates) if dates else None
        spec = specs[change]
        mesures.append({"change": change, "branche": branche, "sommet": sommet[:12], "spec": spec, "premier": premier, "fusion": heure,
                        "spec_premier": _heures(spec, premier) if premier is not None else None,
                        "premier_fusion": _heures(premier, heure) if premier is not None else None,
                        "spec_fusion": _heures(spec, heure)})
    medianes = None
    if mesures:
        def mediane(cle):
            valeurs = [m[cle] for m in mesures if m[cle] is not None]
            return round(statistics.median(valeurs), 1) if valeurs else None
        medianes = {"spec_premier": mediane("spec_premier"), "premier_fusion": mediane("premier_fusion"), "spec_fusion": mediane("spec_fusion"), "n": len(mesures)}
    return {"fusions": mesures, "sans_change": sans_change, "medianes": medianes}