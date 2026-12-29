#!/usr/bin/env python3
"""
PMZilla Lab : l'apprentissage des échappements et le plancher avant poussée (change test-strategy-escapes, design D1 à D6, D2b).
Bibliothèque standard seulement ; lancé sous python3 -I par tools/portables_mac.sh (apprendre), par un écrivain mécanique (appliquer), par tests/run_all.sh (socle) et par le dossier de nuit (ligne-matin).

    python3 -I tools/echappements.py apprendre --donnees DATA --jour AAAA-MM-JJ --root WS --lourde FICHIER --suites a,b [--connues x,y] [--instables z]
    python3 -I tools/echappements.py appliquer --donnees DATA --jour AAAA-MM-JJ --root WS [--configuration FICHIER]
    python3 -I tools/echappements.py socle --donnees DATA --root WS [--jour AAAA-MM-JJ] [--configuration FICHIER] [--json]
    python3 -I tools/echappements.py ligne-matin --donnees DATA --jour AAAA-MM-JJ [--root WS] [--configuration FICHIER]

Exemple (les lignes du matin d'une nuit, lecture seule ; remplacer DATA par le dossier de données) :

    python3 -I tools/echappements.py ligne-matin --donnees /tmp/donnees --jour 2026-12-10

apprendre : une suite rouge nouvelle de la nuit (classée par nuit_trunk.mesurer) que le sélecteur n'a pas choisie pour une poussée de la fenêtre de la nuit donne un lien « chemin, suite » par chemin de la plage ;
les liens en attente sont écrits dans DATA/echappements/<jour>.tsv, sans aucune écriture Git. Noms indisponibles (suites vides, preuve lourde absente ou illisible) : code 4, rien n'est écrit.
appliquer : dans le worktree de la branche apprentissage/<AAAAMMJJ>, ajoute à la table apprise les liens absents, retire de la liste du plancher les suites sorties après 14 jours, et commite.
socle : le plancher effectif (liste moins les sorties « sans mesure », « 14 jours » et « budget »), calculé sans rien écrire. ligne-matin : les lignes du matin, en lecture seule.
La nuit n'écrit que les liens en attente : Janus lance appliquer dans un worktree apprentissage/<AAAAMMJJ> quand la ligne du matin nomme cette branche.
Codes : 0 fait, 2 usage, 4 source illisible (rien n'est écrit). Les lignes sont en français.
Limite déclarée (argus-securite S4) : aucun chemin suivi ne contient de tabulation ni de saut de ligne ; un chemin qui en contiendrait donne une ligne de liens mal formée, ignorée et signalée par la ligne du matin.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import zoneinfo
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nuit_trunk  # noqa: E402
import suite_order  # noqa: E402

PARIS = zoneinfo.ZoneInfo("Europe/Paris")
NOM = re.compile(r"[A-Za-z0-9_.-]+")
JOUR = re.compile(r"\d{4}-\d{2}-\d{2}")
SHA = re.compile(r"[0-9a-f]{40}")      # une valeur du journal des poussées : un SHA complet, jamais une option ni une référence (argus-securite S3)
COURT = re.compile(r"[0-9a-f]{4,40}")
LISTE_SOCLE = "tests/socle_poussee.txt"
TABLE = "tests/select_suites_appris.tsv"
BUDGET_DEFAUT = 60
JOURS_DEFAUT = 14
RAISON_NOMS = "échappements : noms des rouges indisponibles, rien appris"


class Illisible(Exception):
    """Une source illisible : le code 4 ; le nom de la source, jamais son contenu."""

    def __init__(self, source):
        super().__init__(source)
        self.source = source


def _lire(chemin, source):
    try:
        return Path(chemin).read_text(encoding="utf-8")
    except (OSError, ValueError):
        raise Illisible(source) from None


def _noms(texte):
    return [n for n in (texte or "").split(",") if n.strip()]


def _jour(texte):
    if not JOUR.fullmatch(texte):
        raise argparse.ArgumentTypeError("jour attendu : AAAA-MM-JJ")
    return texte


def _date(texte):
    return datetime.date.fromisoformat(texte)


def _jour_valide(texte):
    """True quand le texte est une date AAAA-MM-JJ qui existe."""
    if not JOUR.fullmatch(texte):
        return False
    try:
        _date(texte)
    except ValueError:
        return False
    return True


def _git(racine, *args):
    """(code, sortie) d'une commande Git dans le dépôt de la racine ; (None, '') quand Git ne se lance pas."""
    try:
        p = subprocess.run(["git", "-C", str(racine), *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except OSError:
        return None, ""
    return p.returncode, p.stdout


# --- la configuration et le plancher ---------------------------------------------------------------------------------------------------------------

def dossier_du_lab(racine):
    """Le dossier du lab : le parent du workspace, lui-même le parent du dossier Git commun de la racine (comme tools/lab_paths.py) ; depuis un worktree comme depuis le workspace.
    Dépôt illisible : le parent de la racine."""
    code, sortie = _git(racine, "rev-parse", "--path-format=absolute", "--git-common-dir")
    lignes = sortie.splitlines()
    if code == 0 and len(lignes) == 1 and Path(lignes[0]).is_absolute():
        return Path(lignes[0]).parent.parent
    return Path(racine).resolve().parent


def configuration(fichier, racine=None):
    """{"budget_s", "jours"} : les clés socle_budget_s et socle_jours (lignes « clé=valeur », # et lignes vides ignorés) ; fichier absent : les défauts ; valeur mal formée : Illisible.
    Sans fichier donné : nuit-trunk.conf du dossier de la tâche (<dossier du lab>/portables-mac/), celui du dossier de nuit."""
    if fichier is None and racine is not None:
        fichier = dossier_du_lab(racine) / "portables-mac" / "nuit-trunk.conf"
    valeurs = {"budget_s": BUDGET_DEFAUT, "jours": JOURS_DEFAUT}
    if fichier is None or not Path(fichier).exists():
        return valeurs
    cles = {"socle_budget_s": "budget_s", "socle_jours": "jours"}
    for brut in _lire(fichier, "configuration").splitlines():
        ligne = brut.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = (x.strip() for x in ligne.split("=", 1))
        if cle in cles:
            if not re.fullmatch(r"[0-9]+", valeur) or int(valeur) == 0:
                raise Illisible("configuration")
            valeurs[cles[cle]] = int(valeur)
    return valeurs


def lire_liste(racine):
    """Les suites de tests/socle_poussee.txt de la branche main du dépôt de la racine (git show main:, argus-bugs N5 : une branche qui réduit la liste ne réduit pas son plancher), dans l'ordre, sans doublon ;
    la liste de l'arbre quand main ne se lit pas ; Illisible quand la liste manque ou qu'une ligne est mal formée."""
    noms = []
    texte = _lire(Path(racine) / LISTE_SOCLE, "liste du plancher")      # la liste de l'arbre doit exister (une branche qui la supprime rend la source illisible : le lanceur retombe sur la liste de main)
    code, de_main = _git(racine, "show", "main:" + LISTE_SOCLE)
    if code == 0:
        texte = de_main
    for brut in texte.splitlines():
        ligne = brut.split("#", 1)[0].strip()
        if not ligne:
            continue
        if not NOM.fullmatch(ligne):
            raise Illisible("liste du plancher")
        if ligne not in noms:
            noms.append(ligne)
    return noms


def durees(donnees):
    """{suite : secondes estimées} d'après le fichier des durées du lanceur (suite_order, comme tests/run_all.sh : RUN_ALL_DURATIONS quand la variable est posée et non vide) ; fichier absent ou illisible : {}."""
    f = Path(os.environ.get("RUN_ALL_DURATIONS") or Path(donnees) / "mesures" / "run_all-durees.tsv")
    try:
        lignes = f.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    somme = {}
    for (suite, _genre), secondes in suite_order.estimations(lignes).items():
        somme[suite] = somme.get(suite, 0) + secondes
    return somme


def lire_prises(donnees):
    """([(date, suite)], nombre de lignes ignorées) de DATA/echappements/socle.tsv ; absent : ([], 0) ; une ligne mal formée ou à la date impossible est ignorée et comptée."""
    f = Path(donnees) / "echappements" / "socle.tsv"
    if not f.exists():
        return [], 0
    sortie = []
    ignorees = 0
    for brut in _lire(f, "prises").splitlines():
        if not brut.strip():
            continue
        c = brut.split("\t")
        if len(c) >= 2 and _jour_valide(c[0]) and NOM.fullmatch(c[1]):
            sortie.append((c[0], c[1]))
        else:
            ignorees += 1
    return sortie, ignorees


def lire_instants(donnees):
    """([(instant avec décalage, suite, arbre court)], nombre de lignes ignorées) de DATA/echappements/socle-instants.tsv (jumelle de socle.tsv : un instant ISO de Paris avec décalage, la suite, l'arbre court) ;
    absent : ([], 0) ; une ligne mal formée est ignorée et comptée, jamais la source entière."""
    f = Path(donnees) / "echappements" / "socle-instants.tsv"
    if not f.exists():
        return [], 0
    sortie = []
    ignorees = 0
    for brut in _lire(f, "prises").splitlines():
        if not brut.strip():
            continue
        c = brut.split("\t")
        try:
            instant = datetime.datetime.fromisoformat(c[0])
        except ValueError:
            instant = None
        if len(c) == 3 and instant is not None and instant.tzinfo is not None and NOM.fullmatch(c[1]):
            sortie.append((instant.astimezone(PARIS), c[1], c[2]))
        else:
            ignorees += 1
    return sortie, ignorees


def _dans_le_rapport(instant, plage):
    """Une prise est dite au rapport dont la plage commence après la fin du rapport précédent (la fin moins 24 heures) et finit après elle : une prise de l'après-midi arrive au rapport du matin suivant, jamais à deux.
    Les intervalles de deux rapports consécutifs sont semi-ouverts et contigus : aucune prise n'est perdue, pas même celle de la minute qui précède le début de la plage (H-9)."""
    debut, fin = plage
    return min(debut, fin - datetime.timedelta(hours=24)) <= instant < fin


def prises_du_rapport(donnees, jour, plage=None):
    """([suites prises dites au rapport du jour], nombre de lignes ignorées) : une prise n'est dite que dans UN rapport du matin (constat 1 d'Argus au sommet 4428735d1, D2b).
    Une ligne de socle.tsv qui a sa jumelle dans socle-instants.tsv (même jour de Paris, même suite, même arbre) n'est comptée que par l'instant : l'instant est dans la plage (début inclus, fin exclue) ;
    sans plage, le jour de Paris de l'instant est le jour du rapport. Une ancienne ligne sans jumelle n'est dite qu'au rapport du jour de la ligne."""
    jours, ignorees_j = lire_prises(donnees)
    instants, ignorees_i = lire_instants(donnees)
    # arbres des lignes du jour : relus avec leur colonne (lire_prises ne garde que la date et la suite)
    f = Path(donnees) / "echappements" / "socle.tsv"
    brutes = []
    if f.exists():
        for brut in _lire(f, "prises").splitlines():
            c = brut.split("\t")
            if len(c) >= 2 and _jour_valide(c[0]) and NOM.fullmatch(c[1]):
                brutes.append((c[0], c[1], c[2] if len(c) > 2 else ""))
    libres = list(instants)
    sans_jumelle = []
    for (d, s, a) in brutes:
        jumelle = next((x for x in libres if x[0].date().isoformat() == d and x[1] == s and x[2] == a), None)
        if jumelle is None:
            sans_jumelle.append((d, s))
        else:
            libres.remove(jumelle)
    dites = []
    for (instant, s, _a) in instants:
        dedans = _dans_le_rapport(instant, plage) if plage else instant.date().isoformat() == jour
        if dedans:
            dites.append((instant, s))
    dites.sort(key=lambda x: x[0])
    suites = [s for (_i, s) in dites] + [s for (d, s) in sans_jumelle if d == jour]
    return suites, ignorees_j + ignorees_i


def prises(donnees):
    """[(date, suite)] de DATA/echappements/socle.tsv ; absent : [] ; une ligne mal formée est ignorée."""
    return lire_prises(donnees)[0]


def lire_liens(donnees, jour=None):
    """([(chemin, suite, main après court, jour du fichier)], nombre de lignes ignorées) des fichiers DATA/echappements/<jour>.tsv (un seul jour quand il est donné) ;
    une ligne qui n'a pas trois colonnes, ou à la suite mal formée, est ignorée et comptée (argus-bugs N4), jamais la source entière."""
    dossier = Path(donnees) / "echappements"
    fichiers = [dossier / (jour + ".tsv")] if jour else sorted(dossier.glob("*.tsv")) if dossier.is_dir() else []
    liens = []
    ignorees = 0
    for f in fichiers:
        if not _jour_valide(f.stem) or not f.exists():
            continue
        for brut in _lire(f, "liens appris").splitlines():
            if not brut.strip() or brut.startswith("#"):
                continue
            c = brut.split("\t")
            if len(c) != 3 or not c[0] or not NOM.fullmatch(c[1]):
                ignorees += 1
                continue
            liens.append((c[0], c[1], c[2], f.stem))
    return liens, ignorees


def en_attente(donnees, jour=None):
    """[(chemin, suite, main après court, jour du fichier)] des fichiers DATA/echappements/<jour>.tsv (un seul jour quand il est donné) ; une ligne mal formée est ignorée."""
    return lire_liens(donnees, jour)[0]


def entree_du_socle(racine, suite):
    """La date de Paris du dernier commit qui a ajouté la ligne de la suite dans la liste du plancher (une remise après une sortie compte depuis la remise) ; None quand l'historique ne se lit pas (clone superficiel, dépôt cassé, aucun commit d'ajout)."""
    code, sortie = _git(racine, "rev-parse", "--is-shallow-repository")
    if code != 0 or sortie.strip() != "false":
        return None
    motif = r"([[:space:]#]|$)"
    code, sortie = _git(racine, "log", "--format=%H %aI", "-G^" + re.escape(suite) + motif, "--", LISTE_SOCLE)
    if code != 0:
        return None
    ajout = re.compile(r"^\+" + re.escape(suite) + r"(\s|#|$)")
    for ligne in sortie.splitlines():      # du plus récent au plus ancien
        if not ligne.strip():
            continue
        h, _, date = ligne.partition(" ")
        c, diff = _git(racine, "show", "--format=", "-U0", h, "--", LISTE_SOCLE)
        if c != 0:
            return None
        if any(ajout.match(l) for l in diff.splitlines()):
            try:
                return datetime.datetime.fromisoformat(date).astimezone(PARIS).date()
            except ValueError:
                return None
    return None


def socle(donnees, racine, jour=None, fichier_configuration=None):
    """Le plancher du jour (design D3 à D5) : {"format": 1, "socle", "duree_s", "budget_s", "sorties": [{"suite", "raison"}]}. Ordre des sorties : sans mesure, 14 jours, puis budget (la plus lente d'abord)."""
    jour = jour or datetime.datetime.now(PARIS).date().isoformat()
    conf = configuration(fichier_configuration, racine)
    liste = lire_liste(racine)
    mesures = durees(donnees)
    sorties = []
    restantes = []
    for suite in liste:
        if suite not in mesures:
            sorties.append({"suite": suite, "raison": "sans mesure"})
        else:
            restantes.append(suite)
    tout_prises = prises(donnees)
    escapes = en_attente(donnees)
    gardees = []
    for suite in restantes:
        entree = entree_du_socle(racine, suite)
        if entree is None:
            gardees.append(suite)   # historique illisible : jamais retirée par défaut
            continue
        dates = [entree] + [_date(d) for (d, s) in tout_prises if s == suite] + [_date(j) for (_p, s, _c, j) in escapes if s == suite]
        if (_date(jour) - max(dates)).days >= conf["jours"]:
            sorties.append({"suite": suite, "raison": "14 jours"})
        else:
            gardees.append(suite)
    restantes = gardees
    while restantes and sum(mesures[s] for s in restantes) > conf["budget_s"]:
        plus_lente = max(restantes, key=lambda s: (mesures[s], -restantes.index(s)))
        restantes.remove(plus_lente)
        sorties.append({"suite": plus_lente, "raison": "budget"})
    return {"format": 1, "socle": restantes, "duree_s": int(round(sum(mesures[s] for s in restantes))), "budget_s": conf["budget_s"], "sorties": sorties}


def retirees_du_jour(racine, jour):
    """Les suites que le commit d'apprentissage de la nuit a retirées de la liste du plancher (« 14 jours ») ; lecture de Git, [] quand rien ne se lit."""
    code, sortie = _git(racine, "log", "--format=%H", "--fixed-strings", "--grep=(nuit " + jour + ")", "--", LISTE_SOCLE)
    if code != 0:
        return []
    retirees = []
    for h in sortie.split():
        code, diff = _git(racine, "show", "--format=", "-U0", h, "--", LISTE_SOCLE)
        if code != 0:
            continue
        for l in diff.splitlines():
            if l.startswith("-") and not l.startswith("---"):
                nom = l[1:].split("#", 1)[0].strip()
                if NOM.fullmatch(nom) and nom not in retirees:
                    retirees.append(nom)
    return retirees


# --- les lignes du matin (design D6) ---------------------------------------------------------------------------------------------------------------

def lignes_matin(donnees, jour, racine=None, fichier_configuration=None, plage=None):
    """Les lignes du matin de la nuit du jour, en lecture seule. Liens et prises toujours ; avec la racine, aussi les sorties du plancher, recalculées. Les prises sont celles dont l'instant tombe dans la plage
    (deux datetimes de Paris, début inclus, fin exclue : une prise de la journée arrive au rapport du matin, jamais à deux ; argus-couverture N1, D2b). Une ligne mal formée est ignorée et dite."""
    liens, ignorees = lire_liens(donnees, jour)
    lignes = []
    if liens:
        lignes.append("échappements : %d liens appris (nuit %s)" % (len(liens), jour))
        lignes += ["  %s → %s" % (p, s) for (p, s, _c, _j) in sorted(liens)]
        lignes.append("échappements : branche apprentissage/%s attend appliquer (Janus)" % jour.replace("-", ""))
    else:
        lignes.append("échappements : aucun")
    raisons = Path(donnees) / "echappements" / (jour + ".raisons")
    if raisons.is_file():
        lignes += [l for l in _lire(raisons, "raisons").splitlines() if l.strip()]
    du_jour, prises_ignorees = prises_du_rapport(donnees, jour, plage)
    if ignorees or prises_ignorees:
        lignes.append("échappements : %d ligne(s) ignorée(s) (source d'apprentissage mal formée)" % (ignorees + prises_ignorees))
    if du_jour:
        lignes.append("socle : %d prises (%s)" % (len(du_jour), ", ".join(dict.fromkeys(du_jour))))
    if racine is not None:
        try:
            s = socle(donnees, racine, jour, fichier_configuration)
            conf = configuration(fichier_configuration, racine)
            mesures = durees(donnees)
            avant = [x for x in lire_liste(racine) if x in mesures and x not in {e["suite"] for e in s["sorties"] if e["raison"] == "sans mesure"}]
            avant = [x for x in avant if x not in {e["suite"] for e in s["sorties"] if e["raison"] == "14 jours"}]
            total = sum(mesures[x] for x in avant)
            for e in s["sorties"]:
                if e["raison"] == "sans mesure":
                    lignes.append("socle : %s sortie (sans mesure)" % e["suite"])
                elif e["raison"] == "budget":
                    lignes.append("socle : budget dépassé (%d s > %d s), %s sortie" % (int(round(total)), conf["budget_s"], e["suite"]))
                    total -= mesures[e["suite"]]
        except (Illisible, ValueError):
            pass
        lignes += ["socle : %s retirée (14 jours sans échappement)" % n for n in retirees_du_jour(racine, jour)]
    return lignes


# --- apprendre (design D1) -------------------------------------------------------------------------------------------------------------------------

def _instant_paris(texte):
    return datetime.datetime.fromisoformat(texte).replace(tzinfo=PARIS)


def fenetre(lourde):
    """(début de la ligne précédente ou None, début de la ligne de la nuit) de la preuve lourde, en UTC ; Illisible quand le fichier manque ou que la dernière ligne ne se lit pas."""
    lignes = [l for l in _lire(lourde, "preuve lourde").splitlines() if l.strip() and not l.startswith("debut\t")]
    if not lignes:
        raise Illisible("preuve lourde")
    try:
        nuit = _instant_paris(lignes[-1].split("\t")[0]).astimezone(datetime.timezone.utc)
        precedent = _instant_paris(lignes[-2].split("\t")[0]).astimezone(datetime.timezone.utc) if len(lignes) > 1 else None
    except ValueError:
        raise Illisible("preuve lourde") from None
    return precedent, nuit


def poussees_de_la_fenetre(donnees, debut, fin):
    """[(main avant, main après, arbre court)] des lignes de cause « poussee » de DATA/trunk/poussees.tsv dont la date est après le début et au plus à la fin ; fichier absent : [] ; illisible : Illisible.
    Une ligne dont main avant ou main après n'est pas un SHA de 40 hexadécimaux est ignorée (argus-securite S3 : aucune option Git n'atteint git diff ni le sélecteur)."""
    f = Path(donnees) / "trunk" / "poussees.tsv"
    if not f.exists():
        return []
    trouvees = []
    for brut in _lire(f, "poussées").splitlines():
        c = brut.split("\t")
        if len(c) < 6 or c[5] != "poussee":
            continue
        try:
            date = datetime.datetime.fromisoformat(c[0].replace("Z", "+00:00"))
        except ValueError:
            continue
        if (debut is None or date > debut) and date <= fin and SHA.fullmatch(c[2]) and SHA.fullmatch(c[3]):
            trouvees.append((c[2], c[3], c[4]))
    return trouvees


def choisies_par_le_selecteur(racine, avant, apres):
    """(code, suites) du sélecteur du dépôt de la racine sur la plage ; code None quand il ne se lance pas."""
    script = Path(racine) / "tools" / "select_suites.py"
    try:
        p = subprocess.run([sys.executable, "-I", str(script), "--range", avant + "..." + apres, "--root", str(racine)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except OSError:
        return None, set()
    suites = set()
    if p.returncode in (0, 3):   # code 3 : le sélecteur liste les suites touchées (change test-strategy-code3-touched-first) ; une suite coupée au lancement qui devient rouge s'apprend
        for l in p.stdout.splitlines():
            m = re.match(r"select_suites : ([A-Za-z0-9_.-]+) : ", l)
            if m:
                suites.add(m.group(1))
    return p.returncode, suites


def lancees_avant_poussee(donnees, court):
    """Les suites que le relevé avant poussée de l'arbre court dit lancées (<donnees>/ci/avant-poussee/<arbre>.json, produit.lancees) ; vide quand le relevé manque ou ne se lit pas."""
    dossier = Path(donnees) / "ci" / "avant-poussee"
    if not COURT.fullmatch(court or "") or not dossier.is_dir():
        return set()
    noms = set()
    for f in sorted(dossier.glob(court + "*.json")):
        try:
            corps = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        produit = corps.get("produit") if isinstance(corps, dict) else None
        lancees = produit.get("lancees") if isinstance(produit, dict) else None
        if isinstance(lancees, list):
            noms.update(s for s in lancees if isinstance(s, str))
    return noms


def apprendre(donnees, jour, racine, lourde, suites, connues, instables):
    """Rend (liens, raisons) ; Illisible (code 4) avant toute écriture quand les noms ou une source manquent."""
    if not suites or lourde is None:
        raise Illisible("noms des rouges")
    debut, fin = fenetre(lourde)
    nouvelles = nuit_trunk.mesurer(suites, connues, instables)["nouvelles"]
    poussees = poussees_de_la_fenetre(donnees, debut, fin)
    raisons = []
    liens = {}
    if not poussees:
        raisons.append("échappements : aucune poussée dans la fenêtre, rien appris")
    for avant, apres, court in poussees if nouvelles else []:
        code, choisies = choisies_par_le_selecteur(racine, avant, apres)
        if code not in (0, 3):
            if "échappements : sélection illisible, rien appris" not in raisons:
                raisons.append("échappements : sélection illisible, rien appris")
            continue
        lancees = lancees_avant_poussee(donnees, court)   # lancées avant la poussée (plancher, reste) : pas un échappement du sélecteur (argus-bugs N2)
        manquantes = [s for s in nouvelles if s not in choisies and s not in lancees]
        if not manquantes:
            continue
        c, sortie = _git(racine, "diff", "--name-only", "--no-renames", "-z", "--end-of-options", avant + "..." + apres, "--")
        if c != 0:
            if "échappements : sélection illisible, rien appris" not in raisons:
                raisons.append("échappements : sélection illisible, rien appris")
            continue
        for chemin in (p for p in sortie.split("\0") if p):
            for s in manquantes:
                liens.setdefault((chemin, s), apres[:12])
    return [(p, s, c) for (p, s), c in sorted(liens.items())], raisons


def ecrire(chemin, texte):
    chemin = Path(chemin)
    if texte:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
    elif chemin.exists():
        chemin.unlink()


# --- appliquer (design D2) -------------------------------------------------------------------------------------------------------------------------

def appliquer(donnees, jour, racine, fichier_configuration):
    racine = Path(racine)
    code, branche = _git(racine, "symbolic-ref", "-q", "--short", "HEAD")
    if code != 0 or branche.strip() != "apprentissage/" + jour.replace("-", ""):
        raise Illisible("branche d'apprentissage")
    attente = en_attente(donnees, jour)
    chemin_table = racine / TABLE
    table_texte = _lire(chemin_table, "table apprise") if chemin_table.exists() else ""
    entete = [l for l in table_texte.splitlines() if l.startswith("#")]
    existants = set()
    for l in table_texte.splitlines():
        if l.strip() and not l.startswith("#"):
            c = l.split("\t")
            if len(c) != 2:
                raise Illisible("table apprise")
            existants.add((c[0], c[1]))
    ajoutes = {(p, s) for (p, s, _c, _j) in attente} - existants
    sorties = [e["suite"] for e in socle(donnees, racine, jour, fichier_configuration)["sorties"] if e["raison"] == "14 jours"]
    if not ajoutes and not sorties:
        print("apprentissage : rien à commiter")
        return 0
    fichiers = []
    if ajoutes:
        lignes = entete + ["%s\t%s" % pr for pr in sorted(existants | ajoutes)]
        chemin_table.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        fichiers.append(TABLE)
    if sorties:
        chemin_liste = racine / LISTE_SOCLE
        gardees = [l for l in _lire(chemin_liste, "liste du plancher").splitlines() if l.split("#", 1)[0].strip() not in sorties]
        chemin_liste.write_text("\n".join(gardees) + "\n", encoding="utf-8")
        fichiers.append(LISTE_SOCLE)
    message = "apprentissage : %d liens, %d sorties du socle (nuit %s)" % (len(ajoutes), len(sorties), jour)
    if _git(racine, "add", "--", *fichiers)[0] != 0 or _git(racine, "commit", "-q", "-m", message, "--", *fichiers)[0] != 0:
        raise Illisible("commit")
    print(message)
    return 0


# --- la ligne de commande --------------------------------------------------------------------------------------------------------------------------

def parser():
    p = argparse.ArgumentParser(prog="echappements.py", description="Apprentissage des échappements et plancher avant poussée.")
    sp = p.add_subparsers(dest="commande", required=True)

    def commun(s, jour=True, jour_requis=True, root=True, config=False):
        s.add_argument("--donnees", required=True)
        if jour:
            s.add_argument("--jour", type=_jour, required=jour_requis)
        if root:
            s.add_argument("--root", required=jour_requis or config)
        if config:
            s.add_argument("--configuration")
        return s

    a = commun(sp.add_parser("apprendre"))
    a.add_argument("--lourde")
    a.add_argument("--suites", default="")
    a.add_argument("--connues", default="")
    a.add_argument("--instables", default="")
    commun(sp.add_parser("appliquer"), config=True)
    s = sp.add_parser("socle")
    s.add_argument("--donnees", required=True)
    s.add_argument("--root", required=True)
    s.add_argument("--jour", type=_jour)
    s.add_argument("--configuration")
    s.add_argument("--json", action="store_true")
    m = sp.add_parser("ligne-matin")
    m.add_argument("--donnees", required=True)
    m.add_argument("--jour", type=_jour, required=True)
    m.add_argument("--root")
    m.add_argument("--configuration")
    return p


def principal(argv):
    try:
        args = parser().parse_args(argv)
    except SystemExit as sortie:
        return 2 if sortie.code not in (0, None) else 0
    try:
        if args.commande == "apprendre":
            liens, raisons = apprendre(args.donnees, args.jour, args.root, args.lourde, _noms(args.suites), _noms(args.connues), _noms(args.instables))
            dossier = Path(args.donnees) / "echappements"
            ecrire(dossier / (args.jour + ".tsv"), "".join("%s\t%s\t%s\n" % l for l in liens))
            ecrire(dossier / (args.jour + ".raisons"), "".join(r + "\n" for r in raisons))
            print("échappements : %d liens appris (nuit %s)" % (len(liens), args.jour))
            return 0
        if args.commande == "appliquer":
            return appliquer(args.donnees, args.jour, args.root, args.configuration)
        if args.commande == "socle":
            r = socle(args.donnees, args.root, args.jour, args.configuration)
            if args.json:
                print(json.dumps(r, ensure_ascii=False))
            else:
                print("socle : " + (", ".join(r["socle"]) or "aucune") + " (%d s sur %d s)" % (r["duree_s"], r["budget_s"]))
                for e in r["sorties"]:
                    print("socle : %s sortie (%s)" % (e["suite"], e["raison"]))
            return 0
        for l in lignes_matin(args.donnees, args.jour, args.root, args.configuration):
            print(l)
        return 0
    except Illisible as e:
        print("echappements : source illisible : " + e.source, file=sys.stderr)
        return 4
    except ValueError:      # une date impossible donnée en argument
        print("echappements : source illisible : date", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
