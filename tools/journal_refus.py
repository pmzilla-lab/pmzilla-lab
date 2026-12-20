#!/usr/bin/env python3
"""PMZilla Lab : écrivain du journal des refus des gardes (change delivery-refusal-logs, design D1 à D4).

Module importé par les deux gardes de session (garde de session, garde npm), jamais lancé (la garde des tubes est retirée, R-20261204-31). Il ajoute au fichier du mois, dans
`journaux-gardes/` du dossier de données (`lab_paths.data_folder()` seul, jamais une seconde résolution), une ligne de format 1 :

    <AAAA-MM-JJTHH:MM:SSZ><tab><garde><tab><décision><tab><cause>

garde : session ou npm ; décision : refus ou signalement ; cause : un code d'une liste fermée de la garde (`[A-Za-z0-9]+(-[A-Za-z0-9]+)*`,
40 caractères au plus ; toute autre valeur s'écrit `autre`). Rien d'autre : ni commande, ni chemin, ni nom, ni identifiant de session.

`consigner` s'exécute après le verdict et sa sortie, ajoute la ligne en un seul `write`, sans verrou, sans réseau, sans commande lancée, rattrape toute
exception et n'imprime rien : un échec d'écriture ne change jamais un verdict. Il crée `journaux-gardes/` (0700) quand le dossier de données existe, jamais le
dossier de données, crée le fichier du mois en 0600 et ne supprime aucun fichier : l'auteur retire à la main les mois anciens s'il le veut.

Remplace : rien (les refus des gardes ne se connaissaient que par le registre). Retrait : permanent tant que les gardes existent ; revu au premier
désherbage après la refonte de la livraison. Le lecteur est un outil à part, lancé à la main (design D5).
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

# Sous `python3 -I`, Python n'ajoute pas le dossier du script à sys.path : le dossier de ce fichier, liens suivis, passe en tête avant l'import du module
# voisin (jamais le dossier courant). Remplace : rien. Retrait : permanent.
_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)

import lab_paths  # noqa: E402

GARDES = ("session", "npm")
GARDES_RETIREES = ("tubes",)   # la garde des tubes est retirée (R-20261204-31) : plus écrite ; ses lignes déjà écrites restent lisibles par le lecteur des refus. Remplace : "tubes" dans GARDES. Retrait : au retrait du journal des refus.
DECISIONS = ("refus", "signalement")
CAUSE = re.compile(r"[A-Za-z0-9]+(-[A-Za-z0-9]+)*")
CAUSE_MAX = 40
DOSSIER_JOURNAL = "journaux-gardes"
FORMAT_HEURE = "%Y-%m-%dT%H:%M:%SZ"


def cause_valide(cause) -> str:
    """La cause si elle suit le motif et la longueur de D1, sinon `autre`."""
    if isinstance(cause, str) and len(cause) <= CAUSE_MAX and CAUSE.fullmatch(cause):
        return cause
    return "autre"


def entree_de_session(texte) -> bool:
    """Vrai quand l'entrée du hook est un objet JSON portant un `hook_event_name` et un `session_id` chaînes, comme Claude Code l'envoie (D4).
    Les valeurs ne sont ni gardées ni écrites."""
    try:
        donnees = json.loads(texte)
        return isinstance(donnees, dict) and isinstance(donnees.get("hook_event_name"), str) and isinstance(donnees.get("session_id"), str)
    except Exception:
        return False


def _utc(maintenant):
    if maintenant is None:
        return datetime.now(timezone.utc)
    if maintenant.tzinfo is None:
        return maintenant.replace(tzinfo=timezone.utc)
    return maintenant.astimezone(timezone.utc)


def consigner(garde, decision, cause, maintenant=None, dossier=None) -> None:
    """Ajoute une ligne au fichier du mois ; ne rend rien, n'imprime rien, rattrape toute exception (design D4). `dossier` : le dossier de données."""
    try:
        if garde not in GARDES or decision not in DECISIONS:
            return
        heure = _utc(maintenant)
        ligne = "\t".join((heure.strftime(FORMAT_HEURE), garde, decision, cause_valide(cause))) + "\n"
        donnees = lab_paths.data_folder() if dossier is None else dossier
        if not os.path.isdir(donnees):
            return
        journal = os.path.join(donnees, DOSSIER_JOURNAL)
        if not os.path.isdir(journal):
            os.mkdir(journal, 0o700)
        fichier = os.path.join(journal, f"refus-gardes-{heure.strftime('%Y-%m')}.tsv")
        descripteur = os.open(fichier, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(descripteur, ligne.encode("utf-8"))
        finally:
            os.close(descripteur)
    except Exception:   # tout échec d'écriture reste muet : le verdict de la garde ne change jamais
        return
