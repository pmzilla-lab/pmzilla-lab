#!/usr/bin/env python3
"""
PMZilla Lab : assemble, en lecture seule, le dossier de nuit (R-20261126-99, R-20261127-08 (10)) : ce que la nuit a fait, en Markdown sur la sortie standard.

    python3 -I tools/dossier_nuit.py [--depuis "AAAA-MM-JJ HH:MM"] [--jusqu-a "AAAA-MM-JJ HH:MM"] [--sortie <fichier hors dépôt>] [--language fr|en]

Exemple (le dossier de la nuit du 26 au 27 novembre 2026, sur la sortie standard ; lancé par l'auteur ou par la session, jamais par uv : l'outil n'a pas d'en-tête de dépendances) :

    python3 -I tools/dossier_nuit.py --depuis "2026-11-26 22:00" --jusqu-a "2026-11-27 07:00"

Heures de Paris ; la plage est « depuis inclus, jusqu-a exclu ». Par défaut : de 22:00 (la dernière avant maintenant) à maintenant.

Huit sections :
  fusions       les fusions de main (git log --merges --first-parent de refs/heads/main) dont l'heure de Paris tombe dans la plage ;
  preuves       les preuves complètes du conteneur par nuit (rapports par passage de tools/ci_local.sh, ci/rapport-*.txt du dossier de données : début, code, phases ; un rapport est vert quand les phases portable, base
                et e2e sont vertes et le code 0, rouge sur un code non nul ou une phase rouge, autre sinon ; le rejeu, --index et --travail n'écrivent pas de rapport et ne sont pas comptés ; la nuit d'un rapport
                est le jour de la 22:00 qui la précède ; R-20261129-50, -51) ;
  livraisons    par agent, la part de ses livraisons reprises par la revue : fichier livraisons-agents.tsv du dossier des étapes du lab, que la session tient ;
  mesures       (R-20261201-07, R-20261201-08, R-20261130-28, R-20261130-31) les worktrees ouverts et leur âge en jours (date d'auteur du premier commit propre à la branche ; la voie S, M ou L est le champ « voie » de l'entrée du backlog (tools/backlog.py, voie_de_branche) dont le change porte le nom de la branche, sinon « voie non lue », et un besoin plus vieux
                que sa voie (S 2 jours, M 5, L 10 ; R-20261201-11 (8), (9)) est proposé au redécoupage, sans blocage ; l'arbre run/ n'est pas un worktree ouvert), et, par fusion de main, l'écart premier -> dernier commit propre en date d'auteur (temps écoulé, pas une charge) ;
  délais        (delivery-refusal-logs, D8) par fusion de code de la plage (branches feat/, fix/, test/, chore/), la fusion de la spec de son change, son premier commit propre (date d'auteur) et sa fusion,
                les trois délais en heures avec une décimale (un délai négatif garde son signe), les médianes, le nombre de fusions sans change rattaché ; le calcul est celui de tools/delais_livraison.py, la section ne fait que le mettre en forme ;
                l'issue n'est pas mesurée ; une fusion de code sans change n'a pas de délai ; Git en échec : section impossible et code 1 ;
  nuit du trunk (test-strategy-night-pass, D7 ; voie 1, test-strategy-night-without-freeze, D3 et D4) la nuit du jour de la fin de la plage, lue dans le dossier de données (nuit/mesure.tsv)
                et dans la dernière ligne de preuve-lourde.tsv dont la fin tombe dans la plage : verdict, suites rouges de cette ligne et les trois comptes de la mesure (rouges nouveaux, rouges déjà connus, instables) ;
                aucune ligne du juge, d'échappement, de taux, de bissection, de commit fautif, d'action ni de suspension ; les lignes sont celles de nuit_trunk.lignes_matin, la section ne fait que les mettre en forme ;
                une source illisible est dite dans la section et le code est 1 ;
  chemin de poussée (test-strategy-push-path-duration, D1 à D5 ; reserve#316) la durée du chemin de poussée sur les sept jours de Paris finissant au jour de la fin de la plage : par relevé ci/avant-poussee/<arbre>.json (tests/run_all.sh --avant-poussee), la durée du passage local plus, quand
                trunk/poussees.tsv porte une ligne de cause « poussee » pour l'arbre, la durée de l'enveloppe (huitième champ ; le septième n'est jamais lu : un passage n'est pas compté deux fois) ; médiane, maximum et part au-delà de 600 s
                arrondis à la moitié supérieure, cible médiane ≤ 600 s ; un relevé de tout verdict compte (le temps passé est le même) ; un arbre non poussé (refus, rouge) compte pour son passage seul, un arbre poussé pour son passage plus l'enveloppe ; relevés ou journal illisibles : dits, code 1 ;
                lecture seule ; remplace la lecture à la main de la durée du passage par Iris (la lecture par étape, rebase et Argus, reste à la main) ; retrait : avec le critère du changement de flux, quand l'auteur cesse de la lire, ou avec le dossier de nuit ;
  départ        les 7 derniers jours avant la fin de la plage, reconstitués de Git : les fusions de main et l'écart premier -> dernier commit propre.

Format du fichier des livraisons (format 1) : UTF-8, une livraison par ligne, quatre champs séparés par une tabulation :
    AAAA-MM-JJ <TAB> agent <TAB> branche <TAB> revue
  - date : le jour de Paris de la livraison ; une ligne entre dans le dossier quand son jour est après le jour de --depuis et au plus le jour de --jusqu-a (intervalle demi-ouvert
    (jour de --depuis, jour de --jusqu-a] : deux dossiers de nuit consécutifs, de 22:00 à 07:00, ne comptent jamais deux fois les livraisons d'un même jour ; une plage dont les deux bornes
    tombent le même jour ne compte aucune livraison) ;
  - agent : un rôle en minuscules, chiffres et tirets (sonnet-code, haiku-releve), jamais un nom de personne, 40 caractères au plus ;
  - branche : sans espace ; sert à la trace du fichier, jamais écrite dans le dossier ;
  - revue : `faite` (la revue a laissé la livraison telle quelle) ou `reprise` (la revue l'a reprise, corrigée ou refaite).
  Les lignes vides et celles qui commencent par `#` (par exemple `# pmzilla-livraisons-agents format 1`) sont ignorées. Une ligne mal formée est ignorée, signalée par son numéro (jamais son
  contenu) et fait sortir avec le code 1. Fichier absent ou sans ligne dans la plage : « aucune donnée ».

Une source absente est « aucune donnée » et ne change pas le code ; une source illisible ou une section impossible à calculer est dite dans la section, le reste du dossier est produit, et le code
est 1. Les clés de ticket sont remplacées par [clé] (TICKET). Aucun nom de personne ni d'équipe n'est lu ni écrit.

Les outils du dépôt sont importés (lab_paths, delais_livraison, backlog, nuit_trunk) : aucune de leurs règles n'est recopiée ici. Aucun outil n'importe celui-ci. Il n'ouvre aucun réseau, ne lit
aucun chemin fermé, n'appelle aucune base, et n'écrit rien d'autre que le fichier --sortie : ce fichier doit être hors de tout dépôt Git (son dossier existe déjà, il n'est pas un dossier, un lien
symbolique est suivi) ; avec --sortie, la sortie standard reste vide.

Codes de sortie : 0 dossier produit, sources lisibles (une source absente est « aucune donnée ») ; 1 dossier produit, au moins une source illisible, une ligne de livraison mal formée ou une section
    impossible à calculer ; 2 usage (date invalide, plage vide, --sortie refusé) ; 4 aucun dossier possible (dossiers du lab introuvables, Git en échec, écriture de --sortie impossible).

Remplace : la mise en forme à la main du dossier de nuit par la session (R-20261126-99). Retrait : quand le dossier de nuit n'est plus tenu (décision de l'auteur).
"""
from __future__ import annotations

