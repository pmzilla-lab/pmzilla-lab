#!/usr/bin/env python3
"""
PMZilla Lab : les deux mesures du programme « Réduire les gestes de l'auteur » (change reduire-gestes-auteur-mesure, design D1 à D7).

    python3 -I tools/mesures_auteur.py bilan
    python3 -I tools/mesures_auteur.py bilan --jour 2026-12-05 --json --language en

M2, le délai spec -> production : pour chaque fusion de besoin sur main (premier parent, sujet « Merge branch '<branche>' », branche commençant par feat/, fix/, test/ ou chore/),
du début de son change (la date d'auteur du plus ancien commit qui ajoute openspec/changes/<change>/proposal.md) à l'heure de commit de la fusion ; pour une fusion qui apporte
l'archive du change, du même début à cette fusion. `bilan` ajoute UNE ligne JSON par fusion manquante au journal `mesures/livraison.jsonl` du dossier de données du lab (hors Git,
propriétaire seul) : format 1, sommet, heure (UTC), type, change, besoin_h, change_archive, change_h ; jamais un nom de branche ni de personne. Un sommet déjà écrit ne l'est pas deux
fois ; les lignes de plus d'un an sont retirées à l'écriture. `bilan` rattrape sa fenêtre avant d'imprimer (la sous-commande `consigner` est retirée : aucun appelant, D7).

M1, les gestes de l'auteur d'un jour de Paris (`gestes_du_jour`) : les journaux train-fin-<AAAAMMJJ-HHMMSS>.log du dossier des étapes du lab, pour le jour, triés dans l'ordre essai (« code 0 (essai) »),
automatique (une ligne du rapport fusions-auto.md porte la minute du début du journal ou la minute d'avant), auteur (tous les autres) ; les trains de l'auteur (plus de règle lue : la ligne « train manuel car » n'existe plus, `regles` reste vide) ; les journaux qui portent « (o/n) » (questions) ; les scripts d'étape (<nom>.zsh) comptés une
fois par leur journal <nom>-<AAAA-MM-JJ>.log ou leur date de modification ; les fichiers de réponses <AAAA-MM-JJ>-reponses-*.md du dossier des décisions et de son archive mensuelle.

`bilan_matin(jour)` rend les trois parties du résumé du matin pour la nuit qui suit le jour `jour` (les gestes sont ceux de `jour`, les fusions celles de `jour` à l'heure de la
veille au lendemain à la même heure, le délai celui des 14 jours qui finissent là) ; le résumé du matin l'appelle avec la veille de son jour. Chaque partie dit son état : ok,
none (délai) ou unknown ; une source illisible donne unknown sans arrêt. Lecture seule, sauf `rattraper=True` qui écrit les lignes manquantes du journal de mesure (la ligne de
commande `bilan` seule le demande).

Codes de sortie : bilan 0 imprimé, 1 imprimé avec une source illisible, 2 usage.

Phrases clés : voir tools/mesures_auteur_messages.py (design D4 et D7).

Remplace : le comptage à la main des gestes de l'auteur et le calcul du délai spec -> production (change reduire-gestes-auteur, « Objective and criteria »). Retrait : avec le programme
« Réduire les gestes de l'auteur » quand ses deux mesures cessent d'être lues.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import fcntl
import json
import math
import os
import re
import statistics
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import delais_livraison  # noqa: E402
import lab_paths  # noqa: E402
from messages import Messages, add_language_option, check_catalogs  # noqa: E402,F401
from mesures_auteur_messages import CATALOGS  # noqa: E402

FORMAT = 1
DOSSIER = "mesures"
FICHIER = "livraison.jsonl"
VERROU = "livraison.lock"
GARDE_JOURS = 365
FENETRE_JOURS = 14
FUSEAU = ZoneInfo("Europe/Paris")
HEURE_VEILLE = "05:00"   # l'heure de la veille du matin (HEURE_DUE de tools/watch.sh) : la nuit d'un jour finit là
HEX40 = re.compile(r"[0-9a-f]{40}")
JOUR_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
HEURE_ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
ARCHIVE = re.compile(r"^openspec/changes/archive/\d{4}-\d{2}-\d{2}-([^/]+)/proposal\.md$")
NOM_JOURNAL_TRAIN = re.compile(r"^train-fin-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})\.log$")
NOM_JOURNAL_G6 = re.compile(r"^(.+)-(\d{4}-\d{2}-\d{2})\.log$")
NOM_REPONSES = re.compile(r"^(\d{4}-\d{2}-\d{2})-reponses-.+\.md$")
LIGNE_RAPPORT = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})", re.MULTILINE)
SOMMETS_RAPPORT = re.compile(r"\|\s*([0-9a-f]{12})\s*->\s*([0-9a-f]{12})\s*\|")
FIN_DU_TRAIN = re.compile(r"fin du train : code (\d+) \(([^)]*)\)")


class MesureImpossible(Exception):
    """Une lecture ou une écriture a échoué ; `kind` : git, journal, etapes (le type seulement, jamais le texte d'origine)."""

    def __init__(self, kind="git"):
        super().__init__(kind)
        self.kind = kind


# --- statistiques et bloc à coller (purs) ----------------------------------------------------------------------------------------

def resume(valeurs):
    """{median, p90, n} d'une liste d'heures (médiane et 90e centile au rang le plus proche, une décimale), None sans valeur."""
    v = sorted(valeurs)
    if not v:
        return None
    return {"median": round(statistics.median(v), 1), "p90": round(v[math.ceil(0.9 * len(v)) - 1], 1), "n": len(v)}


# --- M1 : les gestes d'un jour de Paris -------------------------------------------------------------------------------------------

def compter_gestes(jour, journaux, rapport, scripts, logs_g6, reponses):
    """Les gestes de `jour` (date) par la méthode de D3. `journaux` : {nom: texte} des journaux de train ; `rapport` : texte de fusions-auto.md ; `scripts` : {nom: date de
    modification ISO} ; `logs_g6` et `reponses` : listes de noms de fichiers. Rien de nominatif : les règles sont des étiquettes fermées du train."""
    iso = jour.isoformat()
    minutes_auto = {f"{d} {h}" for d, h in LIGNE_RAPPORT.findall(rapport or "")}
    trains, questions, details = 0, 0, []
    for nom in sorted(journaux):
        m = NOM_JOURNAL_TRAIN.match(nom)
        if not m or f"{m.group(1)}-{m.group(2)}-{m.group(3)}" != iso:
            continue
        texte = journaux[nom]
        if "code 0 (essai)" in texte:
            continue
        debut = dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)))
        avant = debut - dt.timedelta(minutes=1)
        if debut.strftime("%Y-%m-%d %H:%M") in minutes_auto or avant.strftime("%Y-%m-%d %H:%M") in minutes_auto:
            continue
        trains += 1
        fin = FIN_DU_TRAIN.search(texte)
        if "(o/n)" in texte:
            questions += 1
        details.append({"code": int(fin.group(1)) if fin else None, "sens": fin.group(2) if fin else "en cours", "regles": []})
    avec_journal = {m.group(1) for m in (NOM_JOURNAL_G6.match(n) for n in logs_g6) if m and m.group(2) == iso}
    noms = {n for n, date_modif in scripts.items() if date_modif == iso or n in avec_journal}
    n_reponses = sum(1 for n in reponses if (m := NOM_REPONSES.match(n)) and m.group(1) == iso)
    return {"day": iso, "trains": trains, "questions": questions, "scripts": len(noms), "reponses": n_reponses,
            "total": trains + questions + len(noms) + n_reponses,
            "regles": [], "details": details}


