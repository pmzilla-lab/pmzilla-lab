#!/usr/bin/env python3
"""
La nuit du trunk : la mesure des rouges de la nuit (deux classes, sans juge, sans bissection, sans commit nommé), la configuration, le jour de la nuit et les lignes du matin.
Bibliothèque standard seulement ; lancé sous python3 -I, et ses fonctions peuvent être lues par d'autres outils.

    python3 -I tools/nuit_trunk.py mesure --donnees DATA --jour AAAA-MM-JJ --suites a,b [--connues x,y] [--instables z] [--verte] [--ecrire] [--json]
    python3 -I tools/nuit_trunk.py ligne-matin --donnees DATA --jour AAAA-MM-JJ [--verdict V] [--rouges a,b] [--json]
    python3 -I tools/nuit_trunk.py configuration --jour AAAA-MM-JJ [--fichier F] [--apres EPOQUE] [--json]
    python3 -I tools/nuit_trunk.py jour-de-nuit --instant EPOQUE

Exemple (les lignes du matin d'une nuit, lecture seule ; remplacer DATA par le dossier de données) :

    python3 -I tools/nuit_trunk.py ligne-matin --donnees /tmp/donnees --jour 2026-12-10

Les règles sont des fonctions (mesurer, configuration, lignes_matin) ; les lignes de sortie ne font que les mettre en forme.
La mesure : aucun commit n'est nommé et aucun enregistrement de sélection ni de poussée n'est lu. Pour chaque suite rouge confirmée de la nuit (--suites) : une suite instable (--instables) est comptée à part et n'entre dans aucune classe ;
sinon une suite déjà rouge ou instable à la ligne de preuve lourde précédente (--connues) est « déjà connue » ; sinon elle est « nouvelle ». Une nuit verte se mesure avec --verte (aucune classe).
Sortie : « rouges nouveaux : n », « rouges déjà connus : n », « instables : n » ; avec --json : {"nouvelles": [...], "deja_connues": [...], "instables": n}.
Ligne de nuit/mesure.tsv, dix colonnes : jour, commit (toujours vide), nouveaux, 0, déjà connus, instables, 0, 0, 0, 0 (les positions des anciennes colonnes sont gardées ; les anciennes lignes restent lisibles, leurs colonnes 3 à 5 se lisent sous les nouveaux noms).
Réglages du projet : night_settings.json, à côté de l'outil, lu par night_settings.py (fuseau, heure où commence la nuit, échéance par défaut, fin de la fenêtre après l'échéance) ; « mesure » et « ligne-matin » n'en lisent aucun.
Configuration : le fichier nuit-trunk.conf du dossier de la tâche (lignes « clé=valeur », # et lignes vides ignorés, clés inconnues ignorées) : trunk_echeance (HH:MM, heure du projet, défaut : le réglage deadline ;
sans la clé, une passe lancée après l'heure prend la prochaine échéance) ; une valeur mal formée est une source illisible (configuration).
Données lues et écrites sous DATA (le dossier de données du projet) : nuit/mesure.tsv. Aucune sortie de suite, aucun chemin, aucun nom, aucune carte apprise.
Une source n'est absente que si elle est introuvable : tout autre échec de lecture la rend illisible.

Codes : 0 fait, 1 rien à nommer (aucune donnée), 2 usage, 4 source illisible ou réglages refusés (rien n'est écrit).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import tempfile
import zoneinfo
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import night_settings  # noqa: E402

HEX = re.compile(r"[0-9a-f]{40}")
JOUR = re.compile(r"\d{4}-\d{2}-\d{2}")
ENTIER = re.compile(r"[0-9]+")
HEURE = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")


class Illisible(Exception):
    """Une source illisible ou mal formee : le nom de la source, jamais son contenu."""

    def __init__(self, source):
        super().__init__(source)
        self.source = source


def _settings():
    """The settings of the project; Illisible(place of the first fault) when they are refused."""
    try:
        return night_settings.read()
    except night_settings.SettingsError as error:
        raise Illisible(str(error)) from None


# --- lectures ------------------------------------------------------------------------------------------------------------------------------------

def lire_mesures(chemin):
    """Les lignes de nuit/mesure.tsv, exactement dix colonnes : [{"date", "fautif", "manquees", "malgre", "non_attribue", "instables", "restes", "poussees", "missed_by_reviewer", "revues_vertes"}] ; absent : [] ;
    « ? » dans la seule colonne des poussees : None (poussees inconnues) ; toute autre largeur rend le fichier illisible (aucune migration). Les colonnes 3 (nouveaux), 5 (deja connus) et 6 (instables) portent les comptes de la nuit."""
    chemin = Path(chemin)
    try:
        texte = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        raise Illisible("mesure") from None
    lignes = []
    for brut in texte.splitlines():
        if not brut.strip():
            continue
        champs = brut.split("\t")
        if (len(champs) != 10 or not JOUR.fullmatch(champs[0]) or not (champs[1] == "" or HEX.fullmatch(champs[1])) or not all(ENTIER.fullmatch(c) for c in champs[2:7] + champs[8:])
                or not (champs[7] == "?" or ENTIER.fullmatch(champs[7]))):
            raise Illisible("mesure")
        n = [int(c) for c in champs[2:7]]
        poussees = None if champs[7] == "?" else int(champs[7])
        lignes.append({"date": champs[0], "fautif": champs[1] or None, "manquees": n[0], "malgre": n[1], "non_attribue": n[2], "instables": n[3], "restes": n[4], "poussees": poussees,
                       "missed_by_reviewer": int(champs[8]), "revues_vertes": int(champs[9])})
    return lignes


def _ecrire(chemin, texte):
    """Ecriture atomique, mode 600."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(chemin.parent), prefix=chemin.name + ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texte)
        os.chmod(tmp, 0o600)
        os.replace(tmp, chemin)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# --- le jour de la nuit (la date de la fin de la nuit, dans le fuseau du projet) -------------------------------------------------------------------------------

