#!/usr/bin/env python3
"""PMZilla Lab : écrivain du journal des refus des gardes (change delivery-refusal-logs, design D1 à D4).

Module importé par la garde de session seule (la garde npm n'écrit plus au journal depuis guard-radical-removal, D5), jamais lancé (la garde des tubes est retirée, R-20261204-31). Il ajoute au fichier du mois, dans
`journaux-gardes/` du dossier de données (`lab_paths.data_folder()` seul, jamais une seconde résolution), une ligne de format 1 (quatre champs) ou, depuis guard-r2-postures-out (design D10, décision de l'auteur du 21/12 08:09), de format 2 (cinq champs, la commande refusée masquée) :

    <AAAA-MM-JJTHH:MM:SSZ><tab><garde><tab><décision><tab><cause>[<tab><commande>]

garde : session (npm : lignes anciennes seulement) ; décision : refus ou signalement ; cause : un code d'une liste fermée de la garde (`[A-Za-z0-9]+(-[A-Za-z0-9]+)*`,
40 caractères au plus ; toute autre valeur s'écrit `autre`). La commande est celle de l'appel Bash refusé (garde de session ; garde npm : lignes anciennes), masquée par `masquer_commande` et coupée à 300 caractères. Rien d'autre : ni dossier de travail, ni nom, ni identifiant de session, ni numéro de processus.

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
from pathlib import Path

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


COMMANDE_MAX = 300
_MOTS_AFFECTATION = r"(?:token|password|passwd|pwd|pass|pw|secret|key|auth|credential|cookie)"   # affectation : tout nom qui contient PASS ou PW est masqué (revue d'Argus, D-1)
_VALEUR = r"""(?:(?:Bearer|Basic)[ ]+)?(?:"[^"]*"|'[^']*'|[^\s"']+)"""   # une valeur finit au premier espace hors guillemets, ou à son guillemet fermant
_VALEUR_ENTETE = r"""(?:"[^"]*"|'[^']*'|[^"']+)"""   # un en-tête : toute la valeur, quel que soit le schéma (Bearer, Basic, Token, Digest…), jusqu'au guillemet fermant ou à la fin
_URL = re.compile(r"://[^/\s:@]+:[^/\s@]+@")
_AFFECTATION = re.compile(r"([A-Za-z0-9_.-]*" + _MOTS_AFFECTATION + r"[A-Za-z0-9_.-]*)([ ]*=[ ]*)(" + _VALEUR + r")", re.IGNORECASE)
_EN_TETE = re.compile(r"([A-Za-z0-9_.-]*" + _MOTS_AFFECTATION + r"[A-Za-z0-9_.-]*)([ ]*:[ ]*)" + _VALEUR_ENTETE, re.IGNORECASE)
# clé entre guillemets (JSON, Python), simples ou doubles, éventuellement protégés par une barre oblique inverse : « "password":"x" »
_CLE_CITEE = re.compile(r"""(\\?["'])([A-Za-z0-9_.-]*""" + _MOTS_AFFECTATION + r"""[A-Za-z0-9_.-]*)(\\?["'])([ ]*[:=][ ]*)(\\?"[^"]*?\\?"|'[^']*'|[^\s,}\]"']+)""", re.IGNORECASE)
# curl -u utilisateur:motdepasse, --user utilisateur:motdepasse (la valeur porte une deux-points : « git push -u origin » reste intact)
_UTILISATEUR = re.compile(r"""(?<![A-Za-z0-9_-])(--user[ =]+|-u[ =]*)(?:"[^"]*:[^"]*"|'[^']*:[^']*'|[^\s"':]*:[^\s"']*)""")
_PERSONNEL = re.compile(r"""/(?:Users|home)/[^/\s"']+""")
_OPTION = re.compile(r"(--[A-Za-z0-9_-]*" + _MOTS_AFFECTATION + r"[A-Za-z0-9_-]*)([ ]+)(?!-)" + _VALEUR, re.IGNORECASE)
_PORTEUR = re.compile(r"""\b(Bearer|Basic)([ ]+)[^\s"']+""")
_PREFIXE = re.compile(r"""(?<![A-Za-z0-9])(?:ghp_|gho_|ghs_|ghu_|github_pat_|sk-|xoxb-|xoxp-|AKIA|ATATT)[^\s"']*""")
_SUITE = re.compile(r"[A-Za-z0-9_+=-]{32,}")


def _valeur_masquee(valeur: str) -> str:
    """« *** » ; une valeur citée garde ses guillemets (« "***" », « \"***\" », « '***' »), comme l'écrit D10 (revue d'Argus, N5)."""
    for guillemet in ('\\"', '"', "'"):
        if valeur.startswith(guillemet):
            return guillemet + "***" + guillemet
    return "***"


def _suite_secrete(m) -> str:
    texte = m.group(0)
    return "***" if any(c.isalpha() for c in texte) and any(c.isdigit() for c in texte) else texte


