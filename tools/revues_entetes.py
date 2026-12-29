#!/usr/bin/env python3
"""PMZilla Lab : lecteur des en-têtes de revue (change delivery-refusal-logs, design D6, D7 et D9).

    python3 -I tools/revues_entetes.py [--dossier <dossier>] [--depuis "AAAA-MM-JJ HH:MM"] [--jusqu-a "AAAA-MM-JJ HH:MM"] [--json] [--language fr|en]
    python3 -I tools/revues_entetes.py au-sommet <sommet> [--dossier <dossier>]      0 quand la revue complète est enregistrée au sommet exact, 1 sinon (fusion protégée)

Exemple :

    python3 -I tools/revues_entetes.py --json

Parcourt récursivement le dossier des revues (sans `--dossier`, `brouillons/` du dossier du lab, résolu par le module lab_paths), liens non suivis, et ne lit que
la première ligne de chaque fichier Markdown. Une première ligne qui commence par `revue :` est une en-tête : comptée par forme et modèle quand elle suit le
format de D6 (`revue : forme=<forme> ; modele=<modele> ; sommet=<sommet> ; verdict=<verdict> ; bloquants=<n>`), nommée par chemin relatif et premier champ
fautif sinon. Un fichier `revue-*.md`, `contre-revue-*.md` ou `relecture-*.md` sans cette première ligne est compté « sans en-tête », jamais listé ni lu
plus loin ; les autres fichiers Markdown sont ignorés. Plage : date de modification du fichier, heure de Paris (depuis inclus, jusqu-a exclu ; sans bornes, tous
les fichiers). La fonction de service `compter_revues(dossier, plage)` rend le dictionnaire que `--json` imprime ; les sorties texte et JSON ne font que le
mettre en forme.

Codes :
0 compté (les fichiers sans en-tête ne le changent pas).
1 au moins une en-tête mal formée ou un fichier illisible.
2 erreur d'usage (date illisible, plage vide, option inconnue).
4 dossier absent ou non résolvable.

Aucune écriture, aucun réseau. Bibliothèque standard seulement.
Remplace : le décompte des revues à la main dans les fichiers d'étape. Retrait : avec la règle de l'en-tête de revue (section 7 de l'orchestration).
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# Sous `python3 -I`, le dossier du script n'est pas dans sys.path : le dossier de ce fichier, liens suivis, passe en tête avant l'import des modules
# voisins (jamais le dossier courant). Remplace : rien. Retrait : permanent.
_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)

import lab_paths  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
TICKET = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")     # une clé de ticket ne passe pas par l'étape
FORMAT_PARIS = "%Y-%m-%d %H:%M"
PREFIXE = "revue :"
CHAMPS = ("forme", "modele", "sommet", "verdict", "bloquants")
FORMES = ("complete", "ordinaire", "sommet", "spec", "contre-relecture", "tests", "second-regard", "ombre-masquage", "ux", "role-lecture")   # role-lecture : guard-delegation-migrations-envelope, H-9, sommet = SHA-256 du fichier de migration (64 hexadécimaux)
MODELES = ("opus", "sonnet", "haiku")
VERDICTS = ("passe", "a-corriger")
SOMMET = re.compile(r"^[0-9a-f]{7,40}$")
SOMMET_EMPREINTE = re.compile(r"^[0-9a-f]{64}$")   # forme role-lecture : le SHA-256 du fichier relu, jamais un sommet de Git
ENTIER = re.compile(r"^[0-9]+$")
NOM_REVUE = re.compile(r"^(revue|contre-revue|relecture)-.*\.md$")

MESSAGES = {
    "fr": {
        "sans_entete": "revues sans en-tête : {n}",
        "illisible": "en-tête illisible : {chemin} (champ {champ})",
        "dossier": "dossier des revues introuvable",
        "date": "revues_entetes : date illisible (attendu AAAA-MM-JJ HH:MM) : {valeur}",
        "plage": "revues_entetes : plage vide (depuis doit précéder jusqu-a)",
    },
    "en": {
        "sans_entete": "reviews without a header: {n}",
        "illisible": "unreadable header: {chemin} (field {champ})",
        "dossier": "review folder not found",
        "date": "revues_entetes: unreadable date (expected YYYY-MM-DD HH:MM): {valeur}",
        "plage": "revues_entetes: empty range (since must precede until)",
    },
}


def lire_entete(premiere: bytes):
    """Lit la première ligne (octets, sans fin de ligne) d'un fichier. Rend None si ce n'est pas une en-tête (elle ne commence pas par `revue :`) ;
    sinon (valeurs, None) pour une en-tête valide, valeurs = {champ: valeur} ; (None, champ) pour une en-tête mal formée, champ = le premier champ fautif."""
    try:
        ligne = premiere.decode("utf-8")
    except UnicodeDecodeError:
        return (None, CHAMPS[0]) if premiere.startswith(PREFIXE.encode("ascii")) else None
    if not ligne.startswith(PREFIXE):
        return None
    reste = ligne[len(PREFIXE):]
    morceaux = reste[1:].split(" ; ") if reste.startswith(" ") else [reste]
    valeurs = {}
    for i, nom in enumerate(CHAMPS):
        if i >= len(morceaux) or not morceaux[i].startswith(nom + "="):
            return None, nom
        valeurs[nom] = morceaux[i][len(nom) + 1:]
    if len(morceaux) > len(CHAMPS):
        return None, CHAMPS[-1]
    if valeurs["forme"] not in FORMES:
        return None, "forme"
    if valeurs["modele"] not in MODELES:
        return None, "modele"
    if valeurs["forme"] == "role-lecture":
        if not SOMMET_EMPREINTE.match(valeurs["sommet"]):
            return None, "sommet"
    elif valeurs["sommet"] != "aucun" and not SOMMET.match(valeurs["sommet"]):
        return None, "sommet"
    if valeurs["verdict"] not in VERDICTS:
        return None, "verdict"
    if not ENTIER.match(valeurs["bloquants"]):
        return None, "bloquants"
    n = int(valeurs["bloquants"])
    if (valeurs["verdict"] == "passe") != (n == 0):
        return None, "verdict"
    return valeurs, None


SOMMET_MIN = 12   # routes-gardes-sensibles, D5 : longueur minimale du sommet d'une revue complète (reprise de la porte du masquage)


def revue_complete_au_sommet(sommet, dossier=None) -> bool:
    """Vrai quand un fichier du dossier a l'en-tête d'une revue `complete`, `opus`, `passe`, 0 bloquant, d'un sommet d'au moins douze caractères préfixe du sommet exact (routes-gardes-sensibles, D5 ;
    D11 de trains-sans-auteur). Le dossier n'est injecté que par l'argument (tests), sinon c'est le dossier par défaut du module ; un dossier absent ne tient aucune revue. Un fichier illisible ou lié
    est sauté. Lecteur unique : la porte du masquage et la politique l'appellent, aucune copie. Remplace : la copie privée de tools/porte_masquage.py. Retrait : permanent."""
    dossier = _dossier_par_defaut() if dossier is None else dossier
    dossier = os.fspath(dossier)
    if not os.path.isdir(dossier):
        return False
    for courant, sous_dossiers, fichiers in os.walk(dossier, followlinks=False):
        sous_dossiers.sort()
        for nom in sorted(fichiers):
            chemin = os.path.join(courant, nom)
            if not nom.endswith(".md") or os.path.islink(chemin):
                continue
            try:
                with open(chemin, "rb") as flux:
                    lue = lire_entete(flux.readline().rstrip(b"\r\n"))
            except OSError:
                continue
            if lue is None or lue[0] is None:
                continue
            v = lue[0]
            if (v["forme"], v["modele"], v["verdict"], v["bloquants"]) == ("complete", "opus", "passe", "0") and len(v["sommet"]) >= SOMMET_MIN and str(sommet).startswith(v["sommet"]):
                return True
    return False