def jour_de_nuit(instant):
    """AAAA-MM-JJ : a partir de l'heure night_start la date du lendemain, avant celle du jour (heure d'ete ou d'hiver du jour) ; l'instant est en secondes depuis l'epoque."""
    settings = _settings()
    local = datetime.datetime.fromtimestamp(instant, zoneinfo.ZoneInfo(settings["time_zone"]))
    if local.hour >= settings["night_start"]:
        local += datetime.timedelta(days=1)
    return local.date().isoformat()


# --- la configuration --------------------------------------------------------------------------------------------------------------------------

def configuration(fichier, jour, apres=None):
    """{"echeance", "echeance_s", "echeance_par_defaut"} : la cle de la tache et son defaut (le reglage deadline) ; echeance_s est l'instant HH:MM du jour donne, dans le fuseau du projet (heure d'ete ou d'hiver du jour) ;
    echeance_par_defaut : la cle trunk_echeance n'est pas posee (l'appelant peut alors passer au prochain HH:MM quand l'instant est deja passe).
    apres (secondes depuis l'epoque) : echeance_s est la premiere occurrence de HH:MM strictement apres cet instant, au plus tot le jour donne (heure d'ete ou d'hiver du jour vise) ;
    une passe dont le debut tombe entre HH:MM et l'heure late_until a son echeance tout de suite : echeance_s vaut alors apres, jamais le HH:MM du lendemain.
    Fichier introuvable ou sans cle : les defauts ; Illisible("configuration") pour un fichier illisible ou une valeur mal formee (la valeur n'est jamais repetee)."""
    settings = _settings()
    values = {}
    text = ""
    if fichier is not None:
        try:
            text = Path(fichier).read_text(encoding="utf-8")
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            raise Illisible("configuration") from None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() == "trunk_echeance":
            values[key.strip()] = value.strip()
    deadline = settings["deadline"]
    if "trunk_echeance" in values:
        if not HEURE.fullmatch(values["trunk_echeance"]):
            raise Illisible("configuration")
        deadline = values["trunk_echeance"]
    try:
        zone = zoneinfo.ZoneInfo(settings["time_zone"])
        year, month, day = (int(x) for x in jour.split("-"))
        hour, minute = (int(x) for x in deadline.split(":"))
        late_hour, late_minute = (int(x) for x in settings["late_until"].split(":"))
        date = datetime.date(year, month, day)
        while True:
            instant = int(datetime.datetime(date.year, date.month, date.day, hour, minute, tzinfo=zone).timestamp())
            if apres is None or instant > apres:
                break
            date += datetime.timedelta(days=1)
        if apres is not None:
            local = datetime.datetime.fromtimestamp(apres, zone)
            if local.replace(hour=hour, minute=minute, second=0, microsecond=0) < local < local.replace(hour=late_hour, minute=late_minute, second=0, microsecond=0):
                instant = apres
    except (ValueError, OverflowError, zoneinfo.ZoneInfoNotFoundError):
        raise Illisible("configuration") from None
    return {"echeance": deadline, "echeance_s": instant, "echeance_par_defaut": "trunk_echeance" not in values}


