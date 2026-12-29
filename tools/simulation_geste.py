#!/usr/bin/env python3
"""la simulation d'un fichier d'étape de l'auteur avant remise.

    python3 -I tools/simulation_geste.py exemple-etape.zsh

où le fichier est un fichier d'étape zsh bâti sur le gabarit.

Dans l'ordre :
  1. le marqueur « # modele-geste v1 » du gabarit tools/etapes/modele-geste.zsh et son marqueur « CORPS DU FICHIER » : sinon code 3
     « simulation : script hors gabarit (…) » ; le bloc (de « DEBUT DU BLOC » à « CORPS DU FICHIER ») est celui du gabarit suivi et le corps ne redéfinit aucune de ses
     fonctions : même refus, avant tout essai ;
  2. `zsh -n` : sinon code 3 « simulation : syntaxe zsh refusée : <ligne de zsh> » ;
  3. la vérification statique du corps (après « CORPS DU FICHIER ») : chaque commande simple hors d'une ligne `faire` (chaque commande d'un tube ou d'une liste
     `&&`, `||`, `;`, et chaque commande dans `$(…)`, des apostrophes inverses, `<(…)` ou `>(…)`, n'importe où dans la ligne, affectations comprises) commence par un mot de la liste
     fermée de lectures (mots-clés et affectations du shell, [[, [, test, print, echo, printf, local, return, exit, sortir, cd, command -v, date, basename, dirname, ls, true, false, « : »,
     et git avec status, diff, log, rev-parse, show ou worktree list) : sinon code 3 « simulation : commande hors faire, ligne <n> : <mot> » ; git est refusé avec --output ou -o, et
     avec toute option générale autre que -C <dossier>, --no-pager et --no-optional-locks ; une redirection de sortie, sur une ligne `faire` comme ailleurs (elle s'appliquerait à `faire` même
     à blanc), n'est admise que vers /dev/null ou un chemin sous $ETAPE_DIR (ou une duplication de descripteur), sinon code 3 « simulation : redirection hors faire, ligne <n> » ; un
     document intégré (<<) est refusé de même ;
  4. l'essai à blanc : `zsh -f <fichier>` (aucun fichier de démarrage lu) avec un environnement construit ici : HOME, PATH, LANG, ETAPE_A_BLANC=1 et ETAPE_DIR (un dossier
     temporaire), aucune variable de base de données, borne de deux minutes.
  5. les quatre contrôles, après l'essai à blanc, quel qu'en soit le résultat, une ligne chacun dans cet ordre :
     « contrôle agents : <verdict> » (aucun processus `launcher_process` ni conteneur `container_filters` en cours : pgrep et docker ps), « contrôle revue : <verdict> » (BR et TIP littéraux
     du corps ; si la plage main...TIP touche un chemin de masquage, la clearance du registre : `clearance_tool`, lecture seule), « contrôle mot de passe : <verdict> » (chaque ligne
     `faire … <rehearsal_script> up` pose en préfixe les variables `password_variables`, valeur non vide ; statique, aucune valeur lue ni imprimée) et « contrôle requête :
     <verdict> » (chaque variable REQ_* littérale du corps est planifiée par EXPLAIN dans un serveur PostgreSQL jetable vide `throwaway_server` : image de `image_file`, étiquette propre, ni port ni
     volume, retiré à tout arrêt, interruption comprise ; jamais la vraie base ni la copie de répétition). <verdict> : vert, vert (<précision>), rouge (<raison>) ou sans objet (<raison>).
     Un contrôle rouge rend la simulation rouge : « simulation : rouge (<k> contrôle(s) rouge(s)) », code 1. Limites : les contrôles lisent l'instant de la simulation (un run lancé après n'est
     vu que par le prérequis du geste) ; le mot de passe est prouvé passé, pas non vide à l'exécution ; un serveur jetable vide ne connaît ni les rôles ni les tables du produit.
Réglages : les neuf clés de la section `simulation_geste` du fichier `workshop.json` à la racine qui porte l'outil, toutes obligatoires, lues par tools/workshop_settings.py après
le contrôle d'usage et avant le fichier d'étape ; une clé absente ou fausse : « simulation : réglage absent ou illisible : <clé> », code 2. Les noms des mots de passe sont aussi portés par
la ligne d'en-tête STEP_PASSWORD_* du fichier d'étape, comparée au réglage (code 3).
Première ligne, sauf erreur d'usage, quand l'outil est copié dans un projet qui a workshop.version : « simulation_geste : version <commit> » si la copie est celle notée dans
tests/laid_copies/laid_files.tsv pour ce commit, sinon « simulation_geste : version NON PROUVÉE (…) ». Sans workshop.version, elle manque. Le code de sortie ne change jamais.
Sorties : 0 « simulation : verte (<k> commande(s) en écho) » ; 1 « simulation : rouge (code <n> à blanc) » ou « simulation : rouge (délai dépassé) » ; 2 usage ; 3 refus avant l'essai ;
4 « simulation : zsh introuvable ». Limite : l'essai prouve les chemins, les variables et l'ordre, pas le résultat des vraies commandes. Les fonctions pures (corps_du_script,
verifier_corps) décident ; la sortie ne fait que les imprimer. Bibliothèque standard seule, sans bloc de script uv ; python3 -I.
Remplace : la seule relecture Opus pour ce qui se simule (elle reste). Retrait : permanent tant que les gestes de l'auteur passent par des fichiers d'étape.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MARQUEUR = "# modele-geste v1"
MARQUEUR_CORPS = "# ===== CORPS DU FICHIER ====="
MARQUEUR_BLOC = "# ===== DEBUT DU BLOC ====="
FONCTIONS_DU_BLOC = frozenset({"faire", "masquer", "masquer_ou_arreter", "arreter", "connues", "ecrire", "fin"})   # le corps ne les redéfinit pas
_NOM_DU_BLOC = r"(?<![\w-])(?:" + "|".join(sorted(FONCTIONS_DU_BLOC)) + r")(?![\w-])"
REDEFINITION = re.compile(   # où que ce soit dans la ligne : « nom() », « a nom () », « function nom », « functions[nom]= »
    _NOM_DU_BLOC + r"(?:\s+[\w-]+)*\s*\(\s*\)" + r"|(?<![\w-])function\s[^{;]*?" + _NOM_DU_BLOC + r"|functions\[\s*[\"']?" + _NOM_DU_BLOC + r"[\"']?\s*\]\+?=")
DELAI_ESSAI = 120
GABARIT = Path(__file__).resolve().parent / "etapes" / "modele-geste.zsh"
MOTS_LIBRES = frozenset({"[[", "[", "test", "print", "echo", "printf", "local", "return", "exit", "sortir", "cd", "date", "basename", "dirname", "ls", "true", "false", ":", "faire", "masquer_ou_arreter"})
MOTS_CLES_DEBUT = frozenset({"if", "then", "elif", "else", "while", "until", "do", "!", "{", "(", "time"})
MOTS_CLES_SANS_COMMANDE = frozenset({"fi", "done", "esac", "}", ")", "for", "case", "select", "function", "in", ";;", "foreach", "end"})
GIT_SOUS_COMMANDES = frozenset({"status", "diff", "log", "rev-parse", "show"})
GIT_OPTIONS_GENERALES = frozenset({"--no-pager", "--no-optional-locks"})
AFFECTATION = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\[[^\]]*\])?\+?=")
REDIRECTION = re.compile(r"^([0-9]*)(>>|>\||>|&>>|&>|<<<|<<|<)(.*)$", re.S)
DEFINITION = re.compile(r"^\s*(?:function\s+([A-Za-z_][A-Za-z0-9_-]*)|([A-Za-z_][A-Za-z0-9_-]*)\s*\(\))")
DUPLICATION = re.compile(r"^[0-9]*>&[0-9-]+$")
SETTINGS_SECTION = "simulation_geste"
# Read in this order: the first one in fault is the one named. `password_prefix` comes before the names it constrains.
SETTINGS_KEYS = {"password_prefix": str, "password_variables": list, "launcher_process": str, "container_filters": list, "container_label": str,
                 "rehearsal_script": str, "clearance_tool": str, "image_file": str, "throwaway_server": str}
VARIABLE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SERVER_NAME = re.compile(r"[a-z0-9][a-z0-9_.-]*")
STEP_PREFIX_MARK = "STEP_PASSWORD_"
DELAI_LECTURE = 60
LAID_COPIES = "tests/laid_copies/laid_files.tsv"   # one line per laid file: path, commit of the version, Git identifier
SHA_LITTERAL = re.compile(r"^[0-9a-f]{40}$")


# --- Les réglages ------------------------------------------------------------------------------------------------------------------------

class SettingRefused(Exception):
    """A missing or wrong setting: the text is what the refusal names."""


def _is_acceptable(key: str, value, settings: dict) -> bool:
    items = value if isinstance(value, list) else [value]
    if not items or any(not item.strip() or item != item.strip() or not item.isprintable() or item.startswith("-") for item in items):
        return False
    if key == "password_prefix":
        return VARIABLE_NAME.fullmatch(value) is not None
    if key == "password_variables":
        return len(set(value)) == len(value) and all(VARIABLE_NAME.fullmatch(name) and name.startswith(settings["password_prefix"]) for name in value)
    if key in ("clearance_tool", "image_file"):
        return not value.startswith("/") and ".." not in value.split("/")
    if key == "throwaway_server":
        return SERVER_NAME.fullmatch(value) is not None
    return True


def load_settings(root: Path) -> dict:
    """The nine settings of the tree `root`; the reader is loaded from the folder of the tool (python3 -I does not add it to the path)."""
    path = Path(__file__).resolve().parent / "workshop_settings.py"
    if not path.is_file():
        raise SettingRefused("tools/workshop_settings.py")
    spec = importlib.util.spec_from_file_location("workshop_settings", path)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    settings = {}
    for key, kind in SETTINGS_KEYS.items():
        try:
            value = reader.read(root, SETTINGS_SECTION, key, kind)
        except reader.SettingsError as error:
            raise SettingRefused(key if f"{SETTINGS_SECTION}.{key}" in str(error) else reader.NAME)
        if not _is_acceptable(key, value, settings):
            raise SettingRefused(key)
        settings[key] = value
    return settings


def expected_step_header(settings: dict) -> str:
    return f"{STEP_PREFIX_MARK}PREFIX=({settings['password_prefix']}); {STEP_PREFIX_MARK}NAMES=({' '.join(settings['password_variables'])})"


def step_header_matches(texte: str, settings: dict) -> bool:
    """Outside the block and the comments, the password names appear on one line only, before the block, the one built from the settings."""
    lines = texte.split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith(MARQUEUR_BLOC))
    body = next(i for i, line in enumerate(lines) if line.strip() == MARQUEUR_CORPS)
    found = [(i, line) for i, line in enumerate(lines) if not start <= i < body and STEP_PREFIX_MARK in line and not line.lstrip().startswith("#")]
    return len(found) == 1 and found[0][0] < start and found[0][1] == expected_step_header(settings)


# --- Lecture d'une ligne : mots, opérateurs, sous-commandes -----------------------------------------------------------------------------------

def _fin_parenthese(texte: str, debut: int) -> int:
    """Indice de la parenthèse fermante qui répond à celle de `debut - 1` (guillemets et apostrophes respectés), ou len(texte) si elle manque."""
    profondeur, i, apostrophe, guillemet = 1, debut, False, False
    while i < len(texte):
        c = texte[i]
        if c == "\\" and not apostrophe:
            i += 2
            continue
        if c == "'" and not guillemet:
            apostrophe = not apostrophe
        elif c == '"' and not apostrophe:
            guillemet = not guillemet
        elif not apostrophe and not guillemet:
            if c == "(":
                profondeur += 1
            elif c == ")":
                profondeur -= 1
                if profondeur == 0:
                    return i
        i += 1
    return len(texte)


def decouper(ligne: str):
    """(éléments, sous-commandes) d'une ligne : éléments = [("w", mot brut) | ("op", opérateur)] ; sous-commandes = les textes de $(…), `…`, <(…) et >(…) hors apostrophes."""
    elements, sous, mot, i, n = [], [], "", 0, len(ligne)
    apostrophe = guillemet = False

    def finir():
        nonlocal mot
        if mot != "":
            elements.append(("w", mot))
            mot = ""

    while i < n:
        c = ligne[i]
        if apostrophe:
            mot += c
            apostrophe = c != "'"
            i += 1
            continue
        if c == "\\":
            mot += ligne[i:i + 2]
            i += 2
            continue
        if c == "'" and not guillemet:
            apostrophe = True
            mot += c
            i += 1
            continue
        if c == '"':
            guillemet = not guillemet
            mot += c
            i += 1
            continue
        if c == "`":
            fin = ligne.find("`", i + 1)
            fin = n if fin < 0 else fin
            sous.append(ligne[i + 1:fin])
            mot += ligne[i:fin + 1]
            i = fin + 1
            continue
        if ligne.startswith("$(", i) or (not guillemet and ligne[i:i + 2] in ("<(", ">(")):
            fin = _fin_parenthese(ligne, i + 2)
            sous.append(ligne[i + 2:fin])
            mot += ligne[i:fin + 1]
            i = fin + 1
            continue
        if guillemet:
            mot += c
            i += 1
            continue
        if c == "#" and mot == "":
            break   # un commentaire
        if c in " \t":
            finir()
            i += 1
            continue
        if c in "|&;" and not (c == "&" and (ligne[i + 1:i + 2] == ">" or ligne[i - 1:i] in (">", "<"))):
            finir()
            double = ligne[i:i + 2]
            operateur = double if double in ("&&", "||", ";;") else c
            elements.append(("op", operateur))
            i += len(operateur)
            continue
        if c == "(" and mot.endswith("=") and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\+?=", mot):   # une affectation de tableau : NOM=(a b c) est un seul mot
            fin = _fin_parenthese(ligne, i + 1)
            sous.extend(decouper(ligne[i + 1:fin])[1])
            mot += ligne[i:fin + 1]
            i = fin + 1
            continue
        if c in "()" and mot == "" :
            elements.append(("w", c))
            i += 1
            continue
        mot += c
        i += 1
    finir()
    return elements, sous


