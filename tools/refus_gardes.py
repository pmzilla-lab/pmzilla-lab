#!/usr/bin/env python3
"""PMZilla Lab : lecteur du journal des refus des gardes (change delivery-refusal-logs, design D5 et D9).

    python3 -I tools/refus_gardes.py [--depuis "AAAA-MM-JJ HH:MM"] [--jusqu-a "AAAA-MM-JJ HH:MM"] [--json] [--dossier <dossier>] [--language fr|en]

Compte les lignes du journal écrit par tools/journal_refus.py (une ligne par refus de la garde de session et de la garde npm ; les lignes `tubes` déjà écrites par la garde
des tubes, retirée le 2026-12-04, R-20261204-31, restent comptées) par garde, décision et cause, sur une plage en heure de Paris (depuis inclus, jusqu-a exclu ; sans bornes, toutes les lignes). Sans
`--dossier`, le dossier de données de `lab_paths.data_folder()` ; `--dossier` en désigne un autre (tests) : le lecteur y lit les fichiers
`journaux-gardes/refus-gardes-<AAAA-MM>.tsv`. Une ligne qui rompt le format 1 n'est pas comptée : elle est nommée par fichier et numéro, jamais par son
contenu. La fonction de service `compter_refus(dossier, plage)` rend le dictionnaire que `--json` imprime ; les sorties texte et JSON ne font que le mettre en forme.

Codes : 0 compté (un journal absent ou sans ligne sur la plage est « aucune donnée ») ; 1 compté avec au moins une ligne ou un fichier illisible ;
  2 erreur d'usage (date illisible, plage vide, option inconnue). Pas de code 4 : le dossier de données se résout toujours.

Remplace : le décompte des refus des gardes à la main dans le registre. Retrait : avec le journal des refus.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

# Sous `python3 -I`, le dossier du script n'est pas dans sys.path : le dossier de ce fichier, liens suivis, passe en tête avant l'import du module
# voisin (jamais le dossier courant). Remplace : rien. Retrait : permanent.
_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)

import lab_paths  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
GARDES = ("session", "npm")
GARDES_RETIREES = ("tubes", "role")   # R-20261204-31 : la garde des tubes n'écrit plus ; guard-radical-removal, D4 : la garde de rôle est retirée ; une ligne déjà écrite reste lisible. Remplace : "tubes" dans GARDES. Retrait : au retrait du journal des refus.
DECISIONS = ("refus", "signalement")
FICHIER_MOIS = re.compile(r"^refus-gardes-\d{4}-\d{2}\.tsv$")
HEURE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
CAUSE = re.compile(r"^[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")
CAUSE_MAX = 40
FORMAT_PARIS = "%Y-%m-%d %H:%M"

MESSAGES = {
    "fr": {
        "titre": "Refus et signalements des gardes du {depuis} au {jusqu_a}",
        "debut": "premier relevé", "fin": "dernier relevé",
        "total": "total : {n}",
        "aucune": "aucune donnée : journal des refus absent ou vide sur la plage",
        "illisible": "ligne illisible : {fichier} ligne {ligne}",
        "fichier_illisible": "fichier illisible : {fichier}",
        "date": "refus_gardes : date illisible (attendu AAAA-MM-JJ HH:MM) : {valeur}",
        "plage": "refus_gardes : plage vide (depuis doit précéder jusqu-a)",
    },
    "en": {
        "titre": "Guard refusals and flags from {depuis} to {jusqu_a}",
        "debut": "start", "fin": "end",
        "total": "total: {n}",
        "aucune": "no data: refusal log absent or empty over the range",
        "illisible": "unreadable line: {fichier} line {ligne}",
        "fichier_illisible": "unreadable file: {fichier}",
        "date": "refus_gardes: unreadable date (expected YYYY-MM-DD HH:MM): {valeur}",
        "plage": "refus_gardes: empty range (since must precede until)",
    },
}


def _ligne(ligne: str):
    """(heure UTC, garde, décision, cause) d'une ligne qui suit le format 1 (quatre champs) ou le format 2 (cinq : la commande masquée, jamais lue ni imprimée), ou None."""
    champs = ligne.split("\t")
    if len(champs) not in (4, 5):
        return None
    heure, garde, decision, cause = champs[:4]
    if not HEURE.match(heure) or garde not in (*GARDES, *GARDES_RETIREES) or decision not in DECISIONS or len(cause) > CAUSE_MAX or not CAUSE.match(cause):
        return None
    try:
        quand = datetime.strptime(heure, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return quand, garde, decision, cause


def _paris(quand):
    return None if quand is None else quand.astimezone(PARIS).strftime(FORMAT_PARIS)


def compter_refus(dossier, plage) -> dict:
    """Les comptes du journal du dossier de données `dossier` sur `plage` (None, ou (depuis, jusqu_a) : datetimes avec fuseau ou None ; depuis inclus,
    jusqu_a exclu). Rend {"format": 1, "plage": [...], "comptes": [{"garde", "decision", "cause", "n"}], "total": n, "illisibles": [{"fichier", "ligne"}]} ;
    comptes triés par garde puis par compte décroissant ; ligne illisible : numéro d'une ligne, ou None pour un fichier entier."""
    depuis, jusqu_a = plage if plage else (None, None)
    comptes, illisibles = {}, []
    journal = Path(dossier) / "journaux-gardes"
    fichiers = sorted(f for f in journal.iterdir() if FICHIER_MOIS.match(f.name)) if journal.is_dir() else []
    for fichier in fichiers:
        try:
            texte = fichier.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            illisibles.append({"fichier": fichier.name, "ligne": None})
            continue
        lignes = texte.split("\n")
        if lignes and lignes[-1] == "":
            lignes.pop()
        for numero, ligne in enumerate(lignes, 1):
            if ligne.startswith("#"):
                continue
            lue = _ligne(ligne)
            if lue is None:
                illisibles.append({"fichier": fichier.name, "ligne": numero})
                continue
            quand, garde, decision, cause = lue
            if (depuis is not None and quand < depuis) or (jusqu_a is not None and quand >= jusqu_a):
                continue
            cle = (garde, decision, cause)
            comptes[cle] = comptes.get(cle, 0) + 1
    lignes_comptes = [{"garde": g, "decision": d, "cause": c, "n": n} for (g, d, c), n in comptes.items()]
    lignes_comptes.sort(key=lambda r: (r["garde"], -r["n"], r["decision"], r["cause"]))
    return {"format": 1, "plage": [_paris(depuis), _paris(jusqu_a)], "comptes": lignes_comptes, "total": sum(comptes.values()), "illisibles": illisibles}


def formater(resultat: dict, langue: str) -> str:
    """Le texte du dictionnaire de `compter_refus` (aucun calcul)."""
    m = MESSAGES[langue]
    depuis, jusqu_a = resultat["plage"]
    lignes = [m["titre"].format(depuis=depuis or m["debut"], jusqu_a=jusqu_a or m["fin"])]
    if resultat["total"]:
        lignes += [f"{r['garde']} | {r['decision']} | {r['cause']} | {r['n']}" for r in resultat["comptes"]]
        lignes.append(m["total"].format(n=resultat["total"]))
    else:
        lignes.append(m["aucune"])
    for i in resultat["illisibles"]:
        lignes.append(m["illisible"].format(fichier=i["fichier"], ligne=i["ligne"]) if i["ligne"] is not None else m["fichier_illisible"].format(fichier=i["fichier"]))
    return "\n".join(lignes)


def _date(valeur: str):
    return datetime.strptime(valeur, FORMAT_PARIS).replace(tzinfo=PARIS)


def main(argv: list) -> int:
    analyseur = argparse.ArgumentParser(prog="refus_gardes.py", description="Compte le journal des refus des gardes (design D5).")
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
    dossier = args.dossier if args.dossier is not None else lab_paths.data_folder()
    plage = (bornes[0].astimezone(timezone.utc) if bornes[0] else None, bornes[1].astimezone(timezone.utc) if bornes[1] else None)
    resultat = compter_refus(dossier, plage)
    print(json.dumps(resultat, ensure_ascii=False, indent=2) if args.json else formater(resultat, args.language))
    return 1 if resultat["illisibles"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