# --- la mesure sans juge ------------------------------------------------------------------------------------------------------------------------------

def _sans_doublon(noms):
    return list(dict.fromkeys(noms))


def mesurer(suites=(), connues=(), instables=(), verte=False):
    """Les comptes de la nuit : {"nouvelles", "deja_connues" (listes de suites), "instables" (nombre)} ; aucun commit n'est nomme, aucun fichier n'est lu.
    Une suite instable (rouge au premier lancement, verte au relancement) est comptee a part et n'entre dans aucune classe ; sinon, une suite de connues (rouge ou instable a la ligne de preuve lourde precedente) est deja connue ;
    sinon elle est nouvelle. verte : aucune classe."""
    resultat = {"nouvelles": [], "deja_connues": [], "instables": 0}
    if verte:
        return resultat
    instables_nuit = set(instables)   # les suites rouges au premier lancement et vertes au relancement : comptees a part, dans aucune classe
    resultat["instables"] = len(instables_nuit)
    connues = set(connues)
    for s in _sans_doublon(suites):
        if s in instables_nuit:
            continue
        resultat["deja_connues" if s in connues else "nouvelles"].append(s)
    return resultat


def _write_measure(donnees, jour, r):
    """Remplace la ligne du jour de nuit/mesure.tsv (une ligne par nuit ; une passe sans aucun compte la laisse telle quelle quand elle existe) ; les autres lignes ne bougent pas ; Illisible("mesure") quand le fichier ne se lit pas."""
    path = Path(donnees) / "nuit" / "mesure.tsv"
    lire_mesures(path)   # illisible : code 4 avant toute ecriture
    try:
        raw_lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        raw_lines = []
    except (OSError, ValueError):
        raise Illisible("mesure") from None
    kept = [line for line in raw_lines if line.strip() and not line.startswith(jour + "\t")]
    if not (r["nouvelles"] or r["deja_connues"] or r["instables"]) and len(kept) < len([line for line in raw_lines if line.strip()]):
        return   # une passe verte ou sans suite après une passe rouge de la même nuit n'efface pas ses comptes ; sans ligne du jour, la ligne à zéro s'écrit
    night_line = "\t".join([jour, "", str(len(r["nouvelles"])), "0", str(len(r["deja_connues"])), str(r["instables"]), "0", "0", "0", "0"])
    _ecrire(path, "".join(line + "\n" for line in kept + [night_line]))


# --- les lignes du matin -------------------------------------------------------------------------------------------------------------------------

def lignes_matin(donnees, jour, verdict=None, rouges=()):
    """Les lignes du matin de la nuit du jour ; [] quand rien n'existe pour ce jour ; Illisible(source) pour une source mal formee. Aucune ligne de juge, de bissection, d'action ni de suspension.
    verdict : le verdict de la preuve lourde de la nuit (vert, rouge, impossible, inchangé ; lu par l'appelant) ; rouges : les suites rouges de cette ligne, dites avec le verdict « rouge »."""
    mesures = lire_mesures(Path(donnees) / "nuit" / "mesure.tsv")
    du_jour = [m for m in mesures if m["date"] == jour]
    if not du_jour and verdict is None:
        return []
    lignes = []
    if verdict is not None:
        lignes.append("verdict de la nuit : " + verdict)
        if verdict == "rouge" and rouges:
            lignes.append("suites rouges : " + ", ".join(rouges))
    if du_jour:
        m = du_jour[-1]
        lignes += ["rouges nouveaux : %d" % m["manquees"], "rouges déjà connus : %d" % m["non_attribue"], "instables : %d" % m["instables"]]
    return lignes