import argparse
import datetime as dt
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
import backlog  # noqa: E402
import lab_paths  # noqa: E402
import delais_livraison  # noqa: E402
import nuit_trunk  # noqa: E402
import echappements  # noqa: E402
from dossier_nuit_messages import CATALOGS  # noqa: E402
from messages import Messages, add_language_option  # noqa: E402

LIVRAISONS_NOM = "livraisons-agents.tsv"
REVUES_LIVRAISON = ("faite", "reprise")
AGENT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
AGENT_MAX = 40
JOUR = re.compile(r"\d{4}-\d{2}-\d{2}")
TICKET = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")     # une clé de ticket ne passe pas par le dossier
PARIS = ZoneInfo("Europe/Paris")
FORMATS_HEURE = ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M")
HEURE_VEILLE = 22   # le début par défaut de la plage : la dernière 22:00 de Paris avant maintenant
GIT_FUSIONS_FORMAT = "--format=%H%x1f%ct%x1f%s"


class Impossible(Exception):
    pass


class Usage(Exception):
    def __init__(self, cle, **champs):
        super().__init__(cle)
        self.cle, self.champs = cle, champs


def masque(texte):
    return TICKET.sub("[clé]", texte)


def en_paris(ts):
    return dt.datetime.fromtimestamp(ts, PARIS).strftime("%Y-%m-%d %H:%M")


