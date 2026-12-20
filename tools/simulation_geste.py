#!/usr/bin/env python3
"""PMZilla Lab : la simulation d'un fichier d'étape de l'auteur avant remise (change reduire-gestes-auteur-session, D7 ; R-20261205-45 G3).

    python3 -I tools/simulation_geste.py exemple-etape.zsh

où le fichier est un fichier d'étape zsh bâti sur le gabarit.

Dans l'ordre :
  1. le marqueur « # modele-geste v1 » du gabarit tools/etapes/modele-geste.zsh et son marqueur « CORPS DU FICHIER » : sinon code 3
     « simulation : script hors gabarit (…) » ;
  2. `zsh -n` : sinon code 3 « simulation : syntaxe zsh refusée : <ligne de zsh> » ;
  3. la vérification statique du corps (après « CORPS DU FICHIER ») : chaque commande simple hors d'une ligne `faire` (chaque commande d'un tube ou d'une liste
     `&&`, `||`, `;`, et chaque commande dans `$(…)`, des apostrophes inverses, `<(…)` ou `>(…)`, n'importe où dans la ligne, affectations comprises) commence par un mot de la liste
     fermée de lectures (mots-clés et affectations du shell, [[, [, test, print, echo, printf, local, return, exit, sortir, cd, command -v, date, basename, dirname, ls, true, false, « : »,
     et git avec status, diff, log, rev-parse, show ou worktree list) : sinon code 3 « simulation : commande hors faire, ligne <n> : <mot> » ; git est refusé avec --output ou -o, et
     avec toute option générale autre que -C <dossier>, --no-pager et --no-optional-locks ; une redirection de sortie, sur une ligne `faire` comme ailleurs (elle s'appliquerait à `faire` même
     à blanc), n'est admise que vers /dev/null ou un chemin sous $ETAPE_DIR (ou une duplication de descripteur), sinon code 3 « simulation : redirection hors faire, ligne <n> » ; un
     document intégré (<<) est refusé de même ;
  4. l'essai à blanc : `zsh -f <fichier>` (aucun fichier de démarrage lu) avec un environnement construit ici : HOME, PATH, LANG, ETAPE_A_BLANC=1 et ETAPE_DIR (un dossier
     temporaire), aucune variable de base de données ni DBTEST_PORT, borne de deux minutes.
  5. les quatre contrôles (change workflow-gesture-simulation-checks, R-20261214-41), après l'essai à blanc, quel qu'en soit le résultat, une ligne chacun dans cet ordre :
     « contrôle agents : <verdict> » (aucun run_all.sh ni conteneur pmzilla-ci- ou pmzilla-lab-test-db en cours : pgrep et docker ps), « contrôle revue : <verdict> » (BR et TIP littéraux
     du corps ; si la plage main...TIP touche un chemin de masquage, la clearance du registre : clearance_masquage.py, lecture seule), « contrôle mot de passe : <verdict> » (chaque ligne
     `faire … db_rehearsal.sh up` pose en préfixe les trois variables que db_rehearsal.sh up exige, valeur non vide ; statique, aucune valeur lue ni imprimée) et « contrôle requête :
     <verdict> » (chaque variable REQ_* littérale du corps est planifiée par EXPLAIN dans un serveur PostgreSQL jetable vide : image de docker-compose.yml, étiquette propre, ni port ni
     volume, retiré à tout arrêt, interruption comprise ; jamais la vraie base ni la copie de répétition). <verdict> : vert, vert (<précision>), rouge (<raison>) ou sans objet (<raison>).
     Un contrôle rouge rend la simulation rouge : « simulation : rouge (<k> contrôle(s) rouge(s)) », code 1. Limites : les contrôles lisent l'instant de la simulation (un run lancé après n'est
     vu que par le prérequis du geste) ; le mot de passe est prouvé passé, pas non vide à l'exécution ; un serveur jetable vide ne connaît ni les rôles ni les tables du produit.
Sorties : 0 « simulation : verte (<k> commande(s) en écho) » ; 1 « simulation : rouge (code <n> à blanc) » ou « simulation : rouge (délai dépassé) » ; 2 usage ; 3 refus avant l'essai ;
4 « simulation : zsh introuvable ». Limite : l'essai prouve les chemins, les variables et l'ordre, pas le résultat des vraies commandes. Les fonctions pures (corps_du_script,
verifier_corps) décident ; la sortie ne fait que les imprimer. Bibliothèque standard seule, sans bloc de script uv ; python3 -I.
Remplace : la seule relecture Opus de la règle A4 pour ce qui se simule (elle reste). Retrait : permanent tant que les gestes de l'auteur passent par des fichiers d'étape.
"""
from __future__ import annotations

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
DELAI_ESSAI = 120
MOTS_LIBRES = frozenset({"[[", "[", "test", "print", "echo", "printf", "local", "return", "exit", "sortir", "cd", "date", "basename", "dirname", "ls", "true", "false", ":", "faire"})
MOTS_CLES_DEBUT = frozenset({"if", "then", "elif", "else", "while", "until", "do", "!", "{", "(", "time"})
MOTS_CLES_SANS_COMMANDE = frozenset({"fi", "done", "esac", "}", ")", "for", "case", "select", "function", "in", ";;", "foreach", "end"})
GIT_SOUS_COMMANDES = frozenset({"status", "diff", "log", "rev-parse", "show"})
GIT_OPTIONS_GENERALES = frozenset({"--no-pager", "--no-optional-locks"})
AFFECTATION = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\[[^\]]*\])?\+?=")
REDIRECTION = re.compile(r"^([0-9]*)(>>|>\||>|&>>|&>|<<<|<<|<)(.*)$", re.S)
DEFINITION = re.compile(r"^\s*(?:function\s+([A-Za-z_][A-Za-z0-9_-]*)|([A-Za-z_][A-Za-z0-9_-]*)\s*\(\))")
DUPLICATION = re.compile(r"^[0-9]*>&[0-9-]+$")
VARIABLES_MOT_DE_PASSE = ("PMZILLA_LAB_DB_PASSWORD", "PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW", "PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS")   # celles que db_rehearsal.sh up exige (un test les lit dans ce fichier)
ETIQUETTE_JETABLE = "pmzilla-lab-simulation=1"
DELAI_LECTURE = 60
SHA_LITTERAL = re.compile(r"^[0-9a-f]{40}$")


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


