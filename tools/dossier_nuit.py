#!/usr/bin/env python3
"""
Assemble, en lecture seule, le fichier de nuit : ce que la nuit a fait, en Markdown sur la sortie standard.

    python3 -I tools/dossier_nuit.py [--depuis "AAAA-MM-JJ HH:MM"] [--jusqu-a "AAAA-MM-JJ HH:MM"] [--sortie <fichier hors dépôt>] [--language fr|en]

Exemple (la nuit du 26 au 27 novembre, sur la sortie standard ; jamais par uv : l'outil n'a pas d'en-tête de dépendances) :

    python3 -I tools/dossier_nuit.py --depuis "2026-11-26 22:00" --jusqu-a "2026-11-27 07:00"

Réglages du projet : night_settings.json, à côté de l'outil, lu par night_settings.py (fuseau et son nom affiché, heure où commence la nuit, phases d'une preuve verte, préfixes des branches de
code, jours par voie, cible du chemin de poussée, emplacements des fichiers lus, deux notes par langue). Les heures sont celles du fuseau du projet ; la plage est « depuis inclus, jusqu-a
exclu ». Par défaut : de l'heure où commence la nuit (la dernière avant maintenant) à maintenant.

Deux modules compagnons, donnés par le projet à côté de l'outil :
  backlog        voie_de_branche(ws, branche) : le nom de la voie d'une branche, ou None ;
  echappements   lignes_matin(donnees, jour, racine, configuration, (debut, fin)) : la liste des lignes apprises ; exception Illisible, avec son attribut source.
Lancé comme commande, un compagnon absent ou illisible arrête l'outil (code 4) avant la lecture des réglages ; importé par un autre module, il lève ImportError.

Huit sections :
  fusions        les fusions de main (git log --merges --first-parent de refs/heads/main) dont l'heure tombe dans la plage ;
  preuves        les preuves complètes du conteneur par nuit (rapports par passage rapport-*.txt : début, code, phases ; un rapport est vert quand les phases du réglage proof_phases sont vertes et le code 0,
                 rouge sur un code non nul ou une phase rouge, autre sinon ; la nuit d'un rapport est le jour de l'heure de début de nuit qui la précède) ;
  livraisons     par agent, la part de ses livraisons reprises par la revue : le fichier des livraisons, que la session tient ;
  mesures        les worktrees ouverts et leur âge en jours (date d'auteur du premier commit propre à la branche ; la voie vient du compagnon backlog, sinon « voie non lue » ; un besoin plus vieux que les jours de sa
                 voie est proposé au redécoupage, sans blocage ; l'arbre run/ n'est pas un worktree ouvert), et, par fusion de main, l'écart premier -> dernier commit propre en date d'auteur (temps écoulé, pas une charge) ;
  délais         par fusion de code de la plage, la fusion de la spec de son change, son premier commit propre et sa fusion, les trois délais en heures avec une décimale (un délai négatif garde son signe), les
                 médianes, le nombre de fusions sans change rattaché ; le calcul est celui de tools/delais_livraison.py ; Git en échec : section impossible et code 1 ;
  nuit du trunk  la nuit du jour de la fin de la plage, lue dans le dossier de données (nuit/mesure.tsv) et dans la dernière ligne de la preuve lourde dont la fin tombe dans la plage : verdict, suites rouges et les
                 comptes de la mesure (nuit_trunk.lignes_matin), puis les lignes du compagnon echappements ; une ligne fausse de la preuve lourde qui peut être de la plage rend la section illisible, sans verdict ;
  chemin de poussée   la durée du chemin de poussée sur les sept jours finissant au jour de la fin de la plage : par relevé <arbre>.json, la durée du passage, plus, quand le journal des poussées porte une ligne de
                 cause « poussee » pour l'arbre, la durée de l'enveloppe (huitième champ) ; médiane, maximum et part au-delà de la cible arrondis à la moitié supérieure ; un relevé de tout verdict compte ;
  départ         les 7 derniers jours avant la fin de la plage, reconstitués de Git : les fusions de main et l'écart premier -> dernier commit propre.

Format du fichier des livraisons (format 1) : UTF-8, une livraison par ligne, quatre champs séparés par une tabulation :
    AAAA-MM-JJ <TAB> agent <TAB> branche <TAB> revue
  - date : le jour de la livraison ; une ligne entre quand son jour est après le jour de --depuis et au plus le jour de --jusqu-a (deux fichiers de nuit consécutifs ne comptent jamais deux fois un même jour) ;
  - agent : un rôle en minuscules, chiffres et tirets, jamais un nom de personne, 40 caractères au plus ;
  - branche : sans espace ; sert à la trace du fichier, jamais écrite dans la sortie ;
  - revue : `faite` (la revue a laissé la livraison telle quelle) ou `reprise` (la revue l'a reprise, corrigée ou refaite).
  Les lignes vides et celles qui commencent par `#` sont ignorées. Une ligne mal formée est ignorée, signalée par son numéro (jamais son contenu) et fait sortir avec le code 1.

Une source n'est absente que si elle est introuvable (« aucune donnée », le code ne change pas) ; tout autre échec de lecture est dit dans la section, le reste est produit, et le code est 1.
Les clés de ticket sont remplacées par [clé] (TICKET). Aucun nom de personne ni d'équipe n'est lu ni écrit.

Aucun outil n'importe celui-ci. Il n'ouvre aucun réseau, n'appelle aucune base, et n'écrit rien d'autre que le fichier --sortie : ce fichier doit être hors de tout dépôt Git (son dossier existe
déjà, il n'est pas un dossier, un lien symbolique est suivi) ; avec --sortie, la sortie standard reste vide.

Codes de sortie : 0 fichier produit, sources lisibles ; 1 fichier produit, au moins une source illisible, une ligne de livraison mal formée ou une section impossible à calculer ; 2 usage (date
invalide, plage vide, --sortie refusé) ; 4 aucun fichier possible (compagnon ou réglages refusés, dossiers du projet introuvables, Git en échec, écriture de --sortie impossible).
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import importlib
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
import lab_paths  # noqa: E402
import delais_livraison  # noqa: E402
import night_settings  # noqa: E402
import nuit_trunk  # noqa: E402
from dossier_nuit_messages import CATALOGS  # noqa: E402
from messages import Messages, add_language_option  # noqa: E402

MISSING_COMPANION = None
backlog = echappements = None
for _name in ("backlog", "echappements"):
    try:
        globals()[_name] = importlib.import_module(_name)
    except Exception:   # absent, unreadable or failing to load
        if __name__ != "__main__":
            raise
        MISSING_COMPANION = _name
        break

REVUES_LIVRAISON = ("faite", "reprise")
AGENT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
AGENT_MAX = 40
JOUR = re.compile(r"\d{4}-\d{2}-\d{2}")
TICKET = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")     # une clé de ticket ne passe pas par le dossier
FORMATS_HEURE = ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M")
VERDICTS = ("vert", "rouge", "impossible", "inchangé")
GIT_FUSIONS_FORMAT = "--format=%H%x1f%ct%x1f%s"


class Impossible(Exception):
    pass


class Usage(Exception):
    def __init__(self, cle, **champs):
        super().__init__(cle)
        self.cle, self.champs = cle, champs


class HeavyProofUnreadable(Exception):
    pass


def _settings():
    """The settings of the project; main refuses them before any section is computed."""
    return night_settings.read()


def _zone():
    return ZoneInfo(_settings()["time_zone"])


def _files(base, key):
    return base / _settings()["files"][key]


def masque(texte):
    return TICKET.sub("[clé]", texte)


def local_text(ts):
    return dt.datetime.fromtimestamp(ts, _zone()).strftime("%Y-%m-%d %H:%M")


def lire_heure(texte):
    """Le datetime du fuseau du projet d'un texte `AAAA-MM-JJ HH:MM` (ou avec `T`) ; ValueError sinon."""
    for forme in FORMATS_HEURE:
        try:
            return dt.datetime.strptime(texte, forme).replace(tzinfo=_zone())
        except ValueError:
            continue
    raise ValueError(texte)


