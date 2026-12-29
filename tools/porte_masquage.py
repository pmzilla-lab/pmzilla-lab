#!/usr/bin/env python3
"""PMZilla Lab : la porte du masquage (change trains-sans-auteur, tranche 2, design D8 à D11, D14 ; R-20261128-34 (2), R-20261130-25 (2)).

    python3 -I tools/porte_masquage.py verifier <branche> [--json] [--language fr|en]

Exemple :

    python3 -I tools/porte_masquage.py verifier feat/ma-branche --json

Une branche de masquage ne passe que si : (1) le change propre de la branche porte une prédiction de mesure (`prediction-masquage.json`), lue à origin/main et inchangée au
sommet ; (2) une revue Opus complète est enregistrée pour le sommet exact (en-tête lu par tools/revues_entetes.py) ; (3) la mesure RECALCULÉE au sommet exact, sur le jeu
synthétique, reste dans la bande de la prédiction. Le recalcul n'est jamais lu d'un fichier : `mesurer` exporte origin/main et le sommet (git archive) dans un dossier jetable
du dossier temporaire du système, lance dans chaque arbre le mode `mesure-masquage` de SON tools/ci_local.sh (ses migrations, son chargeur, son lecteur : aucune règle de masquage
n'est copiée ici) et lit sur la sortie standard les lignes `ci_passage : mesure masquage : <vue> : <cellules> <masquees> <publiees-sur-main>`. Aucune donnée réelle, aucun fichier écrit
hors du dossier jetable, aucune commande qui enregistre une mesure. La mesure sur les données réelles reste le geste de l'auteur (R-20261118-17).

Fonctions de service : `comparer(prediction, mesure)` (pure, D10), `mesurer(repo, sommet)` (D9), `porte(repo, branche, sommet, mesure=True, dossier_revues=None)` (D11 ; le dossier des
revues ne s'injecte que par cet argument, jamais en ligne de commande ; `mesure=False` saute le recalcul : le passage automatique l'utilise, le train recalcule).

Codes de sortie (D14) : 0 conforme, 1 refusée, 2 usage, 4 calcul impossible. Hors de tools/finish_codes.yaml (ce n'est pas un script de fin).
Remplace : l'exclusion `masquage` du passage automatique (change auto-pass-masking-guard), qui écartait toute branche de masquage. Retrait : permanent tant qu'une branche de masquage
peut être prise par le passage automatique.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

# Sous `python3 -I`, le dossier du script n'est pas dans sys.path : le dossier de ce fichier, liens suivis, passe en tête avant l'import des modules voisins.
_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)

import lab_paths  # noqa: E402
import refus_tronc  # noqa: E402   # la règle de la date des dossiers d'archive : une seule fonction (change_du_chemin)
import revues_entetes  # noqa: E402
from messages import Messages  # noqa: E402
from porte_masquage_messages import CATALOGS  # noqa: E402

FORMAT = 1
BASE = "refs/remotes/origin/main"
FICHIER_PREDICTION = "prediction-masquage.json"
CAUSES = ("vue-absente-de-la-mesure", "vue-non-predite", "hors-bande", "ecart-infini", "demasquees-interdites", "demasquees-inconnues", "vue-nouvelle")
CAUSE_INCONNUE = "demasquees-inconnues"   # une clé masquée sur main sans ligne au sommet, ou ambiguë : la porte ne conclut jamais (étape `mesure` impossible)
CAUSE_NOUVELLE = "vue-nouvelle"           # la seule cause qui ne bloque pas (D5)
CONTRAT = "contrats/vues.json"
RAISON_ABSENTE = "masquage-prediction-absente"
RAISON_MODIFIEE = "masquage-prediction-modifiee"
RAISON_REVUE = "masquage-revue-absente"
RAISON_ECART = "masquage-mesure-ecart"
DELAI_ARBRE = 1800   # secondes par arbre : le conteneur de la mesure (D9)
DECISION = re.compile(r"R-\d{8}-\d{2,}")
DOSSIER_CHANGES = "openspec/changes/"
LIGNE_MESURE = re.compile(r"^ci_passage : mesure masquage : (\S+) : (\d+) (\d+)$")
LIGNE_CLE = re.compile(r"^ci_passage : cle masquage : (\S+) : (\S+) : ([0-9a-f]{64}) : (masquee|publiee)$")


def _nombre(valeur):
    return isinstance(valeur, (int, float)) and not isinstance(valeur, bool)


def lire_prediction(texte):
    """La prédiction de D8 lue d'un texte JSON : le dictionnaire, ou None quand elle est illisible ou invalide (format autre que 1, clé en trop ou en moins,
    vue nommée deux fois, `min` au-dessus de `max`, `permises` sans identifiant du registre en `decision`, compte absolu : toute clé de plus est refusée)."""
    try:
        objet = json.loads(texte)
        if not isinstance(objet, dict) or set(objet) != {"format", "vues", "decision"} or objet["format"] != FORMAT:
            return None
        vues, decision = objet["vues"], objet["decision"]
        if not isinstance(vues, list) or not vues or (decision is not None and not (isinstance(decision, str) and DECISION.fullmatch(decision))):
            return None
        noms = set()
        for vue in vues:
            if not isinstance(vue, dict) or set(vue) != {"vue", "masquees_ecart_pct", "demasquees"}:
                return None
            nom, bande = vue["vue"], vue["masquees_ecart_pct"]
            if not isinstance(nom, str) or not nom or nom in noms:
                return None
            noms.add(nom)
            if not isinstance(bande, dict) or set(bande) != {"min", "max"} or not _nombre(bande["min"]) or not _nombre(bande["max"]) or bande["min"] > bande["max"]:
                return None
            if vue["demasquees"] not in ("aucune", "permises") or (vue["demasquees"] == "permises" and decision is None):
                return None
        return objet
    except (ValueError, TypeError, KeyError):
        return None


def _inconnues_et_demasquees(vue):
    """(demasquees, inconnues) d'une vue de main présente dans la mesure (D3) : les clés masquées sur main (colonne, empreinte) publiées au sommet, puis celles absentes au sommet ou ambiguës
    (la même clé deux fois dans un arbre) ; une vue absente du sommet a toutes ses clés masquées inconnues. Une clé n'est comptée qu'une fois."""
    def etats(cles):
        par_cle = {}
        for colonne, empreinte, etat in cles or ():
            par_cle.setdefault((colonne, empreinte), []).append(etat)
        return par_cle
    main, branche = etats(vue["cles_main"]), etats(vue["cles_branche"])
    demasquees = inconnues = 0
    for cle, etats_main in main.items():
        if "masquee" not in etats_main:
            continue
        if vue["cles_branche"] is None or len(etats_main) > 1 or cle not in branche or len(branche[cle]) > 1:
            inconnues += 1
        elif branche[cle][0] == "publiee":
            demasquees += 1
    return demasquees, inconnues


def comparer(prediction, mesure):
    """La comparaison pure de D10 et du compte croisé (D3 à D5) : `prediction` None applique l'invariant par défaut (aucune cellule masquée sur main n'est publiée, sans bande) ; une entrée par vue
    prédite, puis par vue mesurée non prédite (en invariant : une par vue mesurée). Un écart n'est jamais arrondi dans sa bande (calcul exact en fractions). Résultat : `mode` (`invariant` ou `prediction`)
    et, par vue, `demasquees` et `inconnues` (entiers)."""
    mesurees = {v["vue"]: v for v in mesure.get("vues", [])}
    predites = {} if prediction is None else {v["vue"]: v for v in prediction.get("vues", [])}
    vues = []

    def entree(nom, ecart, dans, demasquees, inconnues, cause, mesuree=None):
        sortie = {"vue": nom, "ecart_pct": None if ecart is None else float(ecart), "dans_la_bande": dans, "demasquees": demasquees, "inconnues": inconnues, "cause": cause}
        if cause == CAUSE_NOUVELLE:
            sortie["cellules"], sortie["masquees"] = mesuree["cellules"], mesuree["masquees_branche"]
        return sortie

    ordre = list(predites) + [nom for nom in mesurees if nom not in predites]
    for nom in ordre:
        mesuree = mesurees.get(nom)
        prevue = predites.get(nom)
        if mesuree is None:
            vues.append(entree(nom, None, False, 0, 0, "vue-absente-de-la-mesure"))
            continue
        if mesuree["cles_main"] is None:      # D5 : une vue absente de main n'y compte jamais 0 cellule masquée
            vues.append(entree(nom, None, False, 0, 0, CAUSE_NOUVELLE if mesuree["dans_contrat"] else "vue-non-predite", mesuree))
            continue
        demasquees, inconnues = _inconnues_et_demasquees(mesuree)
        if prediction is not None and prevue is None:
            vues.append(entree(nom, None, False, demasquees, inconnues, "vue-non-predite"))
            continue
        if prevue is None:      # invariant : aucune bande ; D3 décide
            cause = "demasquees-interdites" if demasquees > 0 else (CAUSE_INCONNUE if inconnues > 0 else None)
            vues.append(entree(nom, None, cause is None, demasquees, inconnues, cause))
            continue
        if mesuree["cles_branche"] is None:      # vue prédite perdue par la branche
            vues.append(entree(nom, None, False, demasquees, inconnues, "vue-absente-de-la-mesure"))
            continue
        avant, apres = mesuree["masquees_main"], mesuree["masquees_branche"]
        ecart = None
        cause = None
        if avant == 0:
            if apres == 0:
                ecart = Fraction(0)
            else:
                cause = "ecart-infini"
        else:
            ecart = Fraction(apres - avant, avant) * 100
        dans = False
        if ecart is not None:
            bande = prevue["masquees_ecart_pct"]
            dans = Fraction(str(bande["min"])) <= ecart <= Fraction(str(bande["max"]))
            if not dans:
                cause = "hors-bande"
        if cause is None and prevue["demasquees"] == "aucune":
            if demasquees > 0:
                cause = "demasquees-interdites"
            elif inconnues > 0:
                cause = CAUSE_INCONNUE   # un clé inconnue ne prouve pas « aucune cellule publiée » : jamais conforme (fermé par défaut)
        vues.append(entree(nom, ecart, dans, demasquees, inconnues, cause))
    return {"format": FORMAT, "mode": "invariant" if prediction is None else "prediction", "conforme": all(v["cause"] in (None, CAUSE_NOUVELLE) for v in vues), "vues": vues}


def _git(repo, *args, entree=None):
    fait = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, input=entree, timeout=120)
    if fait.returncode != 0:
        raise RuntimeError(f"git {args[0]} : {fait.stderr.strip()}")
    return fait.stdout


def _lire_a(repo, revision, chemin):
    """Le texte du fichier à la révision, ou None quand le fichier y est absent ; une erreur de Git lève."""
    _git(repo, "rev-parse", "--verify", f"{revision}^{{commit}}")
    if not _git(repo, "ls-tree", "--name-only", revision, "--", chemin).strip():
        return None
    return _git(repo, "cat-file", "blob", f"{revision}:{chemin}")


def _chemin_premier(nom):
    return f"{DOSSIER_CHANGES}{nom}/{FICHIER_PREDICTION}"


def _etat_des_changes(repo, revision):
    """{change: {"premier": bool, "archive": bool, "predictions": [chemins]}} lu dans l'arbre de la révision, sous openspec/changes/ (D1, D3) ; le nom d'un chemin d'archive perd sa date
    par la fonction unique de tools/refus_tronc.py. Un fichier posé directement sous openspec/changes/ ou sous archive/ n'appartient à aucun change."""
    etat = {}
    for chemin in _git(repo, "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", revision, "--", DOSSIER_CHANGES).splitlines():
        entree = _entree_de_chemin(chemin)
        if entree is None:
            continue
        nom, archive = entree
        e = etat.setdefault(nom, {"premier": False, "archive": False, "predictions": []})
        e["archive" if archive else "premier"] = True
        if chemin.endswith("/" + FICHIER_PREDICTION):
            e["predictions"].append(chemin)
    return etat