def _masquer_noms(texte: str) -> str:
    """Les noms de la liste des noms sensibles (et de l'extrait voisin), lus à l'exécution comme le fait le crochet pre-commit (`sensitive_names`), remplacés par « *** » ; jamais affichés ni écrits.
    Liste absente : le texte tel quel (limite déclarée, voir `masquer_commande`). Liste illisible ou vide : « *** » seul, jamais la commande (revue d'Argus, N2 et N3) ;
    toute autre exception monte à `masquer_commande`, qui écrit « *** »."""
    import sensitive_names
    try:
        sensitive_names.check_extract_readable()   # extrait voisin présent mais illisible : « *** » seul, jamais la commande (revue d'Argus, N11)
        noms = sensitive_names.load_judged_names()
    except sensitive_names.SensitiveNamesUnavailable as erreur:
        if erreur.reason == "missing":
            return texte
        return "***"
    motifs = sensitive_names.patterns(noms)
    for motif in motifs:
        texte = motif.sub("***", texte)
    texte = sensitive_names.normalize_text(texte)
    for motif in motifs:
        texte = motif.sub("***", texte)
    return texte


def masquer_commande(commande) -> str:
    """La commande prête à écrire (design D10) : tabulations et sauts de ligne remplacés par une espace, puis masquage dans l'ordre (chemin personnel remplacé par ~, adresse, clé entre guillemets, affectation, en-tête de tout schéma, option, curl -u, mot après Bearer ou Basic, préfixe connu,
    longue suite, noms de la liste des noms sensibles), coupe à 300 caractères (le dernier remplacé par « … »). Une exception du masquage donne « *** » seul, jamais la commande brute.
    Limites déclarées : un secret sans aucune de ces formes s'écrit tel quel ; un nom absent de la liste des noms sensibles peut rester (liste absente : aucun nom masqué ; liste illisible ou vide : « *** » seul) ; le fichier est en 0600, hors Git, sur le Mac."""
    try:
        texte = commande if isinstance(commande, str) else str(commande)
        texte = re.sub(r"[\t\r\n]", " ", texte)
        maison = str(Path.home())
        if len(maison) > 1 and maison != os.sep:
            texte = texte.replace(maison, "~")
        texte = _PERSONNEL.sub("~", texte)
        texte = _URL.sub("://***@", texte)
        texte = _CLE_CITEE.sub(lambda m: m.group(1) + m.group(2) + m.group(3) + m.group(4) + _valeur_masquee(m.group(5)), texte)
        texte = _AFFECTATION.sub(lambda m: m.group(1) + m.group(2) + _valeur_masquee(m.group(3)), texte)
        texte = _EN_TETE.sub(lambda m: m.group(1) + m.group(2) + "***", texte)
        texte = _OPTION.sub(lambda m: m.group(1) + m.group(2) + "***", texte)
        texte = _UTILISATEUR.sub(lambda m: m.group(1) + "***", texte)
        texte = _PORTEUR.sub(lambda m: m.group(1) + m.group(2) + "***", texte)
        texte = _PREFIXE.sub("***", texte)
        texte = _SUITE.sub(_suite_secrete, texte)
        texte = _masquer_noms(texte)
        if len(texte) > COMMANDE_MAX:
            texte = texte[:COMMANDE_MAX - 1] + "…"
        return texte
    except Exception:
        return "***"


def commande_de_l_entree(texte):
    """La commande refusée lue dans l'entrée du hook : le `command` d'un appel Bash, sinon « <outil> <chemin> » ; None quand l'entrée ne la donne pas. Rien n'est écrit ici."""
    try:
        donnees = json.loads(texte)
        entree = donnees.get("tool_input") or {}
        if isinstance(entree.get("command"), str):
            return entree["command"]
        outil, chemin = donnees.get("tool_name"), entree.get("file_path")
        if isinstance(outil, str) and isinstance(chemin, str):
            return f"{outil} {chemin}"
    except Exception:
        pass
    return None


def _utc(maintenant):
    if maintenant is None:
        return datetime.now(timezone.utc)
    if maintenant.tzinfo is None:
        return maintenant.replace(tzinfo=timezone.utc)
    return maintenant.astimezone(timezone.utc)


def consigner(garde, decision, cause, commande=None, maintenant=None, dossier=None) -> None:
    """Ajoute une ligne au fichier du mois ; ne rend rien, n'imprime rien, rattrape toute exception (design D4). `commande` : la commande refusée, écrite masquée en cinquième champ (format 2) ; sans elle, la ligne reste de format 1. `dossier` : le dossier de données."""
    try:
        if garde not in GARDES or decision not in DECISIONS:
            return
        heure = _utc(maintenant)
        champs = [heure.strftime(FORMAT_HEURE), garde, decision, cause_valide(cause)]
        if commande is not None:
            champs.append(masquer_commande(commande))
        ligne = "\t".join(champs) + "\n"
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