def _sans_guillemets(mot: str) -> str:
    return re.sub(r"^[\"']|[\"']$", "", mot).replace('"', "").replace("'", "")


def _cible_admise(cible: str) -> bool:
    cible = _sans_guillemets(cible)
    return cible == "/dev/null" or cible.startswith(("$ETAPE_DIR/", "${ETAPE_DIR}/"))


def _verifier_segment(mots: list, fonctions=frozenset()):
    """None si le segment est admis, sinon ("commande", mot) ou ("redirection", mot)."""
    restants, i = [], 0
    while i < len(mots):
        m = mots[i]
        if DUPLICATION.match(m):
            i += 1
            continue
        r = REDIRECTION.match(m)
        if r:
            if r.group(2) in ("<<", "<<<"):
                return ("redirection", m)
            cible = r.group(3)
            i += 1
            if cible == "":
                if i >= len(mots):
                    return ("redirection", m)
                cible = mots[i]
                i += 1
            if r.group(2) != "<" and not _cible_admise(cible):
                return ("redirection", cible)
            continue
        restants.append(m)
        i += 1
    while restants and (AFFECTATION.match(restants[0]) or restants[0] in MOTS_CLES_DEBUT):
        restants = restants[1:]
    if restants and re.fullmatch(r"[^()\s]*\)", restants[0]) and restants[0] != ")":   # motif d'un case : « a) » ou « *) »
        restants = restants[1:]
    if not restants:
        return None
    premier = restants[0]
    if premier in MOTS_CLES_SANS_COMMANDE or premier.endswith("()"):
        return None
    if premier == "command":
        return None if restants[1:2] == ["-v"] else ("commande", premier)
    if premier == "git":
        return _verifier_git(restants[1:])
    return None if premier in MOTS_LIBRES or premier in fonctions else ("commande", premier)