def time_argument(texte):
    try:
        return lire_heure(texte)
    except ValueError:
        raise argparse.ArgumentTypeError(CATALOGS["fr"]["date_invalide"].format(texte=texte, place=_settings()["place"])) from None


def default_range(env):
    imposed = env.get("DOSSIER_NUIT_NOW", "")   # l'heure imposée (secondes depuis l'époque), pour les tests
    now = int(imposed) if imposed.isdigit() else time.time()
    end = dt.datetime.fromtimestamp(now, _zone()).replace(second=0, microsecond=0)
    start = end.replace(hour=_settings()["night_start"], minute=0)
    if start >= end:
        start = start - dt.timedelta(days=1)
    return start, end


def dans(plage, ts):
    return plage[0].timestamp() <= ts < plage[1].timestamp()


# --- sections ---------------------------------------------------------------------------------------------------------------------

def merges_section(ws, plage, t):
    code, sortie = delais_livraison.git(ws, "log", "refs/heads/main", "--merges", "--first-parent", GIT_FUSIONS_FORMAT)
    if code != 0:
        raise Impossible("Git")
    lignes = []
    for ligne in sortie.splitlines():
        champs = ligne.split("\x1f", 2)
        if len(champs) != 3 or not champs[1].isdigit() or not dans(plage, int(champs[1])):
            continue
        lignes.append(t("merge_line", heure=local_text(int(champs[1])), sommet=champs[0][:12], sujet=masque(champs[2])))
    return [t("merges_h"), ""] + (lignes or [t("merges_none")]) + [""], False