def _entree_de_chemin(chemin):
    """(nom du change, sous l'archive ?) d'un chemin sous openspec/changes/, ou None."""
    morceaux = chemin[len(DOSSIER_CHANGES):].split("/")
    if len(morceaux) < 2 or (morceaux[0] == "archive" and len(morceaux) < 3):
        return None
    return refus_tronc.change_du_chemin(chemin), morceaux[0] == "archive"


def _changes_touches(repo, base, sommet):
    """D1 : les noms lus des chemins de git diff --name-status -M <base> <sommet> sous openspec/changes/, les deux chemins d'un renommage compris. Le nom de la branche n'est pas lu."""
    noms = set()
    for ligne in _git(repo, "-c", "core.quotepath=false", "diff", "--name-status", "-M", base, sommet, "--", DOSSIER_CHANGES).splitlines():
        for chemin in ligne.split("\t")[1:]:
            entree = _entree_de_chemin(chemin)
            if entree is not None:
                noms.add(entree[0])
    return sorted(noms)


def _predictions_de(repo, revision, etat, nom):
    """{chemin: texte} des fichiers de prédiction du change à la révision."""
    return {chemin: _lire_a(repo, revision, chemin) for chemin in etat.get(nom, {"predictions": []})["predictions"]}


def examiner(repo, sommet):
    """D1 à D3 : les changes de la plage, le change propre, la prédiction appliquée et les refus de prédiction. Rend `changes` (noms triés), `propres` (noms triés), `appliquee` (nom ou None),
    `prediction` (le dictionnaire valide lu à origin/main du change propre seul, ou None), `a_comparer` (False quand rien ne se compare), `raisons` (codes, chacun une fois),
    `creees` ([(change, chemin lu à origin/main sinon premier chemin)] des refus `masquage-prediction-absente`) et `impossible` (`prediction` pour deux changes propres, sinon None). Lève sur un doute."""
    base = _git(repo, "merge-base", BASE, sommet).strip()
    changes = _changes_touches(repo, base, sommet)
    etat_base, etat_sommet, etat_main = (_etat_des_changes(repo, r) for r in (base, sommet, BASE))
    propres = [n for n in changes if not etat_base.get(n, {}).get("archive")
               and ((etat_sommet.get(n, {}).get("premier") and not etat_base.get(n, {}).get("premier"))
                    or (not etat_sommet.get(n, {}).get("premier") and etat_sommet.get(n, {}).get("archive")))]
    modifiee, absente, creees = False, False, []
    for nom in changes:
        sur_main, au_sommet = _predictions_de(repo, BASE, etat_main, nom), _predictions_de(repo, sommet, etat_sommet, nom)
        premier = _chemin_premier(nom)
        texte_premier = sur_main.get(premier)
        crees = [c for c in au_sommet if c not in sur_main]
        invalide = [c for c, t in sur_main.items() if lire_prediction(t) is None]     # D3 : invalide à origin/main, refusée pour tout change de la plage, propre ou seulement touché
        if invalide:
            absente = True
            creees.append((nom, invalide[0]))
        if texte_premier is not None:
            if not au_sommet or any(t != texte_premier for t in au_sommet.values()):
                modifiee = True
            if premier not in au_sommet:      # D3 : le premier chemin retiré n'est excusé que par des copies d'archive aux mêmes octets (le déplacement par l'archive)
                copies_d_archive = all((_entree_de_chemin(c) or (None, False))[1] for c in au_sommet)
                if copies_d_archive and all(t == texte_premier for t in au_sommet.values()):
                    crees = []
                elif not copies_d_archive:
                    modifiee = True
        elif sur_main:      # change déjà archivé sur main : seules ses copies, inchangées, sans aucun autre fichier
            if any(au_sommet.get(c) != t for c, t in sur_main.items()) or crees:
                modifiee = True
        if crees:
            absente = True
            if not any(n == nom for n, _ in creees):      # D4 : la ligne du chemin une seule fois par change
                creees.append((nom, next(iter(sur_main), premier)))
    prediction, appliquee, a_comparer, impossible = None, None, True, None
    if len(propres) > 1:
        impossible, a_comparer = "prediction", False
    elif propres:
        texte = _lire_a(repo, BASE, _chemin_premier(propres[0]))
        if texte is not None:
            prediction = lire_prediction(texte)
            if prediction is None:      # invalide à origin/main : refusée par la boucle ci-dessus, rien à comparer
                a_comparer = False
            else:
                appliquee = propres[0]
    return {"changes": changes, "propres": propres, "appliquee": appliquee, "prediction": prediction, "a_comparer": a_comparer, "impossible": impossible,
            "raisons": ([RAISON_ABSENTE] if absente else []) + ([RAISON_MODIFIEE] if modifiee else []), "creees": creees}