def _verifier_git(args: list):
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            i += 2
        elif a in GIT_OPTIONS_GENERALES:
            i += 1
        else:
            break
    if i >= len(args):
        return ("commande", "git")
    sous, suite = args[i], args[i + 1:]
    if any(a == "-o" or a == "--output" or a.startswith("--output=") for a in suite):
        return ("commande", "git")
    if sous in GIT_SOUS_COMMANDES or (sous == "worktree" and suite[:1] == ["list"]):
        return None
    return ("commande", "git")


def verifier_ligne(ligne: str, fonctions=frozenset()):
    """None ou (genre, mot) pour une ligne logique : toutes les commandes simples, celles des sous-commandes comprises. `fonctions` : les noms que le corps définit lui-même."""
    elements, sous = decouper(ligne)
    segment = []
    segments = []
    dans_crochets = False   # [[ a && b ]] : les opérateurs de l'intérieur ne séparent pas des commandes
    for genre, valeur in elements:
        if genre == "w":
            if valeur == "[[":
                dans_crochets = True
            elif valeur == "]]":
                dans_crochets = False
        if genre == "op" and dans_crochets and valeur in ("&&", "||"):
            segment.append(valeur)
        elif genre == "op":
            segments.append(segment)
            segment = []
        else:
            segment.append(valeur)
    segments.append(segment)
    for mots in segments:
        refus = _verifier_segment(mots, fonctions)
        if refus:
            return refus
    for interieur in sous:
        refus = verifier_ligne(interieur, fonctions)
        if refus:
            return refus
    return None