def dossier_des_etapes():
    return lab_paths.lab_folder(lab_paths.content_root()) / "etapes"


def gestes_du_jour(jour, etapes=None):
    """compter_gestes sur le dossier des étapes (par défaut celui du lab) ; MesureImpossible('etapes') quand il est illisible."""
    etapes = Path(etapes) if etapes is not None else dossier_des_etapes()
    try:
        noms = sorted(p.name for p in etapes.iterdir())
        journaux = {n: (etapes / n).read_text(encoding="utf-8", errors="replace") for n in noms if NOM_JOURNAL_TRAIN.match(n)}
        rapport = (etapes / "fusions-auto.md").read_text(encoding="utf-8", errors="replace") if "fusions-auto.md" in noms else ""
        scripts = {n[:-4]: dt.datetime.fromtimestamp((etapes / n).stat().st_mtime, FUSEAU).date().isoformat() for n in noms if n.endswith(".zsh")}
        logs_g6 = [n for n in noms if NOM_JOURNAL_G6.match(n)]
        reponses = []
        decisions = etapes / "decisions"
        if decisions.is_dir():
            reponses += [p.name for p in decisions.iterdir() if p.is_file()]
            archive = decisions / "archive"
            if archive.is_dir():
                for mois in archive.iterdir():
                    if mois.is_dir():
                        reponses += [p.name for p in mois.iterdir() if p.is_file()]
    except OSError:
        raise MesureImpossible("etapes") from None
    return compter_gestes(jour, journaux, rapport, scripts, logs_g6, reponses)