def read_pass_report(texte):
    """Un rapport de passage (rapport-*.txt) : (heure de début, verdict). ValueError si « début » ou « code » manque ou est illisible."""
    debut = code = None
    phases = {}
    for ligne in texte.splitlines():
        if ligne.startswith("début : "):
            debut = lire_heure(ligne[len("début : "):][:16])
        elif ligne.startswith("code : "):
            code = int(ligne[len("code : "):])
        else:
            m = re.match(r"phase ([a-z0-9]+) : (verte|rouge|sautée|non lancée|sans objet)", ligne)
            if m:
                phases[m.group(1)] = m.group(2)
    if debut is None or code is None:
        raise ValueError("rapport")
    if code == 0 and all(phases.get(p) == "verte" for p in _settings()["proof_phases"]):
        verdict = "vert"
    elif code != 0 or "rouge" in phases.values():
        verdict = "rouge"
    else:
        verdict = "autre"
    return debut, verdict


def proofs_section(dossier_ci, plage, t):
    """Les preuves complètes du conteneur par nuit, lues dans les rapports par passage (rapport-*.txt, hors rapport-*-sortie.txt). Lecture seule."""
    entete = [t("proofs_h"), ""]
    try:
        noms = sorted(p for p in dossier_ci.iterdir() if fnmatch.fnmatchcase(p.name, "rapport-*.txt") and not p.name.endswith("-sortie.txt"))
    except FileNotFoundError:
        noms = []
    except OSError:
        return entete + [t("unreadable", source=t("src_proofs"), detail=t("whole_file")), ""], True
    if not noms:
        return entete + [t("nodata", source=t("src_proofs")), ""], False
    nuits, illisibles = {}, 0
    for chemin in noms:
        try:
            heure, verdict = read_pass_report(chemin.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            illisibles += 1
            continue
        if not dans(plage, heure.timestamp()):
            continue
        night = (heure - dt.timedelta(hours=_settings()["night_start"])).date().isoformat()   # la nuit d'un rapport : le jour du début de nuit qui le précède
        c = nuits.setdefault(night, {"total": 0, "vert": 0, "rouge": 0})
        c["total"] += 1
        if verdict in ("vert", "rouge"):
            c[verdict] += 1
    lignes = list(entete)
    if nuits:
        lignes.append(t("proofs_header"))
        for nuit in sorted(nuits):
            c = nuits[nuit]
            lignes.append(t("proofs_row", nuit=nuit, total=c["total"], vert=c["vert"], rouge=c["rouge"], autres=c["total"] - c["vert"] - c["rouge"]))
    elif not illisibles:
        lignes.append(t("proofs_none"))
    lignes += ["", _settings()["notes"][t.language]["proofs_note"]]
    if illisibles:
        lignes.append(t("unreadable", source=t("src_proofs"), detail=t("n_reports", n=illisibles)))
    return lignes + [""], bool(illisibles)


def lire_livraisons(texte):
    """(livraisons, lignes_illisibles) d'un fichier au format 1 : [(jour, agent, revue)], numéros de ligne ignorés (jamais leur contenu)."""
    livraisons, mauvaises = [], []
    for n, ligne in enumerate(texte.splitlines(), start=1):
        if not ligne.strip() or ligne.startswith("#"):
            continue
        champs = ligne.split("\t")
        try:
            if len(champs) != 4:
                raise ValueError
            jour, agent, branche, revue = champs
            dt.date.fromisoformat(jour)
            if not JOUR.fullmatch(jour) or not AGENT.fullmatch(agent) or len(agent) > AGENT_MAX or not branche or re.search(r"\s", branche) or revue not in REVUES_LIVRAISON:
                raise ValueError
        except ValueError:
            mauvaises.append(n)
            continue
        livraisons.append((jour, agent, revue))
    return livraisons, mauvaises


def part(reprises, total):
    return int(100 * reprises / total + 0.5)


def deliveries_section(chemin, plage, t):
    entete = [t("deliv_h"), ""]
    name = chemin.name   # the file is a setting of the project: the messages show the one it names
    try:
        texte = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        return entete + [t("nodata", source=t("src_deliv", file=name)), ""], False
    except (OSError, UnicodeDecodeError):
        return entete + [t("unreadable", source=t("src_deliv", file=name), detail=t("whole_file")), ""], True
    livraisons, mauvaises = lire_livraisons(texte)
    premier = (plage[0].date() + dt.timedelta(days=1)).isoformat()   # intervalle demi-ouvert : le jour de --depuis est exclu, celui de --jusqu-a inclus
    dernier = plage[1].date().isoformat()
    comptes = {}
    for jour, agent, revue in livraisons:
        if premier <= jour <= dernier:
            c = comptes.setdefault(agent, [0, 0])
            c[0] += 1
            c[1] += revue == "reprise"
    lignes = list(entete)
    if comptes:
        lignes += [t("deliv_range", premier=premier, dernier=dernier, place=_settings()["place"], file=name), "", t("deliv_header")]
        for agent in sorted(comptes):
            lignes.append(t("deliv_row", agent=agent, total=comptes[agent][0], reprises=comptes[agent][1], part=part(comptes[agent][1], comptes[agent][0])))
        if len(comptes) > 1:
            total, reprises = sum(c[0] for c in comptes.values()), sum(c[1] for c in comptes.values())
            lignes.append(t("deliv_row", agent=t("deliv_all"), total=total, reprises=reprises, part=part(reprises, total)))
    else:
        lignes.append(t("nodata", source=t("src_deliv", file=name)))
    if mauvaises:
        lignes += [""] + [t("deliv_bad", n=n) for n in mauvaises]
    return lignes + [""], bool(mauvaises)


# --- mesures du workflow ------------------------------------------------------------------------------------------------------------------------

DEPART_JOURS = 7
JOURS_SECONDES = 86400
BRANCHE_DE_FUSION = re.compile(r"^Merge branch '([^']+)'")


def fusions_detaillees(ws, plage):
    """Les fusions de main (premier parent) dans la plage : [(heure, sommet, branche ou None, premier commit propre, dernier commit propre)], les dates d'auteur (%at) en secondes ; None quand Git échoue.
    Les commits propres d'une fusion sont ceux de son second parent absents de son premier (M^1..M^2) ; une fusion sans second parent n'est pas une fusion de branche."""
    code, sortie = delais_livraison.git(ws, "log", "refs/heads/main", "--first-parent", "--format=%H%x1f%ct%x1f%P%x1f%s")
    if code != 0:
        return None
    fusions = []
    for ligne in sortie.splitlines():
        champs = ligne.split("\x1f", 3)
        if len(champs) != 4 or not champs[1].isdigit() or len(champs[2].split()) < 2 or not dans(plage, int(champs[1])):
            continue
        parents = champs[2].split()
        c, dates = delais_livraison.git(ws, "log", "--format=%at", f"{parents[0]}..{parents[1]}")
        if c != 0:
            return None
        ats = [int(x) for x in dates.split() if x.isdigit()]
        m = BRANCHE_DE_FUSION.match(champs[3])
        fusions.append((int(champs[1]), champs[0][:12], m.group(1) if m else None, min(ats) if ats else None, max(ats) if ats else None))
    return fusions


def duree_texte(secondes, t):
    jours, reste = divmod(int(secondes), JOURS_SECONDES)
    return t("duration", jours=jours, heures=reste // 3600)


def gap_lines(fusions, t):
    lignes = []
    for heure, sommet, branche, premier, dernier in fusions:
        if premier is None:
            lignes.append(t("gap_none", heure=local_text(heure), sommet=sommet))
        else:
            lignes.append(t("gap_line", heure=local_text(heure), sommet=sommet, duree=duree_texte(dernier - premier, t)))
    return lignes


def lane_of_need(branche, ws=None):
    """La voie du besoin d'une branche, ou None : donnée par le compagnon backlog ; None sans dépôt ou sans voie, jamais inventée."""
    if ws is None:
        return None
    return backlog.voie_de_branche(ws, branche)


def redecoupage_propose(voie, age_jours):
    """Vrai quand la voie est connue des réglages et que l'âge en jours dépasse le sien ; jamais de blocage, affichage seulement."""
    limit = _settings()["lane_days"].get(voie)
    return limit is not None and age_jours > limit


def worktrees_ouverts(ws, run=None):
    """[(branche, premier commit propre en secondes ou None)] des worktrees ouverts hors main (sans tête détachée, hors l'arbre run/) ; None quand Git échoue."""
    code, sortie = delais_livraison.git(ws, "worktree", "list", "--porcelain")
    if code != 0:
        return None
    run_resolu = Path(run).resolve() if run else None
    branches, chemin = [], None
    for l in sortie.splitlines():
        if l.startswith("worktree "):
            chemin = Path(l[len("worktree "):])
        elif l.startswith("branch refs/heads/") and not (run_resolu and chemin and chemin.resolve() == run_resolu):
            branches.append(l[len("branch refs/heads/"):])
    ouverts = []
    for b in branches:
        if b == "main":
            continue
        c, dates = delais_livraison.git(ws, "log", "--format=%at", f"refs/heads/main..refs/heads/{b}")
        if c != 0:
            return None
        ats = [int(x) for x in dates.split() if x.isdigit()]
        ouverts.append((b, min(ats) if ats else None))
    return ouverts


def worktree_line(branche, premier, fin, t, ws=None):
    if premier is None:
        return t("wt_nocommit", branche=masque(branche))
    if premier > fin.timestamp():   # plage passée : le worktree est l'état présent, son premier commit peut suivre la fin de la plage
        return t("wt_after", branche=masque(branche))
    age = int((fin.timestamp() - premier) // JOURS_SECONDES)
    voie = lane_of_need(branche, ws)
    lanes = _settings()["lane_days"]
    ligne = t("wt_line", branche=masque(branche), age=age) + " " + (t("lane_known", voie=voie) if voie in lanes else t("lane_unread"))
    if redecoupage_propose(voie, age):
        ligne += " " + t("resplit", voie=voie, seuil=lanes[voie])
    return ligne


def measures_section(ws, plage, t):
    """Les mesures du workflow : worktrees ouverts et leur âge, écart premier -> dernier commit par fusion."""
    bloc = [t("meas_h"), ""]
    ouverts, fusions = worktrees_ouverts(ws, lab_paths.run_tree(ws)), fusions_detaillees(ws, plage)
    if ouverts is None or fusions is None:
        return bloc + [t("impossible_section", source=t("src_git"), detail=t("whole_file")), ""], True
    bloc += [t("wt_h"), ""]
    if ouverts:
        bloc.append(t("wt_count", n=len(ouverts)))
        for b, premier in sorted(ouverts):
            bloc.append(worktree_line(b, premier, plage[1], t, ws))
    else:
        bloc.append(t("wt_none"))
    bloc += ["", _settings()["notes"][t.language]["wt_lane"], ""]
    bloc += [t("gap_h"), ""]
    bloc += (gap_lines(fusions, t) or [t("merges_none")]) + ["", t("gap_limit"), ""]
    return bloc, False


def baseline_section(ws, plage, t):
    """La mesure de départ : les DEPART_JOURS derniers jours avant la fin de la plage, reconstitués de Git."""
    fin = plage[1]
    fenetre = (fin - dt.timedelta(days=DEPART_JOURS), fin)
    bloc = [t("base_h"), "", t("base_range", depuis=local_text(fenetre[0].timestamp()), jusqu_a=local_text(fenetre[1].timestamp()), place=_settings()["place"]), ""]
    fusions = fusions_detaillees(ws, fenetre)
    if fusions is None:
        return bloc + [t("impossible_section", source=t("src_git"), detail=t("whole_file")), ""], True
    bloc += ["", t("base_merges_h", n=len(fusions))]
    ecarts = sorted(d - p for _, _, _, p, d in fusions if p is not None)
    if ecarts:
        bloc.append(t("base_gap", mediane=duree_texte(statistics.median(ecarts), t), maxi=duree_texte(ecarts[-1], t), n=len(ecarts)))
    bloc += ["", t("base_wt") + " " + t("no_baseline"), "", t("base_note"), ""]
    return bloc, False


# --- assemblage -------------------------------------------------------------------------------------------------------------------

def section_delais(ws, plage, t):
    """La section « Délais de bout en bout » : ne fait que formater delais_livraison.delais ; Git en échec : section impossible et code 1 (le reste du dossier est produit)."""
    entete = [t("delays_h"), ""]
    try:
        d = delais_livraison.delais(ws, plage)
    except delais_livraison.DelaisImpossible:
        return entete + [t("impossible_section", source=t("delays_src"), detail=t("src_git")), ""], True
    lignes = []
    for m in d["fusions"]:
        c = {"fusion": local_text(m["fusion"]), "sommet": m["sommet"], "change": m["change"], "spec": local_text(m["spec"]), "c": m["spec_fusion"]}
        if m["premier"] is None:
            lignes.append(t("delays_nofirst", **c))
        else:
            lignes.append(t("delays_line", premier=local_text(m["premier"]), a=m["spec_premier"], b=m["premier_fusion"], **c))
    if d["fusions"]:
        md = d["medianes"]
        lignes.append("")
        a = md["spec_premier"] if md["spec_premier"] is not None else "—"
        b = md["premier_fusion"] if md["premier_fusion"] is not None else "—"
        lignes.append(t("delays_medians", a=a, b=b, c=md["spec_fusion"], n=md["n"]))
    if d["fusions"] or d["sans_change"]:
        lignes.append(t("delays_unpaired", n=d["sans_change"]))
    else:
        lignes.append(t("delays_none"))
    return entete + lignes + ["", t("delays_issue"), ""], False


def _end_of_line(text):
    """The end of a line of the heavy proof, with its offset (the time of the machine when it has none); None when unreadable."""
    try:
        end = dt.datetime.fromisoformat(text)
        return end.astimezone() if end.tzinfo is None else end
    except (ValueError, OverflowError, OSError):
        return None


def night_line(fichier, plage):
    """La dernière ligne de la preuve lourde (colonnes nommées par l'en-tête) dont la fin tombe dans la plage, en dictionnaire {colonne : valeur} ; None quand le fichier est introuvable ou sans ligne de la plage.
    HeavyProofUnreadable quand le fichier ne se lit pas, ou qu'une ligne fausse peut être de la plage : elle n'en est pas quand une ligne lisible après elle finit avant la plage, ou une avant elle après la
    plage (le fichier ne fait que s'allonger, dans l'ordre du temps ; la fin écrite sur une ligne fausse n'est jamais crue)."""
    try:
        lines = Path(fichier).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise HeavyProofUnreadable from None
    names = lines[0].split("\t") if lines else []
    if "fin" not in names or "verdict" not in names:
        raise HeavyProofUnreadable
    end_column, verdict_column = names.index("fin"), names.index("verdict")
    rows = []
    for raw in lines[1:]:
        if not raw.strip():
            continue
        fields = raw.split("\t")
        right = max(end_column, verdict_column) < len(fields) <= len(names) and fields[verdict_column] in VERDICTS
        rows.append((_end_of_line(fields[end_column]) if right else None, fields))
    ends = [end for end, _ in rows]
    found = None
    for index, (end, fields) in enumerate(rows):
        if end is None:
            outside = (any(e is not None and e < plage[0] for e in ends[index + 1:])
                       or any(e is not None and e > plage[1] for e in ends[:index]))
            if not outside:
                raise HeavyProofUnreadable
        elif plage[0] <= end <= plage[1]:
            found = {name: (fields[i] if i < len(fields) else "") for i, name in enumerate(names)}
    return found


def night_verdict(fichier, plage):
    """Le verdict de la ligne de la nuit ; None sans ligne ; HeavyProofUnreadable comme night_line."""
    line = night_line(fichier, plage)
    return None if line is None else line["verdict"]


def trunk_night_section(donnees, heavy_proof, configuration, plage, t, racine=None):
    """La section « nuit du trunk » : les lignes de nuit_trunk.lignes_matin pour le jour de la fin de la plage, puis celles du compagnon echappements, en lecture seule ;
    une source illisible : section dite illisible et code 1."""
    entete = [t("trunk_h"), ""]
    jour = plage[1].date().isoformat()
    try:
        ligne = night_line(heavy_proof, plage)
        verdict = None if ligne is None else ligne["verdict"]
        rouges = [s for s in (ligne or {}).get("suites_rouges", "").split(",") if s]
        lignes = nuit_trunk.lignes_matin(donnees, jour, verdict, rouges)
    except HeavyProofUnreadable:
        return entete + [t("unreadable", source=t("src_trunk"), detail=t("src_heavy")), ""], True
    except nuit_trunk.Illisible as e:
        return entete + [t("unreadable", source=t("src_trunk"), detail=e.source), ""], True
    # les lignes apprises suivent celles de la nuit du trunk ; une source d'apprentissage illisible est dite sans cacher le reste
    illisible = False
    try:
        suite = echappements.lignes_matin(donnees, jour, racine, configuration, (plage[0], plage[1]))
        if not lignes:      # nuit vide : les lignes apprises restent dites, sans la ligne « aucun » seule
            suite = [l for l in suite if l != "échappements : aucun"]
    except echappements.Illisible as e:
        suite, illisible = ["échappements : source illisible (%s)" % e.source], True
    lignes = lignes + suite
    if not lignes:
        return entete + [t("nodata", source=t("src_trunk")), ""], False
    return entete + ["- " + ligne for ligne in lignes] + [""], illisible


# --- chemin de poussée --------------------------------------------------------------------------------------------------------------

CHEMIN_JOURS = 7
DEBUT_RELEVE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def arrondi(x):
    """L'entier le plus proche, la moitié vers le haut (jamais le round de Python, qui arrondit la moitié au pair)."""
    return math.floor(x + 0.5)


def lire_releve_poussee(chemin):
    """(jour du début, durée en secondes) d'un relevé <arbre>.json ; ValueError quand il est illisible."""
    try:
        corps = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("releve") from e
    if not isinstance(corps, dict):
        raise ValueError("releve")
    duree, debut = corps.get("duree_s"), corps.get("debut")
    if type(corps.get("format")) is not int or corps["format"] != 1 or corps.get("arbre") != chemin.name[:-len(".json")]:
        raise ValueError("releve")
    if isinstance(duree, bool) or not isinstance(duree, (int, float)) or not math.isfinite(duree) or duree < 0:
        raise ValueError("releve")
    if not isinstance(debut, str) or not DEBUT_RELEVE.fullmatch(debut):
        raise ValueError("releve")
    instant = dt.datetime.strptime(debut, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return instant.astimezone(_zone()).date(), duree


def readable_record_day(chemin):
    """Le jour du début d'un relevé dont seule la durée ou la forme est illisible, ou None quand le jour lui-même est illisible."""
    try:
        corps = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    debut = corps.get("debut") if isinstance(corps, dict) else None
    if not isinstance(debut, str) or not DEBUT_RELEVE.fullmatch(debut):
        return None
    try:
        return dt.datetime.strptime(debut, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).astimezone(_zone()).date()
    except ValueError:
        return None


def enveloppes_poussees(journal):
    """({arbre court : durée de l'enveloppe de sa dernière poussée}, état) du journal des poussées ; état : lu, absent ou illisible. Le septième champ n'est jamais lu (comptage unique)."""
    try:
        texte = journal.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, "absent"
    except (OSError, UnicodeDecodeError):
        return {}, "illisible"
    enveloppes = {}
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) != 8 or champs[5] != "poussee" or not champs[7].isascii() or not champs[7].isdigit():
            continue
        enveloppes[champs[4]] = int(champs[7])
    return enveloppes, "lu"


def duree_chemin_poussee(donnees, jour):
    """Lecture seule : la durée du chemin de poussée sur les sept jours finissant au jour donné ; dictionnaire
    {etat (ok, aucune donnee ou illisible), n, mediane_s, maximum_s, au_dela, part, cible_tenue, illisibles, journal (lu, absent, illisible)}."""
    donnees = Path(donnees)
    premier = jour - dt.timedelta(days=CHEMIN_JOURS - 1)
    resultat = {"etat": "aucune donnee", "n": 0, "mediane_s": None, "maximum_s": None, "au_dela": 0, "part": 0, "cible_tenue": None, "illisibles": 0, "journal": "lu"}
    dossier = _files(donnees, "push_records")
    try:
        fichiers = sorted(p for p in dossier.iterdir() if p.name.endswith(".json") and not p.name.startswith("."))
    except FileNotFoundError:
        fichiers = []
    except OSError:
        resultat["etat"] = "illisible"
        return resultat
    releves = []
    for chemin in fichiers:
        try:
            jour_releve, duree = lire_releve_poussee(chemin)
        except ValueError:
            jour_lu = readable_record_day(chemin)
            if jour_lu is None or premier <= jour_lu <= jour:
                resultat["illisibles"] += 1
            continue
        if premier <= jour_releve <= jour:
            releves.append((chemin.name[:-len(".json")], duree))
    if not releves:
        return resultat
    enveloppes, resultat["journal"] = enveloppes_poussees(_files(donnees, "push_journal"))
    target = _settings()["push_target"]
    echantillons = [duree + enveloppes.get(arbre[:12], 0) for arbre, duree in releves]
    n = len(echantillons)
    au_dela = sum(1 for e in echantillons if e > target)
    mediane = arrondi(statistics.median(echantillons))
    resultat.update(etat="ok", n=n, mediane_s=mediane, maximum_s=arrondi(max(echantillons)), au_dela=au_dela, part=(200 * au_dela + n) // (2 * n), cible_tenue=mediane <= target)
    return resultat


def push_path_section(donnees, plage, t):
    """La section « chemin de poussée » : formate duree_chemin_poussee pour le jour de la fin de la plage ; relevé, dossier ou journal illisible : dit, code 1."""
    entete = [t("path_h"), ""]
    d = duree_chemin_poussee(donnees, plage[1].date())
    if d["etat"] == "illisible":
        return entete + [t("unreadable", source=t("src_path"), detail=t("whole_file")), ""], True
    lignes = []
    if d["etat"] != "ok":
        lignes.append(t("nodata", source=t("src_path")))
    else:
        lignes.append("- " + t("path_line", n=d["n"], mediane=d["mediane_s"], maxi=d["maximum_s"], k=d["au_dela"], cible=_settings()["push_target"], part=d["part"], cible_etat=t("path_met" if d["cible_tenue"] else "path_off")))
        if d["journal"] != "lu":
            lignes.append("- " + t("path_journal_" + ("absent" if d["journal"] == "absent" else "unreadable")))
    if d["illisibles"]:
        lignes.append("- " + t("path_unreadable", n=d["illisibles"]))
    return entete + lignes + [""], bool(d["illisibles"]) or d["journal"] == "illisible"


def assemble(ws, plage, t):
    project = lab_paths.lab_folder(ws)
    donnees = lab_paths.data_folder(os.environ)
    problemes = False
    sorties = [[t("title"), "", t("range", depuis=plage[0].strftime("%Y-%m-%d %H:%M"), jusqu_a=plage[1].strftime("%Y-%m-%d %H:%M"), place=_settings()["place"]), ""]]
    fusions, p = merges_section(ws, plage, t)
    sorties.append(fusions)
    problemes |= p
    for section in (proofs_section(_files(donnees, "pass_reports"), plage, t), deliveries_section(_files(project, "deliveries"), plage, t), measures_section(ws, plage, t),
                    section_delais(ws, plage, t), trunk_night_section(donnees, _files(project, "heavy_proof"), _files(project, "night_conf"), plage, t, ws),
                    push_path_section(donnees, plage, t), baseline_section(ws, plage, t)):
        sorties.append(section[0])
        problemes |= section[1]
    texte = "\n".join(ligne for bloc in sorties for ligne in bloc)
    return texte.rstrip("\n") + "\n", 1 if problemes else 0


def verifier_sortie(chemin, t):
    """Le chemin résolu de --sortie, ou Usage : dossier parent existant, pas un dossier, hors de tout dépôt Git (lien symbolique suivi)."""
    cible = Path(chemin).expanduser().resolve()
    if cible.is_dir():
        raise Usage("sortie_dossier")
    if not cible.parent.is_dir():
        raise Usage("sortie_parent")
    code, _ = delais_livraison.git(cible.parent, "rev-parse", "--git-dir")
    if code != 128:   # 128 : « pas un dépôt » ; 0 : dans un dépôt ; 127 : Git ne tourne pas, on ne peut pas l'établir : refus
        raise Usage("sortie_depot")
    return cible


def build_parser(place=None):
    zone = "heure du projet" if place is None else "heure de " + place.replace("%", "%%")
    p = argparse.ArgumentParser(prog="dossier_nuit.py", description="Assemble en lecture seule le fichier de nuit (Markdown sur la sortie standard).")
    add_language_option(p)
    p.add_argument("--depuis", type=time_argument, help=f"début de la plage, AAAA-MM-JJ HH:MM, {zone}, inclus (défaut : la dernière heure de début de nuit)")
    p.add_argument("--jusqu-a", dest="jusqu_a", type=time_argument, help=f"fin de la plage, {zone}, exclue (défaut : maintenant)")
    p.add_argument("--sortie", help="écrit dans ce fichier, hors de tout dépôt Git, au lieu de la sortie standard")
    return p


def _language(argv):
    """The language asked for, read alone before the rest; French when absent or wrong."""
    for index, argument in enumerate(argv):
        option, equals, value = argument.partition("=")
        if len(option) > 2 and "--language".startswith(option):
            if not equals:
                value = argv[index + 1] if index + 1 < len(argv) else ""
            return "en" if value == "en" else "fr"
    return "fr"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    t = Messages(CATALOGS, _language(argv))
    if "-h" in argv or "--help" in argv:   # answered even without companions or settings
        try:
            place = _settings()["place"]
        except night_settings.SettingsError:
            place = None
        build_parser(place).print_help()
        return 0
    if MISSING_COMPANION is not None:
        print(t("module_missing", name=MISSING_COMPANION), file=sys.stderr)
        return 4
    try:
        settings = _settings()
    except night_settings.SettingsError as error:
        print(t("settings_refused", place=str(error)), file=sys.stderr)
        return 4
    args = build_parser(settings["place"]).parse_args(argv)   # une erreur d'usage sort avec le code 2
    t = Messages(CATALOGS, args.language)
    try:
        defaut = default_range(os.environ)
        plage = (args.depuis or defaut[0], args.jusqu_a or defaut[1])
        if plage[0] >= plage[1]:
            raise Usage("plage_vide")
        cible = verifier_sortie(args.sortie, t) if args.sortie else None
    except Usage as e:
        print(t(e.cle, **e.champs), file=sys.stderr)
        return 2
    try:
        ws = lab_paths.content_root()
        texte, code = assemble(ws, plage, t)
    except lab_paths.LabPathsError:
        print(t("folders"), file=sys.stderr)
        return 4
    except Impossible as e:
        print(t("impossible", why=str(e)), file=sys.stderr)
        return 4
    except Exception as e:   # jamais de trace de pile : le type seulement
        print(t("unexpected", kind=type(e).__name__), file=sys.stderr)
        return 4
    if cible is None:
        sys.stdout.write(texte)
        return code
    try:
        cible.write_text(texte, encoding="utf-8")
    except OSError:
        print(t("sortie_ecriture"), file=sys.stderr)
        return 4
    return code


if __name__ == "__main__":
    sys.exit(main())