def lire_heure(texte):
    """Le datetime de Paris d'un texte `AAAA-MM-JJ HH:MM` (ou avec `T`) ; ValueError sinon."""
    for forme in FORMATS_HEURE:
        try:
            return dt.datetime.strptime(texte, forme).replace(tzinfo=PARIS)
        except ValueError:
            continue
    raise ValueError(texte)


def heure_argument(texte):
    try:
        return lire_heure(texte)
    except ValueError:
        raise argparse.ArgumentTypeError(CATALOGS["fr"]["date_invalide"].format(texte=texte)) from None


def plage_par_defaut(env):
    voulu = env.get("DOSSIER_NUIT_NOW", "")   # l'heure imposée (secondes depuis l'époque), pour les tests
    maintenant = int(voulu) if voulu.isdigit() else time.time()
    fin = dt.datetime.fromtimestamp(maintenant, PARIS).replace(second=0, microsecond=0)
    debut = fin.replace(hour=HEURE_VEILLE, minute=0)
    if debut >= fin:
        debut = debut - dt.timedelta(days=1)
    return debut, fin


def dans(plage, ts):
    return plage[0].timestamp() <= ts < plage[1].timestamp()


# --- sections ---------------------------------------------------------------------------------------------------------------------

def section_fusions(ws, plage, t):
    code, sortie = delais_livraison.git(ws, "log", "refs/heads/main", "--merges", "--first-parent", GIT_FUSIONS_FORMAT)
    if code != 0:
        raise Impossible("Git")
    lignes = []
    for ligne in sortie.splitlines():
        champs = ligne.split("\x1f", 2)
        if len(champs) != 3 or not champs[1].isdigit() or not dans(plage, int(champs[1])):
            continue
        lignes.append(t("merge_line", heure=en_paris(int(champs[1])), sommet=champs[0][:12], sujet=masque(champs[2])))
    return [t("merges_h"), ""] + (lignes or [t("merges_none")]) + [""], False


def lire_rapport_ci(texte):
    """Un rapport de passage de tools/ci_local.sh (ci/rapport-*.txt) : (heure de début, code, verdict). ValueError si « début » ou « code » manque ou est illisible."""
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
    if code == 0 and all(phases.get(p) == "verte" for p in ("portable", "base", "e2e")):
        verdict = "vert"
    elif code != 0 or "rouge" in phases.values():
        verdict = "rouge"
    else:
        verdict = "autre"
    return debut, verdict