def _masquer(chemin: str) -> str:
    return TICKET.sub("[clé]", chemin)


def _paris(quand):
    return None if quand is None else quand.astimezone(PARIS).strftime(FORMAT_PARIS)


def compter_revues(dossier, plage) -> dict:
    """Les comptes des en-têtes de revue du dossier `dossier` sur `plage` (None, ou (depuis, jusqu_a) : datetimes avec fuseau ou None ; depuis inclus,
    jusqu_a exclu ; comparés à la date de modification du fichier). Rend {"format": 1, "comptes": [{"forme", "modele", "revues", "passe", "a_corriger",
    "bloquants"}], "sans_entete": n, "illisibles": [{"chemin", "champ"}]} ; comptes triés par forme puis modèle, illisibles par chemin ; chemins relatifs au
    dossier lu, clés de ticket remplacées par [clé] ; un fichier illisible a le champ `lecture`."""
    depuis, jusqu_a = plage if plage else (None, None)
    racine = Path(dossier)
    comptes, illisibles, sans_entete = {}, [], 0
    for courant, sous_dossiers, fichiers in os.walk(racine, followlinks=False):
        sous_dossiers.sort()
        for nom in sorted(fichiers):
            if not nom.endswith(".md"):
                continue
            chemin = os.path.join(courant, nom)
            if os.path.islink(chemin):
                continue
            relatif = _masquer(Path(os.path.relpath(chemin, racine)).as_posix())
            try:
                quand = datetime.fromtimestamp(os.stat(chemin).st_mtime, timezone.utc)
                if (depuis is not None and quand < depuis) or (jusqu_a is not None and quand >= jusqu_a):
                    continue
                with open(chemin, "rb") as flux:
                    premiere = flux.readline().rstrip(b"\r\n")
            except OSError:
                illisibles.append({"chemin": relatif, "champ": "lecture"})
                continue
            lue = lire_entete(premiere)
            if lue is None:
                if NOM_REVUE.match(nom):
                    sans_entete += 1
                continue
            valeurs, champ = lue
            if valeurs is None:
                illisibles.append({"chemin": relatif, "champ": champ})
                continue
            ligne = comptes.setdefault((valeurs["forme"], valeurs["modele"]), {"forme": valeurs["forme"], "modele": valeurs["modele"], "revues": 0, "passe": 0, "a_corriger": 0, "bloquants": 0})
            ligne["revues"] += 1
            ligne["passe" if valeurs["verdict"] == "passe" else "a_corriger"] += 1
            ligne["bloquants"] += int(valeurs["bloquants"])
    illisibles.sort(key=lambda i: (i["chemin"], i["champ"]))
    return {"format": 1, "comptes": [comptes[cle] for cle in sorted(comptes)], "sans_entete": sans_entete, "illisibles": illisibles}