# --- M2 : le délai de chaque fusion ----------------------------------------------------------------------------------------------

def _git(ws, *args):
    code, sortie = delais_livraison.git(ws, *args)
    if code != 0:
        raise MesureImpossible("git")
    return sortie


def _heures(debut, fin):
    return round((fin - debut) / 3600, 1)


def _debut(ws, rev, change, cache):
    """La date d'auteur du plus ancien commit atteignable depuis `rev` qui ajoute la proposition du change ; None sans un tel commit."""
    if change not in cache:
        sortie = _git(ws, "log", rev, "--no-renames", "--diff-filter=A", "--format=%at", "--", f"openspec/changes/{change}/proposal.md")
        dates = [int(x) for x in sortie.split() if x.isdigit()]
        cache[change] = min(dates) if dates else None
    return cache[change]


def _fusions_de_la_plage(ws, de, a):
    sortie = _git(ws, "log", f"{de}..{a}", "--first-parent", "--format=%H%x1f%ct%x1f%P%x1f%s")
    trouvees = []
    for ligne in sortie.splitlines():
        champs = ligne.split("\x1f", 3)
        if len(champs) != 4 or not champs[1].isdigit():
            continue
        parents = champs[2].split()
        m = delais_livraison.BRANCHE_DE_FUSION.match(champs[3])
        if len(parents) >= 2 and m and m.group(1).startswith(delais_livraison.TYPES_DE_CODE):
            trouvees.append((champs[0], int(champs[1]), parents[0], parents[1], m.group(1)))
    return trouvees


def _mesurer(ws, rev, fusions):
    """Les lignes de mesure des fusions données (tuples de delais_livraison._fusions_de_code) : D1."""
    if not fusions:
        return []
    specs = delais_livraison._fusions_de_specs(ws)
    cache, lignes = {}, []
    for sommet, heure, premier, _second, branche in fusions:
        try:
            change = delais_livraison._change_de_la_fusion(ws, premier, sommet, branche, specs)
        except delais_livraison.DelaisImpossible:
            raise MesureImpossible("git") from None
        ajoutes = _git(ws, "diff", "--name-only", "--diff-filter=A", "--no-renames", premier, sommet).splitlines()
        archives = [m.group(1) for m in (ARCHIVE.match(c.strip()) for c in ajoutes) if m]
        archive = archives[0] if len(archives) == 1 else None
        debut = _debut(ws, rev, change, cache) if change else None
        if change and debut is None:
            change = None
        besoin = None
        if change and debut is not None:
            suivi = archive == change and _git_existe(ws, f"{premier}:openspec/changes/{change}/proposal.md")
            besoin = None if suivi else _heures(debut, heure)
        debut_archive = _debut(ws, rev, archive, cache) if archive else None
        lignes.append({"sommet": sommet, "heure_ts": heure, "type": branche.split("/", 1)[0], "change": change, "besoin_h": besoin,
                       "change_archive": archive if debut_archive is not None else None,
                       "change_h": _heures(debut_archive, heure) if debut_archive is not None else None})
    return lignes


def _git_existe(ws, objet):
    code, _ = delais_livraison.git(ws, "cat-file", "-e", objet)
    return code == 0


def chemin_du_journal():
    return lab_paths.data_folder() / DOSSIER / FICHIER


def _secondes(heure):
    return calendar.timegm(time.strptime(heure, "%Y-%m-%dT%H:%M:%SZ"))


def lire_journal(chemin=None):
    """Les lignes du journal de mesure ; [] s'il n'existe pas ; MesureImpossible('journal') quand il est illisible."""
    chemin = chemin or chemin_du_journal()
    if not chemin.exists():
        return []
    lignes = []
    try:
        for brut in chemin.read_text(encoding="utf-8").splitlines():
            if not brut.strip():
                continue
            objet = json.loads(brut)
            if not isinstance(objet, dict) or not HEX40.fullmatch(str(objet.get("sommet", ""))) or not HEURE_ISO.fullmatch(str(objet.get("heure", ""))):
                raise ValueError
            lignes.append(objet)
    except (OSError, ValueError):
        raise MesureImpossible("journal") from None
    return lignes