def corps_du_script(texte: str):
    """(lignes du corps, numéro de la première) après la ligne « CORPS DU FICHIER », ou None."""
    lignes = texte.split("\n")
    for i, ligne in enumerate(lignes):
        if ligne.strip() == MARQUEUR_CORPS:
            return lignes[i + 1:], i + 2
    return None


def verifier_corps(lignes: list, premiere: int = 1):
    """None, ou (genre, numéro de ligne, mot) de la première commande ou redirection refusée hors de la liste fermée. Une ligne qui finit par « \\ » est jointe à la suivante."""
    fonctions = frozenset(m.group(1) or m.group(2) for m in (DEFINITION.match(ligne) for ligne in lignes) if m)   # les fonctions du corps : leurs lignes sont vérifiées comme les autres
    i = 0
    while i < len(lignes):
        debut, logique = i, lignes[i]
        while logique.endswith("\\") and i + 1 < len(lignes):
            i += 1
            logique = logique[:-1] + " " + lignes[i]
        refus = verifier_ligne(logique, fonctions)
        if refus:
            return (refus[0], premiere + debut, refus[1])
        i += 1
    return None


def bloc_du_gabarit(texte: str):
    """Les lignes du début du bloc à la ligne « CORPS DU FICHIER » (exclue), ou None."""
    lignes = texte.split("\n")
    debut = next((i for i, ligne in enumerate(lignes) if ligne.startswith(MARQUEUR_BLOC)), None)
    fin = next((i for i, ligne in enumerate(lignes) if ligne.strip() == MARQUEUR_CORPS), None)
    return None if debut is None or fin is None or fin < debut else lignes[debut:fin]