# --- la ligne de commande -----------------------------------------------------------------------------------------------------------------------

def _jour(texte):
    if not JOUR.fullmatch(texte):
        raise argparse.ArgumentTypeError("jour attendu : AAAA-MM-JJ")
    return texte


def _epoque(texte):
    if not ENTIER.fullmatch(texte):
        raise argparse.ArgumentTypeError("instant attendu : secondes depuis l'epoque")
    return int(texte)


def _liste(texte):
    return [s for s in texte.split(",") if s]


def _parser():
    p = argparse.ArgumentParser(prog="nuit_trunk.py", description="La nuit du trunk : mesure des rouges de la nuit et lignes du matin.")
    sous = p.add_subparsers(dest="commande", required=True)
    m = sous.add_parser("mesure", help="rouges nouveaux, rouges deja connus, instables (aucun commit nomme)")
    m.add_argument("--donnees", required=True)
    m.add_argument("--jour", required=True, type=_jour)
    m.add_argument("--verte", action="store_true")
    m.add_argument("--suites", default=[], type=_liste)
    m.add_argument("--connues", default=[], type=_liste)
    m.add_argument("--instables", default=[], type=_liste)
    m.add_argument("--ecrire", action="store_true")
    m.add_argument("--json", action="store_true")
    c = sous.add_parser("configuration", help="la cle de configuration de la nuit du trunk et sa valeur")
    c.add_argument("--jour", required=True, type=_jour)
    c.add_argument("--fichier", default=None)
    c.add_argument("--apres", type=_epoque, default=None)
    c.add_argument("--json", action="store_true")
    night_day = sous.add_parser("jour-de-nuit", help="la date de la nuit d'un instant (a partir de l'heure où commence la nuit du projet : le lendemain)")
    night_day.add_argument("--instant", required=True, type=_epoque)
    lm = sous.add_parser("ligne-matin", help="les lignes du matin d'une nuit")
    lm.add_argument("--donnees", required=True)
    lm.add_argument("--jour", required=True, type=_jour)
    lm.add_argument("--verdict", default=None)
    lm.add_argument("--rouges", default=[], type=_liste)
    lm.add_argument("--json", action="store_true")
    return p


def _commande_mesure(a):
    r = mesurer(a.suites, a.connues, a.instables, a.verte)
    if a.ecrire:
        _write_measure(a.donnees, a.jour, r)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    else:
        for ligne in ("rouges nouveaux : %d" % len(r["nouvelles"]), "rouges déjà connus : %d" % len(r["deja_connues"]), "instables : %d" % r["instables"]):
            print(ligne)
    return 0


def _commande_ligne_matin(a):
    lignes = lignes_matin(a.donnees, a.jour, a.verdict, a.rouges)
    if a.json:
        print(json.dumps(lignes, ensure_ascii=False))
    else:
        for ligne in lignes:
            print(ligne)
    return 0 if lignes else 1


def _commande_configuration(a):
    c = configuration(a.fichier, a.jour, a.apres)
    if a.json:
        print(json.dumps(c, ensure_ascii=False))
    else:
        print("échéance : %s" % c["echeance"])
    return 0


def _commande_jour_de_nuit(a):
    print(jour_de_nuit(a.instant))
    return 0


COMMANDES = {"mesure": _commande_mesure, "ligne-matin": _commande_ligne_matin, "configuration": _commande_configuration, "jour-de-nuit": _commande_jour_de_nuit}


def main(argv=None):
    parser = _parser()
    a = parser.parse_args(argv)   # une erreur d'usage sort avec le code 2
    try:
        return COMMANDES[a.commande](a)
    except Illisible as e:
        print("nuit_trunk : source illisible (%s)" % e.source, file=sys.stderr)
        return 4
    except OSError:
        print("nuit_trunk : écriture ou lecture impossible", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())