def section_preuves(dossier_ci, plage, t):
    """Les preuves complètes du conteneur par nuit (R-20261129-50, -51), lues dans les rapports par passage que tools/ci_local.sh écrit dans le dossier ci du dossier de données
    (ci/rapport-*.txt, hors rapport-*-sortie.txt) : seul le passage complet d'une branche écrit un rapport (le rejeu, --index et --travail n'en écrivent pas, non comptés). Lecture seule."""
    entete = [t("proofs_h"), ""]
    try:
        noms = sorted(p for p in dossier_ci.glob("rapport-*.txt") if not p.name.endswith("-sortie.txt"))
    except OSError:
        return entete + [t("unreadable", source=t("src_proofs"), detail=t("whole_file")), ""], True
    if not noms:
        return entete + [t("nodata", source=t("src_proofs")), ""], False
    nuits, illisibles = {}, 0
    for chemin in noms:
        try:
            heure, verdict = lire_rapport_ci(chemin.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            illisibles += 1
            continue
        if not dans(plage, heure.timestamp()):
            continue
        c = nuits.setdefault((heure - dt.timedelta(hours=HEURE_VEILLE)).date().isoformat(), {"total": 0, "vert": 0, "rouge": 0})   # la nuit d'un rapport : le jour de la 22:00 qui le précède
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
    lignes += ["", t("proofs_note")]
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


def section_livraisons(chemin, plage, t):
    entete = [t("deliv_h"), ""]
    try:
        texte = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        return entete + [t("nodata", source=t("src_deliv")), ""], False
    except (OSError, UnicodeDecodeError):
        return entete + [t("unreadable", source=t("src_deliv"), detail=t("whole_file")), ""], True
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
        lignes += [t("deliv_range", premier=premier, dernier=dernier), "", t("deliv_header")]
        for agent in sorted(comptes):
            lignes.append(t("deliv_row", agent=agent, total=comptes[agent][0], reprises=comptes[agent][1], part=part(comptes[agent][1], comptes[agent][0])))
        if len(comptes) > 1:
            total, reprises = sum(c[0] for c in comptes.values()), sum(c[1] for c in comptes.values())
            lignes.append(t("deliv_row", agent=t("deliv_all"), total=total, reprises=reprises, part=part(reprises, total)))
    else:
        lignes.append(t("nodata", source=t("src_deliv")))
    if mauvaises:
        lignes += [""] + [t("deliv_bad", n=n) for n in mauvaises]
    return lignes + [""], bool(mauvaises)


# --- mesures du workflow (R-20261201-07, R-20261201-08, R-20261130-28, R-20261130-31 C1) --------------------------------------------------------------

DEPART_JOURS = 7
JOURS_SECONDES = 86400
SEUILS_REDECOUPAGE = {"S": 2, "M": 5, "L": 10}   # R-20261201-11 (9) : jours au-delà desquels un besoin de cette voie est proposé au redécoupage (affichage seulement)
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


def lignes_ecart(fusions, t):
    lignes = []
    for heure, sommet, branche, premier, dernier in fusions:
        if premier is None:
            lignes.append(t("gap_none", heure=en_paris(heure), sommet=sommet))
        else:
            lignes.append(t("gap_line", heure=en_paris(heure), sommet=sommet, duree=duree_texte(dernier - premier, t)))
    return lignes


def voie_du_besoin(branche, ws=None):
    """La voie S, M ou L du besoin d'une branche, ou None : le champ « voie » de l'entrée du backlog dont le change porte le nom de la branche (arbre de tickets du
    workspace, R-20261201-12 (1)) ; None sans workspace, sans entrée ou sans voie : jamais inventée (le champ risk n'est pas la voie)."""
    if ws is None:
        return None
    return backlog.voie_de_branche(ws, branche)


def redecoupage_propose(voie, age_jours):
    """Vrai quand la voie est lue et que l'âge en jours dépasse son seuil (R-20261201-11 (8), (9)) ; jamais de blocage, affichage seulement."""
    seuil = SEUILS_REDECOUPAGE.get(voie)
    return seuil is not None and age_jours > seuil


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


def ligne_worktree(branche, premier, fin, t, ws=None):
    if premier is None:
        return t("wt_nocommit", branche=masque(branche))
    if premier > fin.timestamp():   # plage passée : le worktree est l'état présent, son premier commit peut suivre la fin de la plage
        return t("wt_after", branche=masque(branche))
    age = int((fin.timestamp() - premier) // JOURS_SECONDES)
    voie = voie_du_besoin(branche, ws)
    ligne = t("wt_line", branche=masque(branche), age=age) + " " + (t("lane_known", voie=voie) if voie in SEUILS_REDECOUPAGE else t("lane_unread"))
    if redecoupage_propose(voie, age):
        ligne += " " + t("resplit", voie=voie, seuil=SEUILS_REDECOUPAGE[voie])
    return ligne


def section_mesures(ws, plage, t):
    """Les mesures du workflow : worktrees ouverts et leur âge, écart premier -> dernier commit par fusion."""
    bloc = [t("meas_h"), ""]
    ouverts, fusions = worktrees_ouverts(ws, lab_paths.run_tree(ws)), fusions_detaillees(ws, plage)
    if ouverts is None or fusions is None:
        return bloc + [t("impossible_section", source=t("src_git"), detail=t("whole_file")), ""], True
    bloc += [t("wt_h"), ""]
    if ouverts:
        bloc.append(t("wt_count", n=len(ouverts)))
        for b, premier in sorted(ouverts):
            bloc.append(ligne_worktree(b, premier, plage[1], t, ws))
    else:
        bloc.append(t("wt_none"))
    bloc += ["", t("wt_lane"), ""]
    bloc += [t("gap_h"), ""]
    bloc += (lignes_ecart(fusions, t) or [t("merges_none")]) + ["", t("gap_limit"), ""]
    return bloc, False


def section_depart(ws, plage, t):
    """La mesure de départ (R-20261201-07 (2), R-20261201-08 (1)) : les DEPART_JOURS derniers jours avant la fin de la plage, reconstitués de Git."""
    fin = plage[1]
    fenetre = (fin - dt.timedelta(days=DEPART_JOURS), fin)
    bloc = [t("base_h"), "", t("base_range", depuis=en_paris(fenetre[0].timestamp()), jusqu_a=en_paris(fenetre[1].timestamp())), ""]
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
    """La section « Délais de bout en bout » (D8, D9) : ne fait que formater delais_livraison.delais ; Git en échec : section impossible et code 1 (le reste du dossier est produit)."""
    entete = [t("delays_h"), ""]
    try:
        d = delais_livraison.delais(ws, plage)
    except delais_livraison.DelaisImpossible:
        return entete + [t("impossible_section", source=t("delays_src"), detail=t("src_git")), ""], True
    lignes = []
    for m in d["fusions"]:
        c = {"fusion": en_paris(m["fusion"]), "sommet": m["sommet"], "change": m["change"], "spec": en_paris(m["spec"]), "c": m["spec_fusion"]}
        if m["premier"] is None:
            lignes.append(t("delays_nofirst", **c))
        else:
            lignes.append(t("delays_line", premier=en_paris(m["premier"]), a=m["spec_premier"], b=m["premier_fusion"], **c))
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


def ligne_de_la_nuit(fichier, plage):
    """La dernière ligne de preuve-lourde.tsv (colonnes nommées par l'en-tête) dont la fin tombe dans la plage, en dictionnaire {colonne : valeur} ; None quand le fichier est absent, illisible ou sans ligne de la plage (lecture seule)."""
    try:
        lignes = Path(fichier).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    if not lignes:
        return None
    noms = lignes[0].split("\t")
    if "fin" not in noms or "verdict" not in noms:
        return None
    i_fin = noms.index("fin")
    trouve = None
    for brut in lignes[1:]:
        champs = brut.split("\t")
        if len(champs) <= max(i_fin, noms.index("verdict")):
            continue
        try:
            fin = dt.datetime.fromisoformat(champs[i_fin])
        except ValueError:
            continue
        if plage[0].tzinfo is not None and fin.tzinfo is None:
            fin = fin.astimezone()
        try:
            if plage[0] <= fin <= plage[1]:
                trouve = {nom: (champs[i] if i < len(champs) else "") for i, nom in enumerate(noms)}
        except TypeError:
            continue
    return trouve


def verdict_de_la_nuit(fichier, plage):
    """Le verdict de la dernière ligne de preuve-lourde.tsv dont la fin tombe dans la plage ; None quand il ne se lit pas."""
    ligne = ligne_de_la_nuit(fichier, plage)
    return None if ligne is None else ligne["verdict"]


def section_nuit_trunk(donnees, configuration, plage, t, racine=None):
    """La section « nuit du trunk » (D7 ; test-strategy-switchover-follow-up, D2) : les lignes de nuit_trunk.lignes_matin pour le jour de Paris de la fin de la plage, en lecture seule, sans ligne du juge ;
    le dossier de la tâche est celui du fichier de configuration (preuve-lourde.tsv) ; une source illisible : section dite illisible et code 1."""
    entete = [t("trunk_h"), ""]
    jour = plage[1].date().isoformat()
    try:
        ligne = ligne_de_la_nuit(Path(configuration).parent / "preuve-lourde.tsv", plage)
        verdict = None if ligne is None else ligne["verdict"]
        rouges = [s for s in (ligne or {}).get("suites_rouges", "").split(",") if s]
        lignes = nuit_trunk.lignes_matin(donnees, jour, verdict, rouges)
    except nuit_trunk.Illisible as e:
        return entete + [t("unreadable", source=t("src_trunk"), detail=e.source), ""], True
    # test-strategy-escapes (D6) : les lignes des liens appris et des prises du plancher suivent celles de la nuit du trunk ; une source d'apprentissage illisible est dite sans cacher le reste
    illisible = False
    try:
        suite = echappements.lignes_matin(donnees, jour, racine, configuration, (plage[0], plage[1]))
        if not lignes:      # nuit du trunk vide : les liens appris, les prises et les sorties restent dits, sans la ligne « aucun » seule (argus-couverture N2)
            suite = [l for l in suite if l != "échappements : aucun"]
    except echappements.Illisible as e:
        suite, illisible = ["échappements : source illisible (%s)" % e.source], True
    lignes = lignes + suite
    if not lignes:
        return entete + [t("nodata", source=t("src_trunk")), ""], False
    return entete + ["- " + ligne for ligne in lignes] + [""], illisible


# --- chemin de poussée (test-strategy-push-path-duration, D1 à D5) -----------------------------------------------------------------

CHEMIN_JOURS = 7
CHEMIN_CIBLE_S = 600   # dix minutes (R-20261216-15) : une constante de la règle, pas un réglage
DEBUT_RELEVE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def arrondi(x):
    """L'entier le plus proche, la moitié vers le haut (jamais le round de Python, qui arrondit la moitié au pair)."""
    return math.floor(x + 0.5)


def lire_releve_poussee(chemin):
    """(jour de Paris du début, durée en secondes) d'un relevé ci/avant-poussee/<arbre>.json ; ValueError quand il est illisible."""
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
    return instant.astimezone(PARIS).date(), duree


def jour_lisible_releve(chemin):
    """Le jour de Paris du début d'un relevé dont seule la durée ou la forme est illisible, ou None quand le jour lui-même est illisible."""
    try:
        corps = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    debut = corps.get("debut") if isinstance(corps, dict) else None
    if not isinstance(debut, str) or not DEBUT_RELEVE.fullmatch(debut):
        return None
    try:
        return dt.datetime.strptime(debut, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).astimezone(PARIS).date()
    except ValueError:
        return None


def enveloppes_poussees(journal):
    """({arbre court : durée de l'enveloppe de sa dernière poussée}, état) du journal trunk/poussees.tsv ; état : lu, absent ou illisible. Le septième champ n'est jamais lu (comptage unique)."""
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
    """Lecture seule : la durée du chemin de poussée sur les sept jours de Paris finissant au jour donné (design D1 à D3) ; dictionnaire
    {etat (ok ou aucune donnee), n, mediane_s, maximum_s, au_dela, part, cible_tenue, illisibles, journal (lu, absent, illisible)}."""
    donnees = Path(donnees)
    premier = jour - dt.timedelta(days=CHEMIN_JOURS - 1)
    resultat = {"etat": "aucune donnee", "n": 0, "mediane_s": None, "maximum_s": None, "au_dela": 0, "part": 0, "cible_tenue": None, "illisibles": 0, "journal": "lu"}
    dossier = donnees / "ci" / "avant-poussee"
    try:
        fichiers = sorted(p for p in dossier.glob("*.json") if not p.name.startswith(".")) if dossier.is_dir() else []
    except OSError:
        fichiers = []
    releves = []
    for chemin in fichiers:
        try:
            jour_releve, duree = lire_releve_poussee(chemin)
        except ValueError:
            jour_lu = jour_lisible_releve(chemin)
            if jour_lu is None or premier <= jour_lu <= jour:
                resultat["illisibles"] += 1
            continue
        if premier <= jour_releve <= jour:
            releves.append((chemin.name[:-len(".json")], duree))
    if not releves:
        return resultat
    enveloppes, resultat["journal"] = enveloppes_poussees(donnees / "trunk" / "poussees.tsv")
    echantillons = [duree + enveloppes.get(arbre[:12], 0) for arbre, duree in releves]
    n = len(echantillons)
    au_dela = sum(1 for e in echantillons if e > CHEMIN_CIBLE_S)
    mediane = arrondi(statistics.median(echantillons))
    resultat.update(etat="ok", n=n, mediane_s=mediane, maximum_s=arrondi(max(echantillons)), au_dela=au_dela, part=(200 * au_dela + n) // (2 * n), cible_tenue=mediane <= CHEMIN_CIBLE_S)
    return resultat


def section_chemin_poussee(donnees, plage, t):
    """La section « chemin de poussée » : formate duree_chemin_poussee pour le jour de Paris de la fin de la plage ; relevé ou journal illisible : dit, code 1."""
    entete = [t("path_h"), ""]
    d = duree_chemin_poussee(donnees, plage[1].date())
    lignes = []
    if d["etat"] != "ok":
        lignes.append(t("nodata", source=t("src_path")))
    else:
        lignes.append("- " + t("path_line", n=d["n"], mediane=d["mediane_s"], maxi=d["maximum_s"], k=d["au_dela"], cible=CHEMIN_CIBLE_S, part=d["part"], cible_etat=t("path_met" if d["cible_tenue"] else "path_off")))
        if d["journal"] != "lu":
            lignes.append("- " + t("path_journal_" + ("absent" if d["journal"] == "absent" else "unreadable")))
    if d["illisibles"]:
        lignes.append("- " + t("path_unreadable", n=d["illisibles"]))
    return entete + lignes + [""], bool(d["illisibles"]) or d["journal"] == "illisible"


def assembler(ws, plage, language, t):
    etapes = lab_paths.lab_folder(ws) / "etapes"
    donnees = lab_paths.data_folder(os.environ)
    dossier_ci = donnees / "ci"
    problemes = False
    sorties = [[t("title"), "", t("range", depuis=plage[0].strftime("%Y-%m-%d %H:%M"), jusqu_a=plage[1].strftime("%Y-%m-%d %H:%M")), ""]]
    fusions, p = section_fusions(ws, plage, t)
    sorties.append(fusions)
    problemes |= p
    for section in (section_preuves(dossier_ci, plage, t), section_livraisons(etapes / LIVRAISONS_NOM, plage, t), section_mesures(ws, plage, t), section_delais(ws, plage, t), section_nuit_trunk(donnees, lab_paths.lab_folder(ws) / "portables-mac" / "nuit-trunk.conf", plage, t, ws), section_chemin_poussee(donnees, plage, t), section_depart(ws, plage, t)):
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


def build_parser():
    p = argparse.ArgumentParser(prog="dossier_nuit.py", description="Assemble en lecture seule le dossier de nuit (Markdown sur la sortie standard).")
    add_language_option(p)
    p.add_argument("--depuis", type=heure_argument, help="début de la plage, AAAA-MM-JJ HH:MM, heure de Paris, inclus (défaut : la dernière 22:00)")
    p.add_argument("--jusqu-a", dest="jusqu_a", type=heure_argument, help="fin de la plage, heure de Paris, exclue (défaut : maintenant)")
    p.add_argument("--sortie", help="écrit le dossier dans ce fichier, hors de tout dépôt Git, au lieu de la sortie standard")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)   # une erreur d'usage sort avec le code 2
    t = Messages(CATALOGS, args.language)
    try:
        defaut = plage_par_defaut(os.environ)
        plage = (args.depuis or defaut[0], args.jusqu_a or defaut[1])
        if plage[0] >= plage[1]:
            raise Usage("plage_vide")
        cible = verifier_sortie(args.sortie, t) if args.sortie else None
    except Usage as e:
        print(t(e.cle, **e.champs), file=sys.stderr)
        return 2
    try:
        ws = lab_paths.content_root()
        texte, code = assembler(ws, plage, args.language, t)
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