def _dossier_des_revues():
    return revues_entetes._dossier_par_defaut()   # D11 : le dossier par défaut de tools/revues_entetes.py, appelé et non recopié


def _exporter(repo, revision, dossier):
    """Exporte l'arbre de la révision dans le dossier jetable (git archive vers tar, sans fichier intermédiaire)."""
    archive = subprocess.Popen(["git", "-C", str(repo), "archive", "--format=tar", revision], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    extraction = subprocess.run(["tar", "-x", "-C", str(dossier)], stdin=archive.stdout, capture_output=True)
    archive.stdout.close()
    erreur = archive.stderr.read()
    archive.stderr.close()
    if archive.wait() != 0 or extraction.returncode != 0:
        raise RuntimeError(f"export de {revision} : {erreur.decode('utf-8', 'replace').strip()}")


def _mesure_de_l_arbre(dossier, nom, repo):
    """{vue: {cellules, masquees, cles}} lu sur la sortie standard du mode `mesure-masquage` du ci_local.sh de l'arbre, jamais d'un fichier. Le script est celui de l'arbre exporté (son propre code) ;
    l'arbre exporté n'a pas de dépôt Git : le script est lancé depuis le dépôt, dont il lit les objets pour archiver le commit qu'on lui donne (le sommet exact, ou main résolu).
    Lève quand une vue n'a pas autant de clés `masquee` que de cellules masquées comptées (D3)."""
    script = Path(dossier) / "tools" / "ci_local.sh"
    if not script.is_file():
        raise RuntimeError("tools/ci_local.sh absent de l'arbre")
    fait = subprocess.run(["bash", str(script), "mesure-masquage", nom], cwd=str(repo), capture_output=True, text=True, timeout=DELAI_ARBRE, stdin=subprocess.DEVNULL)
    if fait.returncode != 0:
        raise RuntimeError(f"mesure-masquage : code {fait.returncode}")
    lignes = analyser_lignes(fait.stdout)
    if not lignes:
        raise RuntimeError("mesure-masquage : aucune ligne de mesure")
    verifier_coherence(lignes)
    return lignes


def analyser_lignes(texte):
    """{vue: {"cellules": n, "masquees": n, "cles": [(colonne, empreinte, etat)]}} lu sur les lignes de mesure d'un arbre (la sortie du mode `mesure-masquage` de tools/ci_local.sh) : les lignes de
    compte `ci_passage : mesure masquage : <vue> : <cellules> <masquees>` et les lignes de clé `ci_passage : cle masquage : <vue> : <colonne> : <empreinte> : masquee|publiee` (D3) ; le même lecteur
    sert la mesure de la porte et l'alerte précoce de la phase base (ci/passage.sh). Une ligne d'une autre forme (la marque « - », trois nombres, une empreinte mal formée) n'est pas lue. Une clé sans
    ligne de compte donne une entrée sans compte (`cellules` None), que `verifier_coherence` refuse. Vide quand aucune ligne n'est lue."""
    vues = {}
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        compte, cle = LIGNE_MESURE.match(ligne), LIGNE_CLE.match(ligne)
        if compte:
            entree = vues.setdefault(compte.group(1), {"cellules": None, "masquees": None, "cles": []})
            entree["cellules"], entree["masquees"] = int(compte.group(2)), int(compte.group(3))
        elif cle:
            vues.setdefault(cle.group(1), {"cellules": None, "masquees": None, "cles": []})["cles"].append((cle.group(2), cle.group(3), cle.group(4)))
    return vues


def verifier_coherence(vues):
    """D3 : le nombre de clés `masquee` d'une vue égale son compte de cellules masquées ; sinon la mesure de l'arbre est impossible (lève)."""
    for nom, vue in vues.items():
        if vue["masquees"] is None or sum(1 for cle in vue["cles"] if cle[2] == "masquee") != vue["masquees"]:
            raise RuntimeError(f"mesure-masquage : clés incohérentes pour {nom}")


def noms_du_contrat(texte):   # texte None : contrat absent
    """Les noms de vues de `contrats/vues.json` (ensemble vide quand le texte est absent ou illisible : une vue nouvelle n'y est alors jamais nommée, D5)."""
    try:
        return {v["name"] for v in json.loads(texte)["views"]}
    except (ValueError, TypeError, KeyError):
        return set()


def assembler_mesure(sur_main, sur_sommet, contrat=None):
    """Les vues de la mesure (D3, D5) : une entrée par vue de main ou du sommet, avec ses clés par arbre ; une vue absente d'un arbre y a ses comptes et ses clés à None (jamais 0 : une vue nouvelle
    n'est pas une vue à 0 cellule masquée sur main). `contrat` : l'ensemble des noms de `contrats/vues.json` au sommet (None : aucun)."""
    vues = []
    for vue in list(sur_sommet) + [v for v in sur_main if v not in sur_sommet]:
        main, sommet = sur_main.get(vue), sur_sommet.get(vue)
        vues.append({"vue": vue, "cellules": (sommet or main)["cellules"],
                     "masquees_main": None if main is None else main["masquees"], "masquees_branche": None if sommet is None else sommet["masquees"],
                     "cles_main": None if main is None else main["cles"], "cles_branche": None if sommet is None else sommet["cles"],
                     "dans_contrat": vue in (contrat or ())})
    return vues


def mesurer(repo, sommet):
    """La mesure de D9 en mémoire : origin/main et le sommet exact exportés dans un dossier jetable (retiré à toute sortie), le mode `mesure-masquage` de chaque arbre lancé dans
    l'arbre. Toute vue de main ou du sommet entre dans la mesure avec ses clés ; absente d'un arbre, ses comptes et ses clés y sont None (D5, refusée ou acceptée par `comparer`, jamais devinée).
    Le contrat des vues est lu dans l'arbre du sommet. Lève quand un arbre ne se mesure pas."""
    main = _git(repo, "rev-parse", "--verify", f"{BASE}^{{commit}}").strip()
    arbre = _git(repo, "rev-parse", "--verify", f"{sommet}^{{tree}}").strip()
    with tempfile.TemporaryDirectory(prefix="porte-masquage-") as racine:
        resultats = []
        for nom, revision in (("main", main), ("sommet", sommet)):
            dossier = Path(racine) / nom
            dossier.mkdir()
            _exporter(repo, revision, dossier)
            resultats.append(_mesure_de_l_arbre(dossier, revision, repo))
    contrat = noms_du_contrat(_lire_a(repo, sommet, CONTRAT))      # le contrat du sommet, lu dans les objets Git (jamais d'un fichier)
    sur_main, sur_sommet = resultats
    vues = assembler_mesure(sur_main, sur_sommet, contrat)
    return {"format": FORMAT, "sommet": sommet, "arbre": arbre, "main": main, "donnees": "synthetiques", "vues": vues}


def porte(repo, branche, sommet, mesure=True, dossier_revues=None):
    """La porte de D11, en lecture seule : les changes de la plage (le nom de la branche n'est jamais lu, `branche` ne sert qu'à l'affichage), la prédiction du change propre, la revue, la mesure recalculée, puis la comparaison. Chaque étape tourne et chaque raison est listée, dans cet ordre ;
    une étape qui ne peut pas tourner (Git, fichier illisible, exception) nomme `impossible` et laisse les autres refus. Sans prédiction à origin/main ni au sommet, la porte applique l'invariant par
    défaut (aucune cellule masquée sur main n'est publiée, D4) ; une prédiction invalide à origin/main, ou créée par la branche seule, est refusée (`masquage-prediction-absente`) et ne se compare pas.
    `mesure=False` saute l'étape 3."""
    raisons, impossible, comparaison, predite, a_comparer = [], None, None, None, False
    changes, appliquee = [], None
    try:
        plage = examiner(repo, sommet)
        changes, appliquee, predite, a_comparer = plage["changes"], plage["appliquee"], plage["prediction"], plage["a_comparer"]
        raisons.extend(plage["raisons"])
        impossible = plage["impossible"]
    except Exception:   # tout doute est un calcul impossible, jamais une exception hors de la fonction
        impossible, a_comparer = "prediction", False
    try:
        dossier = Path(dossier_revues) if dossier_revues is not None else _dossier_des_revues()
        if not revues_entetes.revue_complete_au_sommet(sommet, dossier):   # routes-gardes-sensibles, D5 : le lecteur partagé de tools/revues_entetes.py
            raisons.append(RAISON_REVUE)
    except Exception:
        impossible = impossible or "revue"
    if mesure and a_comparer:
        try:
            comparaison = comparer(predite, mesurer(repo, sommet))
            if any(v["cause"] == CAUSE_INCONNUE for v in comparaison["vues"]):
                impossible = impossible or "mesure"   # B2 : une clé inconnue ne prouve pas « aucune cellule publiée » : jamais conforme
            if any(v["cause"] not in (None, CAUSE_INCONNUE, CAUSE_NOUVELLE) for v in comparaison["vues"]):
                raisons.append(RAISON_ECART)
        except Exception:
            impossible = impossible or "mesure"
    etat = "impossible" if impossible else ("refuse" if raisons else "conforme")
    return {"format": FORMAT, "branche": branche, "sommet": sommet, "etat": etat, "raisons": raisons, "impossible": impossible, "comparaison": comparaison, "changes": changes, "prediction_appliquee": appliquee}


def _sommet_de(repo, branche):
    for revision in (f"refs/heads/{branche}", f"refs/remotes/origin/{branche}"):
        try:
            return _git(repo, "rev-parse", "--verify", f"{revision}^{{commit}}").strip()
        except Exception:
            continue
    return None


def _nombre_texte(valeur):
    return f"{valeur:g}"


def verifier(args, repo):
    t = Messages(CATALOGS, args.language)
    sommet = _sommet_de(repo, args.branche)
    if sommet is None:
        print(t("unknown_branch", branch=args.branche), file=sys.stderr)
        return 4
    debut = time.monotonic()
    resultat = porte(repo, args.branche, sommet)
    duree = time.monotonic() - debut
    code = {"conforme": 0, "refuse": 1}.get(resultat["etat"], 4)
    if args.json:
        print(json.dumps(resultat, ensure_ascii=False, indent=2))
        return code
    try:
        plage = examiner(repo, sommet)
    except Exception:
        plage = None
    if resultat["changes"]:
        print(t("change_read", change=", ".join(resultat["changes"])))
    else:
        print(t("change_none"))
    if plage is not None and len(plage["propres"]) > 1:
        print(t("several_own", changes=", ".join(plage["propres"])))
    elif resultat["prediction_appliquee"] is not None:
        print(t("applied", change=resultat["prediction_appliquee"]))
    else:
        print(t("applied_none"))
    if resultat["comparaison"] is not None:
        print(t("mode_" + resultat["comparaison"]["mode"]))
        print(t("recomputed", n=len(resultat["comparaison"]["vues"]), s=f"{duree:.0f}"))
        for vue in resultat["comparaison"]["vues"]:
            if vue["cause"] == CAUSE_NOUVELLE:
                print(t("new_view", view=vue["vue"], masked=vue["masquees"], cells=vue["cellules"]))
    if resultat["etat"] == "conforme":
        print(t("conforming", branch=args.branche, tip=sommet[:12]))
        return code
    for raison in resultat["raisons"]:
        print(t("refused", branch=args.branche, label=t("reason:" + raison)))
        if raison == RAISON_ABSENTE and plage is not None:
            for _nom, chemin in plage["creees"]:
                print(t("path_read", path=chemin))
    if resultat["comparaison"] is not None:
        try:
            bandes = {v["vue"]: v["masquees_ecart_pct"] for v in plage["prediction"]["vues"]}
        except Exception:
            bandes = {}
        for vue in resultat["comparaison"]["vues"]:
            if vue["cause"] in (None, CAUSE_NOUVELLE):
                continue
            bande = bandes.get(vue["vue"])
            if resultat["comparaison"]["mode"] == "invariant":
                print(t("view_invariant", view=vue["vue"], unmasked=vue["demasquees"], unknown=vue["inconnues"], cause=vue["cause"]))
                continue
            print(t("view", view=vue["vue"], gap="?" if vue["ecart_pct"] is None else f"{vue['ecart_pct']:.1f}",
                    min="?" if bande is None else _nombre_texte(bande["min"]), max="?" if bande is None else _nombre_texte(bande["max"]), cause=vue["cause"]))
    if resultat["etat"] == "impossible":
        print(t("impossible", step=resultat["impossible"]))
    return code


def main(argv):
    analyseur = argparse.ArgumentParser(prog="porte_masquage.py", description="La porte du masquage (design D11).")
    analyseur.add_argument("--language", choices=("fr", "en"), default="fr")
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    v = commandes.add_parser("verifier", help="calcule la porte d'une branche")
    v.add_argument("branche")
    v.add_argument("--json", action="store_true")
    try:
        args = analyseur.parse_args(argv)
    except SystemExit as sortie:
        return sortie.code if isinstance(sortie.code, int) else 2
    try:
        return verifier(args, Path.cwd())
    except Exception as erreur:   # jamais d'exception hors de l'outil : un calcul qui ne peut pas tourner sort 4
        print(f"porte_masquage : calcul impossible ({type(erreur).__name__})", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