def _ecrire(nouvelles, maintenant):
    """Ajoute les lignes (sommets nouveaux seulement), retire celles de plus d'un an, remplace le fichier de façon atomique sous verrou. Rend le nombre de lignes ajoutées."""
    chemin = chemin_du_journal()
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(chemin.parent, 0o700)
        with open(chemin.parent / VERROU, "a") as verrou:
            fcntl.flock(verrou, fcntl.LOCK_EX)
            existantes = lire_journal(chemin)
            connus = {x["sommet"] for x in existantes}
            ajoutees = [x for x in nouvelles if x["sommet"] not in connus]
            limite = maintenant - GARDE_JOURS * 86400
            gardees = [x for x in existantes + ajoutees if _secondes(x["heure"]) >= limite]
            if not ajoutees and len(gardees) == len(existantes):
                return 0
            temporaire = chemin.with_name(f".{FICHIER}.{os.getpid()}.tmp")
            descripteur = os.open(temporaire, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(descripteur, "w", encoding="utf-8") as f:
                for x in gardees:
                    f.write(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n")
            os.replace(temporaire, chemin)
            return len(ajoutees)
    except OSError:
        raise MesureImpossible("journal") from None


def _ligne_du_journal(m):
    return {"format": FORMAT, "sommet": m["sommet"], "heure": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(m["heure_ts"])), "type": m["type"],
            "change": m["change"], "besoin_h": m["besoin_h"], "change_archive": m["change_archive"], "change_h": m["change_h"]}


# --- le bilan du matin ------------------------------------------------------------------------------------------------------------

def _paris(jour, heure_minute):
    h, m = (int(x) for x in heure_minute.split(":"))
    return dt.datetime(jour.year, jour.month, jour.day, h, m, tzinfo=FUSEAU)


def _lire_rapport(etapes):
    try:
        return (Path(etapes) / "fusions-auto.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _fusions_automatiques(ws, rapport):
    """L'ensemble des sommets complets que les lignes du rapport des fusions automatiques ont apportés à main (de main_avant à main_apres)."""
    sommets = set()
    for avant, apres in SOMMETS_RAPPORT.findall(rapport)[-200:]:
        code, sortie = delais_livraison.git(ws, "rev-list", "--first-parent", f"{avant}..{apres}")
        if code == 0:
            sommets.update(sortie.split())
    return sommets


def _partie_fusions(ws, etapes, debut, fin):
    try:
        fusions = delais_livraison._fusions_de_code(ws, (debut, fin))
        auto = _fusions_automatiques(ws, _lire_rapport(etapes)) if fusions else set()
    except (MesureImpossible, delais_livraison.DelaisImpossible):
        return {"state": "unknown"}
    items = [{"time": dt.datetime.fromtimestamp(f[1], FUSEAU).strftime("%H:%M"), "branch": f[4], "mode": "auto" if f[0] in auto else "author", "_t": f[1]}
             for f in fusions]
    items.sort(key=lambda i: i["_t"])
    for i in items:
        del i["_t"]
    n_auto = sum(1 for i in items if i["mode"] == "auto")
    return {"state": "ok", "n": len(items), "auto": n_auto, "author": len(items) - n_auto, "items": items}


def _partie_delai(lignes, debut, fin):
    gardees = [x for x in lignes if debut.timestamp() < _secondes(x["heure"]) <= fin.timestamp()]
    besoin = resume([x["besoin_h"] for x in gardees if isinstance(x.get("besoin_h"), (int, float))])
    change = resume([x["change_h"] for x in gardees if isinstance(x.get("change_h"), (int, float))])
    if besoin is None and change is None:
        return {"state": "none"}
    return {"state": "ok", "need": besoin, "change": change}


def _partie_gestes(jour, etapes):
    try:
        g = gestes_du_jour(jour, etapes)
    except MesureImpossible:
        return {"state": "unknown", "day": jour.isoformat()}
    return {"state": "ok", "day": g["day"], "total": g["total"], "trains": g["trains"], "questions": g["questions"], "scripts": g["scripts"],
            "answers": g["reponses"], "rules": [[r, n] for r, n in g["regles"]]}


def bilan_matin(jour, rattraper=False, ws=None, etapes=None, veille=None, maintenant=None):
    """Les trois parties du résumé du matin pour la nuit qui suit `jour` (voir la docstring du module). Les paramètres nuls prennent leur valeur réelle."""
    maintenant = time.time() if maintenant is None else maintenant
    try:
        ws = Path(ws) if ws is not None else lab_paths.content_root()
        etapes = Path(etapes) if etapes is not None else lab_paths.lab_folder(ws) / "etapes"
    except lab_paths.LabPathsError:
        return {"jour": jour.isoformat(), "merges": {"state": "unknown"}, "delay": {"state": "unknown"},
                "gestures": {"state": "unknown", "day": jour.isoformat()}}
    if veille is None:
        veille = HEURE_VEILLE
    suivant = jour + dt.timedelta(days=1)
    bilan = {"jour": jour.isoformat()}
    if veille is None:
        bilan["merges"], fin, debut = {"state": "unknown"}, None, None
    else:
        debut, fin = _paris(jour, veille), _paris(suivant, veille)
        bilan["merges"] = _partie_fusions(ws, etapes, debut, fin)
    if fin is None:
        bilan["delay"] = {"state": "unknown"}
    else:
        depart = fin - dt.timedelta(days=FENETRE_JOURS)
        try:
            if rattraper:
                _rattraper(ws, depart, fin, maintenant)
            bilan["delay"] = _partie_delai(lire_journal(), depart, fin)
        except MesureImpossible:
            bilan["delay"] = {"state": "unknown"}
    bilan["gestures"] = _partie_gestes(jour, etapes)
    return bilan


def _rattraper(ws, depart, fin, maintenant):
    """Écrit les lignes manquantes des fusions de la fenêtre (une fusion faite hors train n'a pas de ligne)."""
    fusions = delais_livraison._fusions_de_code(ws, (depart, fin))
    connus = {x["sommet"] for x in lire_journal()}
    manquantes = [f for f in fusions if f[0] not in connus]
    if manquantes:
        _ecrire([_ligne_du_journal(m) for m in _mesurer(ws, "refs/heads/main", manquantes)], maintenant)


# --- les lignes imprimées (une seule mise en forme, celle du bilan et du résumé du matin) ---------------------------------------

def lignes_bilan(bilan, t, notification=False):
    """Les lignes des trois parties. `notification` : des comptes seulement, jamais un nom de branche ni une règle."""
    sortie = []
    m = bilan["merges"]
    if m["state"] != "ok":
        sortie.append(t("merges_unknown"))
    else:
        sortie.append(t("merges", n=m["n"], a=m["auto"], m=m["author"]))
        if not notification:
            for i in m["items"]:
                sortie.append(t("merge_item", time=i["time"], branch=i["branch"], mode=t("mode_auto" if i["mode"] == "auto" else "mode_author")))
    d = bilan["delay"]
    if d["state"] == "ok":
        def partie(x):
            return t("delay_part", median=x["median"], p90=x["p90"], n=x["n"]) if x else t("delay_part_none")
        sortie.append(t("delay", need=partie(d["need"]), change=partie(d["change"])))
    else:
        sortie.append(t("delay_none") if d["state"] == "none" else t("delay_unknown"))
    g = bilan["gestures"]
    if g["state"] != "ok":
        sortie.append(t("gestures_unknown", day=g["day"]))
    else:
        sortie.append(t("gestures", day=g["day"], total=g["total"], trains=g["trains"], questions=g["questions"], scripts=g["scripts"], answers=g["answers"]))
        if not notification:
            for regle, n in g["rules"]:
                sortie.append(t("gesture_rule", n=n, rule=regle))
    return sortie


# --- ligne de commande -------------------------------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(prog="mesures_auteur.py", description="Mesures du programme « Réduire les gestes de l'auteur ».")
    sous = parser.add_subparsers(dest="commande", required=True)
    b = sous.add_parser("bilan", help="imprime les trois parties du résumé du matin pour un jour")
    b.add_argument("--jour")
    b.add_argument("--json", action="store_true")
    add_language_option(b)
    args = parser.parse_args(argv)
    t = Messages(CATALOGS, args.language)
    if args.jour is None:
        jour = dt.datetime.now(FUSEAU).date() - dt.timedelta(days=1)
    else:
        try:
            if not JOUR_ISO.fullmatch(args.jour):
                raise ValueError
            jour = dt.date.fromisoformat(args.jour)
        except ValueError:
            print(t("invalid_day"), file=sys.stderr)
            return 2
    bilan = bilan_matin(jour, rattraper=True)
    if args.json:
        print(json.dumps(bilan, ensure_ascii=False, indent=2))
    else:
        for ligne in lignes_bilan(bilan, t):
            print(ligne)
    inconnu = any(bilan[k]["state"] == "unknown" for k in ("merges", "delay", "gestures"))
    return 1 if inconnu else 0


if __name__ == "__main__":
    sys.exit(main())