def formater(resultat: dict, langue: str) -> str:
    """Le texte du dictionnaire de `compter_revues` (aucun calcul)."""
    m = MESSAGES[langue]
    lignes = [f"{c['forme']} | {c['modele']} | {c['revues']} | {c['passe']} | {c['a_corriger']} | {c['bloquants']}" for c in resultat["comptes"]]
    lignes.append(m["sans_entete"].format(n=resultat["sans_entete"]))
    lignes += [m["illisible"].format(chemin=i["chemin"], champ=i["champ"]) for i in resultat["illisibles"]]
    return "\n".join(lignes)


def _date(valeur: str):
    return datetime.strptime(valeur, FORMAT_PARIS).replace(tzinfo=PARIS)


def _dossier_par_defaut():
    """`brouillons/` du dossier du lab ; LabPathsError si le dossier de contenu ne se résout pas."""
    return lab_paths.lab_folder(lab_paths.content_root()) / "brouillons"


def au_sommet(argv: list) -> int:
    """Sous-commande `au-sommet <sommet> [--dossier DOSSIER]` (fusion protégée, change test-strategy-protected-merge, D2 étape 10) : 0 quand la revue complète est enregistrée au sommet exact (`revue_complete_au_sommet`,
    le lecteur unique), 1 sinon, 2 usage (un sommet de 40 hexadécimaux minuscules exactement), 4 dossier des brouillons illisible. N'imprime rien sur la sortie standard. Remplace : rien. Retrait : avec l'enveloppe."""
    analyseur = argparse.ArgumentParser(prog="revues_entetes.py au-sommet")
    analyseur.add_argument("sommet")
    analyseur.add_argument("--dossier", metavar="DOSSIER")
    try:
        args = analyseur.parse_args(argv)
    except SystemExit:
        return 2   # tout SystemExit de l'analyse (usage, --help) : 2, jamais 0 (le code de « revue enregistrée »)
    if re.fullmatch(r"[0-9a-f]{40}", args.sommet) is None:
        print("revues_entetes : usage : un sommet exact de 40 hexadécimaux minuscules", file=sys.stderr)
        return 2
    try:
        dossier = Path(args.dossier) if args.dossier is not None else _dossier_par_defaut()
    except lab_paths.LabPathsError:
        print(MESSAGES["fr"]["dossier"], file=sys.stderr)
        return 4
    return 0 if revue_complete_au_sommet(args.sommet, dossier) else 1


def main(argv: list) -> int:
    if argv[:1] == ["au-sommet"]:
        return au_sommet(argv[1:])
    analyseur = argparse.ArgumentParser(prog="revues_entetes.py", description="Compte les en-têtes de revue (design D7).")
    analyseur.add_argument("--depuis", metavar="AAAA-MM-JJ HH:MM")
    analyseur.add_argument("--jusqu-a", dest="jusqu_a", metavar="AAAA-MM-JJ HH:MM")
    analyseur.add_argument("--json", action="store_true")
    analyseur.add_argument("--dossier", metavar="DOSSIER")
    analyseur.add_argument("--language", choices=("fr", "en"), default="fr")
    try:
        args = analyseur.parse_args(argv)
    except SystemExit as sortie:
        return sortie.code if isinstance(sortie.code, int) else 2
    m = MESSAGES[args.language]
    bornes = []
    for valeur in (args.depuis, args.jusqu_a):
        try:
            bornes.append(None if valeur is None else _date(valeur))
        except ValueError:
            print(m["date"].format(valeur=valeur), file=sys.stderr)
            return 2
    if bornes[0] is not None and bornes[1] is not None and bornes[0].astimezone(timezone.utc) >= bornes[1].astimezone(timezone.utc):
        print(m["plage"], file=sys.stderr)
        return 2
    try:
        dossier = Path(args.dossier) if args.dossier is not None else _dossier_par_defaut()
    except lab_paths.LabPathsError:
        print(m["dossier"], file=sys.stderr)
        return 4
    if not dossier.is_dir():
        print(m["dossier"], file=sys.stderr)
        return 4
    plage = (bornes[0].astimezone(timezone.utc) if bornes[0] else None, bornes[1].astimezone(timezone.utc) if bornes[1] else None)
    resultat = compter_revues(dossier, plage)
    print(json.dumps(resultat, ensure_ascii=False, indent=2) if args.json else formater(resultat, args.language))
    return 1 if resultat["illisibles"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