def controle_agents(processus: str | None, conteneurs) -> str:
    if processus is None:
        return "contrôle agents : rouge (processus illisibles)"
    if processus.strip():
        return "contrôle agents : rouge (run_all en cours)"
    if conteneurs is None:
        return "contrôle agents : rouge (Docker injoignable)"
    if conteneurs.strip():
        return "contrôle agents : rouge (conteneur de preuve ou de dbtest en cours)"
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


def controle_mot_de_passe(lignes: list, premiere: int = 1) -> str:
    concernees = 0
    for numero, logique in _lignes_logiques(lignes, premiere):
        if not re.search(r"(^|[\s;&|(])faire\s", logique) or not re.search(r"db_rehearsal\.sh[\"']?\s+up(\s|$)", logique):
            continue
        concernees += 1
        for variable in VARIABLES_MOT_DE_PASSE:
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


def lire_processus() -> str | None:
    code, sortie = _lancer(["pgrep", "-f", "tests/run_all.sh"])
    return sortie if code == 1 else (sortie if code == 0 else None)


def lire_conteneurs():
    """Les noms des conteneurs en cours de preuve ou de dbtest (texte), ou None quand Docker est injoignable."""
    code, sortie = _lancer(["docker", "ps", "--filter", "name=pmzilla-ci-", "--filter", "name=pmzilla-lab-test-db", "--format", "{{.Names}}"])
    return sortie if code == 0 else None


def lire_clearance(decl: dict):
    """(code de masking-range, code de clearance|None) ; (None, None) tant que BR et TIP ne sont pas littéraux."""
    br, tip = decl.get("BR"), decl.get("TIP")
    if not br or tip is None or not SHA_LITTERAL.match(tip):
        return None, None
    racine = _racine()
    outil = str(racine / "tools" / "clearance_masquage.py")
    code_plage, _ = _lancer([sys.executable, "-I", outil, "masking-range", f"main...{tip}", "--repo", str(racine)], cwd=racine)
    if code_plage != 1:
        return (code_plage if code_plage is not None else 4), None
    code, _ = _lancer([sys.executable, "-I", outil, "clearance", f"--branch={br}", f"--tip={tip}", "--json"], cwd=racine)
    return code_plage, (code if code is not None else 4)


def image_jetable() -> str:
    """L'image fixée de docker-compose.yml (la première ligne image:, comme db_container_common.sh)."""
    try:
        texte = (_racine() / "docker-compose.yml").read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"^\s+image:\s*(\S+)", texte, re.M)
    return m.group(1).strip("\"'") if m else ""


class ServeurJetable:
    """Un serveur PostgreSQL vide, démarré à la première requête : étiquette propre, ni port ni volume, aucune variable de la vraie base ; retiré à tout arrêt."""

    def __init__(self):
        self.nom = f"pmzilla-lab-simulation-{os.getpid()}-{int(time.time())}"
        self.tente = False
        self.pret = False

    def demarrer(self):
        image = image_jetable()
        if not image:
            raise ServeurIndisponible("image introuvable")
        self.tente = True
        code, _ = _lancer(["docker", "run", "-d", "--rm", "--network", "none", "--pull", "never", "--name", self.nom, "--label", ETIQUETTE_JETABLE, "-e", "POSTGRES_HOST_AUTH_METHOD=trust", image])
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


def lancer_controles(corps: tuple) -> list:
    """Les quatre lignes de contrôle, dans l'ordre. Le serveur jetable est retiré à tout arrêt (interruption comprise)."""
    lignes, premiere = corps
    decl = declarations(lignes)
    serveur = ServeurJetable()
    anciens = {s: signal.signal(s, _arret_demande) for s in (signal.SIGTERM, signal.SIGINT)}
    try:
        plage, clearance = lire_clearance(decl)
        return [controle_agents(lire_processus(), lire_conteneurs()), controle_revue(decl, plage, clearance), controle_mot_de_passe(lignes, premiere),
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


def simuler(chemin: str) -> int:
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
            lignes, code = conclure(0, lancer_controles(corps), "simulation : rouge (délai dépassé)")
            print("\n".join(lignes))
            return code
    print(sortie, end="" if sortie.endswith("\n") or not sortie else "\n")
    rouge = f"simulation : rouge (code {p.returncode} à blanc)" if p.returncode != 0 else None
    echos = sum(1 for ligne in sortie.split("\n") if ligne.startswith("à blanc : "))
    lignes, code = conclure(echos, lancer_controles(corps), rouge)
    print("\n".join(lignes))
    return code


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0].startswith("-"):
        print("usage : simulation_geste.py <fichier d'étape zsh>")
        return 2
    return simuler(argv[0])


if __name__ == "__main__":
    sys.exit(main())