def bloc_conforme(texte: str) -> bool:
    """Le bloc du geste est celui du gabarit suivi, et le corps ne redéfinit aucune de ses fonctions."""
    try:
        attendu = bloc_du_gabarit(GABARIT.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return False
    if attendu is None or bloc_du_gabarit(texte) != attendu:
        return False
    lignes = _lignes_logiques(*corps_du_script(texte))
    return not any(REDEFINITION.search(ligne) for _, ligne in lignes if not ligne.lstrip().startswith("#"))


# --- Les quatre contrôles : décisions pures sur des textes ---------------------------------------------------------------------------------

class ServeurIndisponible(Exception):
    """Le serveur PostgreSQL jetable n'a pas pu démarrer ou répondre."""


def _valeur_litterale(brut: str):
    """Le texte d'une valeur d'affectation (guillemets ôtés), ou None quand elle contient $ ou une apostrophe inverse."""
    brut = brut.strip()
    if len(brut) >= 2 and brut[0] == brut[-1] and brut[0] in "\"'":
        brut = brut[1:-1]
    return None if ("$" in brut or "\x60" in brut) else brut


def declarations(lignes: list) -> dict:
    """Les affectations BR=… et TIP=… du corps (clés présentes seulement si le corps les affecte) ; valeur littérale, ou None si elle n'en est pas une."""
    trouve = {}
    for ligne in lignes:
        m = re.match(r"^(BR|TIP)=(.*)$", ligne)
        if m:
            trouve[m.group(1)] = _valeur_litterale(m.group(2))
    return trouve


def requetes(lignes: list) -> list:
    """[(NOM, valeur|None)] : une entrée par affectation d'une variable REQ_* du corps, dans l'ordre."""
    trouve = []
    for ligne in lignes:
        m = re.match(r"^(REQ_[A-Za-z0-9_]*)=(.*)$", ligne)
        if m:
            trouve.append((m.group(1), _valeur_litterale(m.group(2))))
    return trouve


def controle_agents(processus: str | None, conteneurs, *, settings: dict) -> str:
    if processus is None:
        return "contrôle agents : rouge (processus illisibles)"
    if processus.strip():
        return f"contrôle agents : rouge ({Path(settings['launcher_process']).stem} en cours)"
    if conteneurs is None:
        return "contrôle agents : rouge (Docker injoignable)"
    if conteneurs.strip():
        return f"contrôle agents : rouge ({settings['container_label']} en cours)"
    return "contrôle agents : vert"


def controle_revue(decl: dict, code_plage, code_clearance) -> str:
    if not decl:
        return "contrôle revue : sans objet (aucune branche déclarée)"
    br, tip = decl.get("BR"), decl.get("TIP")
    if not br or tip is None or not SHA_LITTERAL.match(tip):
        return "contrôle revue : rouge (BR et TIP littéraux attendus)"
    if code_plage == 0:
        return "contrôle revue : sans objet (aucun chemin de masquage)"
    if code_plage != 1:
        return f"contrôle revue : rouge (clearance illisible, code {code_plage})"
    if code_clearance == 0:
        return "contrôle revue : vert (clearance admise)"
    if code_clearance == 1:
        return "contrôle revue : rouge (clearance non admise : revue d'Argus absente du registre)"
    return f"contrôle revue : rouge (clearance illisible, code {code_clearance})"


def _lignes_logiques(lignes: list, premiere: int):
    """[(numéro de la première ligne, texte joint)] : une ligne qui finit par « \\ » est jointe à la suivante."""
    i, resultat = 0, []
    while i < len(lignes):
        debut, logique = i, lignes[i]
        while logique.endswith("\\") and i + 1 < len(lignes):
            i += 1
            logique = logique[:-1] + " " + lignes[i]
        resultat.append((premiere + debut, logique))
        i += 1
    return resultat


def controle_mot_de_passe(lignes: list, premiere: int = 1, *, settings: dict) -> str:
    concernees = 0
    rehearsal_up = re.escape(settings["rehearsal_script"]) + r"[\"']?\s+up(\s|$)"
    for numero, logique in _lignes_logiques(lignes, premiere):
        if not re.search(r"(^|[\s;&|(])faire\s", logique) or not re.search(rehearsal_up, logique):
            continue
        concernees += 1
        for variable in settings["password_variables"]:
            if not re.search(r"(^|\s)" + re.escape(variable) + r"=(\"[^\"]+\"|'[^']+'|[^\s\"']+)", logique):
                return f"contrôle mot de passe : rouge (ligne {numero} : {variable} absente)"
    if not concernees:
        return "contrôle mot de passe : sans objet (aucune copie de répétition)"
    return "contrôle mot de passe : vert"


def controle_requete(liste: list, planifier_sql) -> str:
    if not liste:
        return "contrôle requête : sans objet (aucune requête déclarée)"
    for nom, valeur in liste:
        if valeur is None:
            return f"contrôle requête : rouge ({nom} non littérale)"
    for nom, valeur in liste:
        try:
            erreur = planifier_sql(valeur)
        except ServeurIndisponible:
            return "contrôle requête : rouge (serveur jetable indisponible)"
        if erreur:
            return f"contrôle requête : rouge ({nom} : {erreur})"
    return f"contrôle requête : vert ({len(liste)} requête(s))"


def planifier(sql: str, executeur):
    """None si la requête est planifiée par EXPLAIN, sinon la première ligne ERROR de psql. executeur(entree) -> (code, sortie) envoie entree sur l'entrée standard de psql."""
    code, sortie = executeur("EXPLAIN " + sql.strip().rstrip(";") + ";\n")
    if code == 0:
        return None
    for ligne in sortie.splitlines():
        if "ERROR" in ligne:
            return ligne[ligne.index("ERROR"):].strip()
    return f"ERROR:  psql a refusé la requête (code {code})"


def conclure(echos: int, controles: list, essai_rouge=None):
    """(lignes à imprimer, code de sortie) : les quatre lignes de contrôle puis la ligne finale ; l'essai à blanc rouge prime."""
    if essai_rouge:
        return controles + [essai_rouge], 1
    rouges = sum(1 for ligne in controles if ": rouge" in ligne)
    if rouges:
        return controles + [f"simulation : rouge ({rouges} contrôle(s) rouge(s))"], 1
    return controles + [f"simulation : verte ({echos} commande(s) en écho)"], 0


# --- Les lectures des contrôles --------------------------------------------------------------------------------------------------------

def _racine() -> Path:
    return Path(__file__).resolve().parent.parent


def _lancer(arguments: list, entree=None, cwd=None):
    """(code, sortie) d'une commande, ou (None, "") quand elle est introuvable ou dépasse son délai."""
    try:
        r = subprocess.run(arguments, input=entree, capture_output=True, text=True, timeout=DELAI_LECTURE, cwd=cwd, stdin=None if entree is not None else subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None, ""
    return r.returncode, r.stdout + r.stderr


def lire_processus(settings: dict) -> str | None:
    code, sortie = _lancer(["pgrep", "-f", settings["launcher_process"]])
    return sortie if code == 1 else (sortie if code == 0 else None)


def lire_conteneurs(settings: dict):
    """Les noms des conteneurs en cours de preuve (texte), ou None quand Docker est injoignable."""
    filters = [argument for name in settings["container_filters"] for argument in ("--filter", f"name={name}")]
    code, sortie = _lancer(["docker", "ps", *filters, "--format", "{{.Names}}"])
    return sortie if code == 0 else None


def lire_clearance(decl: dict, settings: dict):
    """(code de masking-range, code de clearance|None) ; (None, None) tant que BR et TIP ne sont pas littéraux."""
    br, tip = decl.get("BR"), decl.get("TIP")
    if not br or tip is None or not SHA_LITTERAL.match(tip):
        return None, None
    racine = _racine()
    outil = str(racine / settings["clearance_tool"])
    code_plage, _ = _lancer([sys.executable, "-I", outil, "masking-range", f"main...{tip}", "--repo", str(racine)], cwd=racine)
    if code_plage != 1:
        return (code_plage if code_plage is not None else 4), None
    code, _ = _lancer([sys.executable, "-I", outil, "clearance", f"--branch={br}", f"--tip={tip}", "--json"], cwd=racine)
    return code_plage, (code if code is not None else 4)


def image_jetable(settings: dict) -> str:
    """L'image fixée par le fichier `image_file` (sa première ligne image:)."""
    try:
        texte = (_racine() / settings["image_file"]).read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"^\s+image:\s*(\S+)", texte, re.M)
    return m.group(1).strip("\"'") if m else ""


class ServeurJetable:
    """Un serveur PostgreSQL vide, démarré à la première requête : étiquette propre, ni port ni volume, aucune variable de la vraie base ; retiré à tout arrêt."""

    def __init__(self, settings: dict):
        self.settings = settings
        self.nom = f"{settings['throwaway_server']}-{os.getpid()}-{int(time.time())}"
        self.tente = False
        self.pret = False

    def demarrer(self):
        image = image_jetable(self.settings)
        if not image:
            raise ServeurIndisponible("image introuvable")
        self.tente = True
        code, _ = _lancer(["docker", "run", "-d", "--rm", "--network", "none", "--pull", "never", "--name", self.nom, "--label", f"{self.settings['throwaway_server']}=1", "-e", "POSTGRES_HOST_AUTH_METHOD=trust", image])
        if code != 0:
            raise ServeurIndisponible("démarrage refusé")
        fin = time.time() + DELAI_LECTURE
        while time.time() < fin:
            code, _ = _lancer(["docker", "exec", self.nom, "pg_isready", "-h", "127.0.0.1", "-U", "postgres"])
            if code == 0:
                self.pret = True
                return
            time.sleep(1)
        raise ServeurIndisponible("pas prêt")

    def executeur(self, entree: str):
        code, sortie = _lancer(["docker", "exec", "-i", self.nom, "psql", "-U", "postgres", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-f", "-"], entree=entree)
        if code is None:
            return 1, "ERROR:  psql sans réponse"
        return code, sortie

    def planifier(self, sql: str):
        if not self.pret:
            self.demarrer()
        return planifier(sql, self.executeur)

    def retirer(self):
        if self.tente:
            self.tente = False
            _lancer(["docker", "rm", "-f", "-v", self.nom])   # n'échappe jamais : introuvable ou délai dépassé rendent (None, "")


def _arret_demande(numero, cadre):
    raise SystemExit(128 + numero)


def lancer_controles(corps: tuple, settings: dict) -> list:
    """Les quatre lignes de contrôle, dans l'ordre. Le serveur jetable est retiré à tout arrêt (interruption comprise)."""
    lignes, premiere = corps
    decl = declarations(lignes)
    serveur = ServeurJetable(settings)
    anciens = {s: signal.signal(s, _arret_demande) for s in (signal.SIGTERM, signal.SIGINT)}
    try:
        plage, clearance = lire_clearance(decl, settings)
        return [controle_agents(lire_processus(settings), lire_conteneurs(settings), settings=settings), controle_revue(decl, plage, clearance),
                controle_mot_de_passe(lignes, premiere, settings=settings),
                controle_requete(requetes(lignes), serveur.planifier)]
    finally:
        try:
            serveur.retirer()
        finally:
            for s, ancien in anciens.items():
                signal.signal(s, ancien)


# --- La simulation ----------------------------------------------------------------------------------------------------------------------

def _zsh():
    for chemin in ("/bin/zsh", "/usr/bin/zsh"):
        if os.path.exists(chemin):
            return chemin
    return shutil.which("zsh")


def simuler(chemin: str, settings: dict) -> int:
    try:
        texte = Path(chemin).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("simulation : fichier illisible")
        return 2
    if MARQUEUR not in (ligne.strip() for ligne in texte.split("\n")):
        print("simulation : script hors gabarit (marqueur modele-geste absent)")
        return 3
    corps = corps_du_script(texte)
    if corps is None:
        print("simulation : script hors gabarit (« CORPS DU FICHIER » absent)")
        return 3
    if not bloc_conforme(texte):
        print("simulation : script hors gabarit (le bloc n'est pas celui de tools/etapes/modele-geste.zsh)")
        return 3
    if not step_header_matches(texte, settings):
        print("simulation : script hors gabarit (noms des mots de passe différents du réglage)")
        return 3
    zsh = _zsh()
    if zsh is None:
        print("simulation : zsh introuvable")
        return 4
    r = subprocess.run([zsh, "-n", chemin], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    if r.returncode != 0:
        premiere = (r.stderr.strip().splitlines() or ["erreur de syntaxe"])[0]
        print(f"simulation : syntaxe zsh refusée : {premiere}")
        return 3
    refus = verifier_corps(*corps)
    if refus:
        genre, numero, mot = refus
        if genre == "redirection":
            print(f"simulation : redirection hors faire, ligne {numero}")
        else:
            print(f"simulation : commande hors faire, ligne {numero} : {mot}")
        return 3
    with tempfile.TemporaryDirectory(prefix="simulation-geste-") as dossier:
        env = {"HOME": os.environ.get("HOME", dossier), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "ETAPE_A_BLANC": "1", "ETAPE_DIR": dossier}
        p = subprocess.Popen([zsh, "-f", str(Path(chemin).resolve())], env=env, cwd=dossier, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, start_new_session=True)
        try:
            sortie, _ = p.communicate(timeout=DELAI_ESSAI)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            p.communicate()
            lignes, code = conclure(0, lancer_controles(corps, settings), "simulation : rouge (délai dépassé)")
            print("\n".join(lignes))
            return code
    print(sortie, end="" if sortie.endswith("\n") or not sortie else "\n")
    rouge = f"simulation : rouge (code {p.returncode} à blanc)" if p.returncode != 0 else None
    echos = sum(1 for ligne in sortie.split("\n") if ligne.startswith("à blanc : "))
    lignes, code = conclure(echos, lancer_controles(corps, settings), rouge)
    print("\n".join(lignes))
    return code


def version_line():
    """The version of this very file, or None. In a project that names its version (workshop.version), the commit, given only when the list of laid
    copies holds this file with that commit and its present Git identifier; else the line says that nothing is proved. A VERSION file is never read: a
    number does not say which files ran, and the one of a project is its own."""
    tool = Path(__file__).resolve()
    root = tool.parents[1]
    if not os.path.lexists(root / "workshop.version"):
        return None
    try:
        commit = (root / "workshop.version").read_text(encoding="utf-8").strip()
        content = tool.read_bytes()
        blob = hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()
        rows = [row for row in (root / LAID_COPIES).read_text(encoding="utf-8").splitlines() if row.startswith(f"tools/{tool.name}\t")]
    except (OSError, UnicodeError):
        commit, blob, rows = "", "", []
    if re.fullmatch(r"[0-9a-f]{40}", commit) and rows == [f"tools/{tool.name}\t{commit}\t{blob}"]:
        return f"simulation_geste : version {commit}"
    return f"simulation_geste : version NON PROUVÉE (copie différente de {LAID_COPIES} ou de workshop.version)"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0].startswith("-"):
        print("usage : simulation_geste.py <fichier d'étape zsh>")
        return 2
    line = version_line()
    if line:
        print(line)
    try:
        settings = load_settings(_racine())
    except SettingRefused as refusal:
        print(f"simulation : réglage absent ou illisible : {refusal}")
        return 2
    return simuler(argv[0], settings)


if __name__ == "__main__":
    sys.exit(main())
