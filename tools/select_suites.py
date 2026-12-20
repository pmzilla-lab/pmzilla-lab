#!/usr/bin/env python3
"""Sélecteur de suites : lit les chemins de l'index Git et dit quelles suites de tests/ lancer (lancement ciblé, tests/run_all.sh --staged).

    python3 tools/select_suites.py [--root DOSSIER]
    python3 tools/select_suites.py --range <base>...<sommet> [--root DOSSIER]
    python3 tools/select_suites.py --openspec-readers [--root DOSSIER]

Règles (design.md D4 du change workflow-tooling) :
  - un chemin dans le dossier d'une suite (tests/<suite>/) sélectionne cette suite ; un script de test shell listé dans
    tests/suites_shell.txt (une ligne « chemin nom interprète » par suite) sélectionne sa suite shell ;
  - un chemin que le texte d'un fichier de test d'une suite nomme (chemin, ou nom de module pour un .py ou .sh, ou nom de fichier pour
    les autres) sélectionne cette suite ;
  - les suites qui parcourent tous les fichiers suivis (identifiants_personnels, secret_scan) sont toujours sélectionnées ;
  - la garde des lecteurs d'openspec/ (tests/select_suites/test_openspec_readers.py) balaie tous les fichiers de tests/ : un chemin sous
    tests/<suite>/, quelle que soit la suite, sélectionne aussi la suite « select_suites » (R-20261119-05), si elle existe ; la liste
    déclarée tests/openspec_readers.txt aussi (sans exiger l'exécution complète). Un fichier de
    tools/ ou de docs/ seul ne la sélectionne pas. Remplace : rien. Retrait : quand ce balayage ne parcourt plus tests/ ;
  - le manuel généré (change user-manual) : un script .py ou .sh directement sous tools/, une commande de .claude/commands/ ou le
    fichier docs/pmzilla/manuel.md sélectionne en plus la suite « manual ». Ce renfort ne tient pas lieu de suite du chemin : un script
    qu'aucun test ne nomme exige toujours l'exécution complète, et le manuel est le seul fichier de documentation qui sélectionne une suite ;
  - Mothra (mothra-slices, D10, tranche 0) : avec la suite npm déclarée par la ligne SUITES_NPM=(<dossier>:<nom> …) de tests/run_all.sh (entrée mal
    formée : code 2), un fichier .ts ou .tsx sous mothra/ sélectionne cette suite seule ; tout autre chemin sous mothra/ sélectionne cette suite
    et les suites que ses chemins nomment ; mothra/package-lock.json et mothra/.node-version sélectionnent aussi « composants » ;
    contrats/vues.json, contrats/cas-parite.json, contrats/cas-masquage.json et contrats/schemas/ sélectionnent la suite npm et « flow_views ». Un chemin ainsi cartographié
    n'exige jamais l'exécution complète ; mothra/<sous-dossier>/package.json (R-20261101-02) ne cherche que son chemin complet, plus
    « run_all » et « composants » (mothra/package.json et les chemins plus profonds gardent la recherche par nom) ; sans la ligne, un chemin de Mothra l'exige ; un changement du lanceur l'exige aussi ;
  - l'arbre de tickets (dossier _bmad-output/initiative-pmzilla-lab/) et openspec/changes/ ne sélectionnent aucune suite (design D3 de
    reduire-gestes-auteur-preuve-courte : la suite « backlog » tourne dans la preuve lourde de la nuit), comme la documentation ;
  - documentation seule (docs/, openspec/, README.md, Markdown de _bmad-output/) : rien de plus ;
  - change tests du train à la demande (R-20261209-128) : (a) les suites du train (
    outils_figes, ci_local et ci_local_* sauf la mesure du masquage) ne sont sélectionnées que si la branche touche un chemin du train (liste CHEMINS_TRAIN et dossiers de
    tests de ces suites), raison « train touché (<chemin>) » ; sinon elles sont écartées (elles tournent la nuit sur main et dans le train), sauf celle qu'une suite de
    tests/suites_protection.txt déclare ou que les seules suites du train nomment pour un chemin hors liste (doute) ; (b) une branche dont tous les chemins sont sous .claude/ (hors
    .claude/commands/) ou sont un fichier de consignes (hors mothra/) sélectionne settings_deny, identifiants_personnels, secret_scan et pilot, raison « réglages de session
    seuls », plus, pour un fichier de consignes, les suites dont un test le nomme (calculées à chaque lancement) ; un changement de réglages selon son sens (retrait d'une règle deny, ajout d'une règle allow, tout changement de crochet) ou dont le contenu ne se lit pas exige l'exécution complète, un ajout de règle deny seul non ; (c) un chemin de classe
    classé par tools/voie_protegee.py (la liste unique et celle du masquage) exige l'exécution complète (porte complète d'une branche sensible) ;
  - tout autre chemin qu'aucune suite ne nomme, et, hors les cas (b) et (c) ci-dessus, tout changement de CLAUDE.md, du fichier de réglages, du lanceur et de sa liste de suites
    shell (tests/suites_shell.txt), des hooks, des
    modules qu'importe le hook pre-commit (tools/secret_scan.py, tools/sensitive_names.py) ou du sélecteur, exige l'exécution complète
    (sûr par défaut).

Table apprise (change test-strategy-escapes, D2) : tests/select_suites_appris.tsv (chemin, suite) ajoute les suites liées aux chemins, après toutes les autres règles (celle du train comprise) ; elle n'en retire aucune
et ne change aucun code 3 ; absente : vide ; illisible ou mal formée : code 3 ; un lien vers une suite inexistante est ignoré et nommé sur stderr.

Sortie : une ligne « select_suites : <suite> : <raison> » par suite (code 0), ou « select_suites : exécution complète requise : <chemins> »
(code 3), suivie alors des lignes « select_suites : <suite> : <raison> » des gardes toujours sélectionnées, des suites de tests/suites_protection.txt et des suites dont un test est touché (repli, réserve 273). Code 2 : usage, hors dépôt Git, ou liste des suites shell mal formée (numéro de ligne dans le message). Le sélecteur ne lance aucun test, n'écrit aucun fichier et ne lit que l'index (ou la plage), tests/ et, par le classeur tools/voie_protegee.py, les listes des chemins sensibles et du masquage.
Limites assumées : une suite qui n'exerce un fichier que par une chaîne d'imports est manquée ; un test qui nomme un fichier dans un
commentaire sélectionne sa suite pour rien. Ces manques n'atteignent jamais main (le runner complet du train sur l'arbre intégré et pre-push
exigent un lancement complet vert).

Option --range <base>...<sommet> (change targeted-suites-admission, D3) : mêmes règles, mêmes sorties et mêmes codes, appliquées aux chemins de
« git diff --name-only --no-renames -z <base>...<sommet> » (lu dans le dépôt de --root), et aux tests de --root, sans lire l'index. Plage
absente, mal formée ou illisible : code 2. Remplace : rien. Retrait : tombe avec tests/run_all.sh --branch, son seul appelant avec le train.

Option --openspec-readers (change light-spec-finish, D6) : liste, sans lire l'index, les suites qui lisent le dossier OpenSpec, une ligne
« select_suites : <suite> : <raison> » chacune (code 0 ; 2 usage, hors dépôt, ou liste absente ou mal formée ; jamais 3). Règle (question Q10) :
(a) les gardes toujours sélectionnées (« garde toujours sélectionnée ») ; (b) les suites de la liste déclarée tests/openspec_readers.txt
(« déclarée (tests/openspec_readers.txt) »). Une ligne de la liste est « <suite> » éventuellement suivie de « # pourquoi », ou
« !<suite> : <raison> » pour une suite que le balayage de garde signale sans qu'elle lise openspec/ (jamais lancée). Le sélecteur ne lit que
cette liste ; la garde est tests/select_suites/test_openspec_readers.py, qui échoue quand une suite lit openspec/ sans être déclarée.

Exemple :
    python3 tools/select_suites.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # lecture seule : l'import du classeur voisin n'écrit aucun fichier .pyc
sys.path.insert(0, str(Path(__file__).resolve().parent))   # sous python -I le dossier du script n'est pas dans sys.path
import voie_protegee  # noqa: E402   le classeur unique : le même que la poussée

PREFIXE = "select_suites : "
TOUJOURS = {"identifiants_personnels": "toujours sélectionnée : parcourt tous les fichiers suivis",
            "secret_scan": "toujours sélectionnée : parcourt tous les fichiers suivis"}
# tools/secret_scan.py et tools/sensitive_names.py, importés par le crochet pre-commit, comptent comme lui (pre-commit-secret-scan, D7) ;
# tools/commit_names_scan.py, lancé par les crochets commit-msg et pre-push, aussi (fix/sorties-et-masquage).
COMPLETS = {"CLAUDE.md", ".claude/settings.json", ".claude/settings.local.json", "tests/run_all.sh", "tests/suites_shell.txt",
            "tools/select_suites.py",
            "tools/secret_scan.py", "tools/sensitive_names.py", "tools/commit_names_scan.py",
            "tools/preuve_arbre.py"}   # lancé par le crochet pre-push (python3 -I), même précédent que commit_names_scan.py (ci-local-runner, D8)
PREFIXES_COMPLETS = ("tools/hooks/",)
DOCS_PREFIXES = ("docs/", "openspec/")
DOCS_FICHIERS = {"README.md"}
# R-20261119-05 : la garde des lecteurs d'openspec/ balaie tous les fichiers de tests/ ; tout chemin sous tests/<suite>/ la sélectionne.
SUITE_GARDE_OPENSPEC = "select_suites"
RAISON_BALAIE_TESTS = "garde des lecteurs d'openspec/ : balaie tests/"
# Change bmad-backlog, D5, puis design D3 de reduire-gestes-auteur-preuve-courte : le dossier de l'initiative active (arbre de tickets) et
# les changes d'OpenSpec ne sélectionnent plus la suite backlog (elle tourne la nuit) ; ils suivent la règle de la documentation, jamais
# l'exécution complète. Retrait : avec la suite.
CHEMINS_BACKLOG = ("_bmad-output/initiative-pmzilla-lab/", "openspec/changes/")
SUITE_MANUEL = "manual"
CHEMIN_MANUEL = "docs/pmzilla/manuel.md"
MOT_OPTION = "--openspec-readers"
LISTE_LECTEURS = "tests/openspec_readers.txt"
RAISON_GARDE = "garde toujours sélectionnée"
RAISON_DECLAREE = f"déclarée ({LISTE_LECTEURS})"
LIGNE_LECTEUR = re.compile(r"^(?P<suite>[A-Za-z0-9_.-]+)(?:\s+#.*)?$")
LISTE_SHELL = "tests/suites_shell.txt"
LIGNE_SUITE_SHELL = re.compile(r"^(?P<chemin>tests/[A-Za-z0-9_./-]+\.sh)\s+(?P<nom>[A-Za-z0-9_-]+)\s+(?:sh|bash|zsh)$")
LANCEUR_NPM = "tests/run_all.sh"
LIGNE_SUITES_NPM = re.compile(r"^SUITES_NPM=\((.*)\)[ \t]*$")
ENTREE_SUITE_NPM = re.compile(r"^(?P<dossier>[A-Za-z0-9_-]+):(?P<nom>[A-Za-z0-9_-]+)$")
EXTENSIONS_TYPESCRIPT = (".ts", ".tsx")
DOSSIER_MOTHRA = "mothra"
# Mothra (mothra-slices, D10, tranche 0) : le verrou npm et le fichier de version de Node sélectionnent aussi la suite des composants ; les fichiers
# du contrat commun (vues, cas de parité, schémas générés) sélectionnent la suite npm et celle du lecteur des vues agrégées (flow_views).
CHEMINS_MOTHRA_COMPOSANTS = {"mothra/package-lock.json", "mothra/.node-version"}
# contrats/cas-masquage-relations.json (cas de relations : X22 ici, ceux des groupes 7 et 8 ensuite, tâche 25.1 de masking-sums) y est ajouté : plus strict, un changement du
# fichier lance aussi la suite npm et flow_views. Remplace : rien. Retrait : avec le contrat commun.
CHEMINS_CONTRAT = {"contrats/vues.json", "contrats/cas-parite.json", "contrats/cas-masquage.json", "contrats/cas-masquage-relations.json"}
PREFIXE_SCHEMAS_CONTRAT = "contrats/schemas/"
# R-20261101-02 (Q137) : le package.json d'un sous-dossier de mothra/ (mothra/<x>/package.json, trois segments) ne passe plus par la recherche par
# nom « package.json » (nommé par une trentaine de suites sans rapport) : recherche du chemin complet seulement, plus ces suites par cartographie
# explicite (run_all lit les workspaces, composants lit les dépendances épinglées). Remplace la recherche par nom pour ces seuls chemins ;
# mothra/package.json et les chemins plus profonds gardent la recherche par nom (décision (ii) du 2026-10-27). Condition de retrait : permanente
# tant que run_all et composants lisent ces package.json. Aucun test ne détecte un nouveau lecteur qui construit le chemin par jointure, ni l'arrêt
# de lecture par run_all ou composants : la source est cette cartographie, revue à chaque branche qui ajoute un lecteur de package.json.
SUITES_PACKAGE_JSON_SOUS_PAQUET = ("run_all", "composants")
# Change tests du train à la demande (D1 à D5, R-20261209-128) : les suites du train ne tournent sur une branche que si elle touche le train ; une branche de réglages
# de session seuls (le dossier .claude/ hors commandes, ou un fichier de consignes) prend quatre suites ; les protections des données réelles ne sont jamais écartées.
# D1, liste unique des chemins du train (aucune copie ailleurs) : préfixes ou fichiers exacts ; les dossiers de tests des suites du train s'y ajoutent (est_chemin_train).
# Q4 : alignée sur la fermeture de classe `juge` de tools/finish_protected.txt pour ce que le train lance ; un chemin que les seuls tests du train nomment et qui n'est
# pas dans cette liste garde ces suites (règle du doute de selectionner), jamais un trou silencieux. Remplace : rien. Retrait : avec la décision R-20261209-128.
CHEMINS_TRAIN = ("tools/finish_", "tools/preuve_", "tools/ci_local", "tools/hooks/", "tools/outils_figes/", "ci/")   # des préfixes : jamais la copie des ensembles de tools/finish_checks.py
# D2 : suites du train (nom de suite) ; ci_local et ci_local_* en plus, sauf la mesure du masquage (D5). preuve_mecanique n'en est pas (Q3 :
# ses tests exercent aussi le juge du lanceur et de la preuve, les routes des gardes sensibles et la voie de base : elle reste sélectionnée comme avant).
SUITES_TRAIN = frozenset({"outils_figes"})
SUITE_MESURE_MASQUAGE = "ci_local_mesure"
RAISON_TRAIN = "train touché"
# D4 : les quatre suites d'une branche de réglages de session seuls.
SUITES_REGLAGES = ("settings_deny", "identifiants_personnels", "secret_scan", "pilot")
RAISON_REGLAGES = "réglages de session seuls"
# Vérification d'Argus du 10/12 (trou B1) : un agent, une skill ou la quarantaine qui sautent les permissions désarment les règles deny par héritage ; les deux suites qui
# le détectent (clé permissionMode, option qui saute les permissions) s'ajoutent alors aux quatre. Un ajout de règle deny seul reste à quatre.
SUITES_AGENTS_SKILLS = ("agents_declares", "garde_session")
PREFIXES_AGENTS_SKILLS = (".claude/agents/", ".claude/skills/", ".claude/quarantaine/")
RAISON_AGENTS_SKILLS = "agents, skills ou quarantaine touchés (héritage des règles deny)"
# Chemins qui portent les règles deny et les crochets (le fichier de réglages est assemblé depuis le dossier deny/) : selon le sens du changement (retrait deny,
# ajout allow, crochet) ou si le contenu ne se lit pas, l'exécution complète est gardée (Q6, contrôle le plus strict).
FICHIERS_REGLAGES = {".claude/settings.json", ".claude/settings.base.json", ".claude/settings.local.json"}
PREFIXE_DENY = ".claude/deny/"
LISTE_PROTECTION = "tests/suites_protection.txt"
# Change test-strategy-escapes (D2) : la table apprise des échappements (chemin, suite), lue APRÈS toutes les autres règles, celle du train comprise ; elle ajoute des suites et n'en retire aucune, ne change aucun code 3.
# Absente : vide (la sélection d'avant) ; présente mais illisible ou mal formée : code 3 (fermé par défaut). Remplace : rien. Retrait : permanent tant que le sélecteur choisit les suites avant une poussée.
TABLE_APPRISE = "tests/select_suites_appris.tsv"
RAISON_APPRISE = "lien appris"
LIGNE_EXEMPTION =re.compile(r"^!(?P<suite>[A-Za-z0-9_.-]+)\s*:\s*(?P<raison>\S.*)$")


class ListeInvalide(Exception):
    """La liste déclarée des lecteurs d'openspec est absente, illisible ou mal formée."""


def erreur_usage(texte: str) -> int:
    print(f"{PREFIXE}usage : {texte}", file=sys.stderr)
    return 2


def chemins_indexes(racine: Path) -> list[str] | None:
    fait = subprocess.run(["git", "diff", "--cached", "--name-only", "--no-renames", "-z"], cwd=racine, capture_output=True)
    if fait.returncode != 0:
        return None
    return [p for p in fait.stdout.decode("utf-8", errors="replace").split("\0") if p]


def chemins_plage(racine: Path, plage: str) -> list[str] | None:
    """Les chemins que change une plage « <base>...<sommet> » (différence à trois points), lue dans le dépôt de la racine (targeted-suites-admission, D3).
    None quand la plage ou le dépôt ne se lisent pas. Ne lit pas l'index."""
    fait = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", plage, "--"], cwd=racine, capture_output=True)
    if fait.returncode != 0:
        return None
    return [p for p in fait.stdout.decode("utf-8", errors="replace").split("\0") if p]


def documentation(chemin: str) -> bool:
    return (chemin in DOCS_FICHIERS or chemin.startswith(DOCS_PREFIXES) or chemin.startswith(CHEMINS_BACKLOG)
            or (chemin.startswith("_bmad-output/") and chemin.endswith(".md")))


def releve_du_manuel(chemin: str) -> bool:
    """Un script directement sous tools/, une commande slash ou le manuel lui-même : le manuel généré peut changer."""
    morceaux = chemin.split("/")
    return (chemin == CHEMIN_MANUEL
            or (len(morceaux) == 2 and morceaux[0] == "tools" and chemin.endswith((".py", ".sh")))
            or (len(morceaux) == 3 and morceaux[:2] == [".claude", "commands"] and chemin.endswith(".md")))


def suites_python(racine: Path) -> list[str]:
    tests = racine / "tests"
    if not tests.is_dir():
        return []
    return sorted(d.name for d in tests.iterdir() if d.is_dir() and any(d.glob("test_*.py")))


def suites_shell(racine: Path) -> dict[str, str]:
    """{chemin du script de test shell : nom de la suite}, d'après tests/suites_shell.txt (R-130), dans l'ordre du fichier.
    Fichier absent : {}. Lève ListeInvalide : fichier illisible ou ligne mal formée (numéro de ligne dans le message)."""
    chemin_liste = racine / LISTE_SHELL
    if not chemin_liste.is_file():
        return {}
    try:
        texte = chemin_liste.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ListeInvalide(f"liste des suites shell illisible ({LISTE_SHELL})") from None
    suites: dict[str, str] = {}
    for numero, brute in enumerate(texte.splitlines(), start=1):
        ligne = brute.split("#", 1)[0].strip()
        if not ligne:
            continue
        m = LIGNE_SUITE_SHELL.match(ligne)
        if not m:
            raise ListeInvalide(f"{LISTE_SHELL}, ligne {numero} mal formée : « {brute} »")
        suites[m.group("chemin")] = m.group("nom")
    return suites


def suites_npm(racine: Path) -> dict[str, str]:
    """{dossier : nom de la suite npm}, d'après la ligne « SUITES_NPM=(<dossier>:<nom> …) » de tests/run_all.sh (mothra-slices, D9), dans l'ordre de la
    ligne. Fichier ou ligne absents : {} (aucun chemin de Mothra n'est alors cartographié : exécution complète). Lève ListeInvalide : fichier
    illisible ou entrée mal formée (numéro d'entrée)."""
    chemin_lanceur = racine / LANCEUR_NPM
    if not chemin_lanceur.is_file():
        return {}
    try:
        texte = chemin_lanceur.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ListeInvalide(f"lanceur illisible ({LANCEUR_NPM})") from None
    suites: dict[str, str] = {}
    for brute in texte.splitlines():
        m = LIGNE_SUITES_NPM.match(brute)
        if not m:
            continue
        for numero, entree in enumerate(m.group(1).split(), start=1):
            e = ENTREE_SUITE_NPM.match(entree)
            if not e:
                raise ListeInvalide(f"{LANCEUR_NPM}, SUITES_NPM, entrée {numero} mal formée : « {entree} »")
            suites[e.group("dossier")] = e.group("nom")
        break
    return suites


def suites_cartographiees(chemin: str, py: list[str], npm: dict[str, str]) -> dict[str, str]:
    """Les suites que les règles de Mothra donnent à un chemin (D10, tranche 0) : {} si le chemin n'est pas cartographié ou si la suite npm
    de Mothra n'est pas déclarée. Un chemin cartographié ne passe jamais par la recherche générale ni par l'exécution complète."""
    suite_npm = npm.get(DOSSIER_MOTHRA)
    if suite_npm is None:
        return {}
    trouvees: dict[str, str] = {}
    if chemin.startswith(DOSSIER_MOTHRA + "/"):
        trouvees[suite_npm] = f"chemin sous {DOSSIER_MOTHRA}/"
        if chemin in CHEMINS_MOTHRA_COMPOSANTS and "composants" in py:
            trouvees["composants"] = "verrou npm ou version de Node"
    elif chemin in CHEMINS_CONTRAT or chemin.startswith(PREFIXE_SCHEMAS_CONTRAT):
        trouvees[suite_npm] = "contrat commun de Mothra"
        if "flow_views" in py:
            trouvees["flow_views"] = "contrat commun de Mothra"
    return trouvees


def textes_des_suites(racine: Path, py: list[str], shell: dict[str, str]) -> dict[str, str]:
    """{suite : texte concaténé de ses fichiers de test}."""
    textes: dict[str, list[str]] = {}
    for nom in py:
        for fichier in (racine / "tests" / nom).rglob("*"):
            if fichier.is_file() and fichier.suffix in (".py", ".sh"):
                textes.setdefault(nom, []).append(fichier.read_text(encoding="utf-8", errors="replace"))
    for chemin, nom in shell.items():
        fichier = racine / chemin
        if fichier.is_file():
            textes.setdefault(nom, []).append(fichier.read_text(encoding="utf-8", errors="replace"))
    return {nom: "\n".join(parties) for nom, parties in textes.items()}


def nom_cherche(chemin: str) -> str:
    p = Path(chemin)
    return p.stem if p.suffix in (".py", ".sh") else p.name


def suites_du_chemin(chemin: str, py: list[str], shell: dict[str, str], textes: dict[str, str]) -> dict[str, str]:
    trouvees: dict[str, str] = {}
    morceaux = chemin.split("/")
    if len(morceaux) > 2 and morceaux[0] == "tests" and morceaux[1] in py:
        trouvees[morceaux[1]] = "chemin dans la suite"
    if chemin in shell:
        trouvees[shell[chemin]] = "script de test shell listé"
    if len(morceaux) == 3 and morceaux[0] == DOSSIER_MOTHRA and morceaux[2] == "package.json":
        for suite, texte in textes.items():
            if suite not in trouvees and chemin in texte:
                trouvees[suite] = "chemin nommé par ses tests"
        for suite in SUITES_PACKAGE_JSON_SOUS_PAQUET:
            if suite in py and suite not in trouvees:
                trouvees[suite] = "package.json d'un sous-paquet de Mothra (cartographie)"
        return trouvees
    nom = nom_cherche(chemin)
    motif = re.compile(r"(?<![\w.-])" + re.escape(nom) + r"(?![\w-])")
    for suite, texte in textes.items():
        if suite in trouvees:
            continue
        if chemin in texte:
            trouvees[suite] = "chemin nommé par ses tests"
        elif motif.search(texte):
            trouvees[suite] = f"« {nom} » nommé par ses tests"
    return trouvees


def est_suite_train(nom: str) -> bool:
    """Vrai pour une suite du train (D2) : jamais la mesure du masquage (D5), jamais une suite de protection."""
    if nom == SUITE_MESURE_MASQUAGE:
        return False
    return nom in SUITES_TRAIN or nom == "ci_local" or nom.startswith("ci_local_")


def est_chemin_train(chemin: str, py: list[str], shell: dict[str, str]) -> bool:
    """Vrai pour un chemin du train (D1) : la liste déclarée CHEMINS_TRAIN, ou un chemin sous le dossier de tests d'une suite du train (python ou shell listée)."""
    if chemin.startswith(CHEMINS_TRAIN):
        return True
    morceaux = chemin.split("/")
    if len(morceaux) > 2 and morceaux[0] == "tests":
        if morceaux[1] in py and est_suite_train(morceaux[1]):
            return True
        if any(est_suite_train(nom) and script.startswith(f"tests/{morceaux[1]}/") for script, nom in shell.items()):
            return True
    return chemin in shell and est_suite_train(shell[chemin])


def _versions(plage: str | None) -> tuple[str, str | None]:
    """(version de la base, version du sommet) d'un changement : l'index (None) contre HEAD, ou les deux bouts d'une plage « <base>...<sommet> »."""
    if plage is None:
        return "HEAD", None
    base, sommet = plage.split("...", 1)
    return base or "HEAD", sommet or "HEAD"


def _lire_version(racine: Path, version: str | None, chemin: str) -> str | None:
    """Le texte d'un fichier à une version Git (None : l'index) ; None si le fichier est absent ou illisible à cette version."""
    objet = f":{chemin}" if version is None else f"{version}:{chemin}"
    try:
        fait = subprocess.run(["git", "show", objet], cwd=racine, capture_output=True)
    except OSError:
        return None
    if fait.returncode != 0:
        return None
    try:
        return fait.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def chemins_sensibles(racine: Path, chemins: list[str], plage: str | None = None) -> list[str]:
    """D5 : les chemins que classe la voie protégée (masquage, Jira, base, qualité, bibliothèque, veille, outillage de la poussée) : la branche garde la porte complète. Le classeur unique tools/voie_protegee.py
    répond (change test-strategy-switchover-follow-up, design D3) : le sélecteur ne lit aucune liste. Plage : lectures à origin/main, à main local et au sommet ; sans plage : HEAD et l'index.
    Classement impossible (liste retirée ou illisible, révision inconnue) : tous les chemins sont sensibles."""
    sommet = None if plage is None else plage.split("...", 1)[1] or "HEAD"
    couverts, _raison = voie_protegee.chemins_couverts(racine, chemins, sommet)
    return list(chemins) if couverts is None else couverts


def passe_mac_exigee(racine: Path, plage: str) -> bool:
    """Le critère unique de la passe Mac (R-20261215-61, -78) : vrai quand un chemin de la plage « <base>...<sommet> » est de classe `sensible` ou `juge` de tools/finish_protected.txt (ou de la liste de masquage).
    Lu par tools/preuve_arbre.py (`preuve`). Sûr par défaut : plage ou liste illisible, ou liste retirée dans la branche, vaut vrai."""
    chemins = chemins_plage(racine, plage)
    if chemins is None:
        return True
    return bool(chemins_sensibles(racine, chemins, plage))


def suites_de_protection(racine: Path, plage: str | None = None) -> set[str] | None:
    """Les suites de tests/suites_protection.txt : jamais écartées par la règle du train (D5), lues dans l'union de la liste à la base et au sommet.
    None : la liste existait à la base et manque ou est illisible au sommet (sûr par défaut : toutes les suites du train sont gardées) ; absente des deux côtés : aucune."""
    avant, apres = _versions(plage)
    texte_apres = _lire_version(racine, apres, LISTE_PROTECTION)
    texte_avant = _lire_version(racine, avant, LISTE_PROTECTION)
    if texte_apres is None:
        return None if texte_avant is not None else set()
    suites: set[str] = set()
    for texte in (texte_apres, texte_avant):
        if texte is not None:
            suites |= _suites_de_protection(texte)
    return suites


class Contenu:
    """Lecture du contenu d'un changement de réglages (lecture seule, Git) : le texte d'un chemin à la base et au sommet."""

    def __init__(self, racine: Path, plage: str | None):
        self.racine, self.plage = racine, plage

    def avant_apres(self, chemin: str) -> tuple[str | None, str | None]:
        avant, apres = _versions(self.plage)
        return _lire_version(self.racine, avant, chemin), _lire_version(self.racine, apres, chemin)


def porte_des_reglages(chemin: str) -> bool:
    """Vrai pour un fichier qui porte les règles deny ou les crochets (le fichier de réglages et le dossier deny/)."""
    return chemin in FICHIERS_REGLAGES or chemin.startswith(PREFIXE_DENY)


def _regles(texte: str) -> set[str]:
    return {l.strip() for l in texte.splitlines() if l.strip() and not l.strip().startswith("#")}


def _liste(objet: object) -> list | None:
    return objet if isinstance(objet, list) else None


def _json_protege(avant: str, apres: str) -> bool:
    """Q6 sur un fichier de réglages JSON, selon le sens du changement : retrait d'une règle deny, ajout d'une règle allow, tout autre changement de réglage (crochets compris),
    JSON illisible : protégé ; l'ajout d'une règle deny seul ne l'est pas."""
    try:
        a, b = json.loads(avant), json.loads(apres)
    except ValueError:
        return True
    if not isinstance(a, dict) or not isinstance(b, dict):
        return True
    pa, pb = a.get("permissions", {}), b.get("permissions", {})
    if not isinstance(pa, dict) or not isinstance(pb, dict):
        return True
    if {k: v for k, v in a.items() if k != "permissions"} != {k: v for k, v in b.items() if k != "permissions"}:
        return True
    if {k: v for k, v in pa.items() if k not in ("deny", "allow")} != {k: v for k, v in pb.items() if k not in ("deny", "allow")}:
        return True
    deny_a, deny_b = _liste(pa.get("deny", [])), _liste(pb.get("deny", []))
    allow_a, allow_b = _liste(pa.get("allow", [])), _liste(pb.get("allow", []))
    if None in (deny_a, deny_b, allow_a, allow_b):
        return True
    try:
        return bool(set(deny_a) - set(deny_b)) or bool(set(allow_b) - set(allow_a))
    except TypeError:
        return True


def reglage_protege(chemin: str, contenu: "Contenu | None") -> bool:
    """Q6 : le sens du changement décide, jamais des mots-clés. Dans le dossier deny/ : toute règle retirée ou modifiée garde la porte complète ; une règle seulement ajoutée, non.
    Dans un fichier de réglages JSON : retrait d'une règle deny, ajout d'une règle allow ou changement de crochet (ou de tout autre réglage) gardent la porte complète.
    Le doute (contenu non lu, fichier absent d'un côté, JSON illisible) compte comme protégé."""
    if contenu is None:
        return True
    avant, apres = contenu.avant_apres(chemin)
    if avant is None or apres is None:
        return True
    if chemin.endswith(".json"):
        return _json_protege(avant, apres)
    return bool(_regles(avant) - _regles(apres))


def reglages_seuls(chemin: str) -> bool:
    """D4 : un chemin du dossier .claude/ (hors commandes, qui changent le manuel) ou un fichier de consignes (hors Mothra, qui a ses règles)."""
    if chemin.startswith(".claude/"):
        return not chemin.startswith(".claude/commands/")
    return chemin == "CLAUDE.md" or (chemin.endswith("/CLAUDE.md") and not chemin.startswith(DOSSIER_MOTHRA + "/"))


def selectionner(racine: Path, chemins: list[str], contenu: "Contenu | None" = None) -> tuple[dict[str, list[str]], list[str]]:
    """(raisons par suite, chemins qui exigent l'exécution complète). `contenu` lit les changements des réglages (Q6) ; absent, ces fichiers gardent l'exécution complète."""
    py = suites_python(racine)
    shell = suites_shell(racine)
    npm = suites_npm(racine)
    textes = textes_des_suites(racine, py, shell)
    raisons: dict[str, list[str]] = {nom: [raison] for nom, raison in TOUJOURS.items()}
    complets: list[str] = []
    sensibles = chemins_sensibles(racine, chemins, contenu.plage if contenu is not None else None)
    if chemins and all(reglages_seuls(c) for c in chemins):
        # D4 : réglages de session seuls ; un chemin sensible (D5) ou un réglage protégé (Q6) garde l'exécution complète
        complets = [c for c in chemins if c in sensibles or (porte_des_reglages(c) and reglage_protege(c, contenu))]
        if not complets:
            connues = set(py) | set(shell.values())
            for nom in SUITES_REGLAGES:
                if nom in connues:
                    raisons.setdefault(nom, []).append(RAISON_REGLAGES)
            if any(c.startswith(PREFIXES_AGENTS_SKILLS) for c in chemins):
                for nom in SUITES_AGENTS_SKILLS:
                    if nom in connues:
                        raisons.setdefault(nom, []).append(RAISON_AGENTS_SKILLS)
            # D4 (R-20261209-152) : un fichier de consignes ajoute les suites dont un test le lit (règle habituelle « nommé par ses tests », calculée à chaque lancement,
            # aucune liste ni aucun nombre écrits) ; un dossier .claude/ seul n'en ajoute pas ; les deux ensemble : l'union (Q7).
            for chemin in chemins:
                if not chemin.startswith(".claude/"):
                    for suite, motif in suites_du_chemin(chemin, py, shell, textes).items():
                        raisons.setdefault(suite, []).append(f"{chemin} ({motif})")
        return raisons, complets
    for chemin in chemins:
        if chemin in sensibles:
            complets.append(chemin)
            continue
        if chemin in COMPLETS or chemin.startswith(PREFIXES_COMPLETS):
            complets.append(chemin)
            continue
        if releve_du_manuel(chemin) and SUITE_MANUEL in py:
            raisons.setdefault(SUITE_MANUEL, []).append(f"{chemin} (peut changer le manuel généré)")
        if SUITE_GARDE_OPENSPEC in py and chemin.startswith("tests/") and len(chemin.split("/")) > 2:
            raisons.setdefault(SUITE_GARDE_OPENSPEC, []).append(f"{chemin} ({RAISON_BALAIE_TESTS})")
        elif SUITE_GARDE_OPENSPEC in py and chemin == LISTE_LECTEURS:
            # la liste déclarée change ce que la garde attend ; ce chemin n'exige pas l'exécution complète, et garde les suites que la
            # recherche par nom trouve (correction C1 de la revue, R-20261119-05)
            raisons.setdefault(SUITE_GARDE_OPENSPEC, []).append(f"{chemin} (liste que lit la garde des lecteurs d'openspec/)")
            for suite, motif in suites_du_chemin(chemin, py, shell, textes).items():
                raisons.setdefault(suite, []).append(f"{chemin} ({motif})")
            continue
        mappees = suites_cartographiees(chemin, py, npm)
        if mappees:
            for suite, motif in mappees.items():
                raisons.setdefault(suite, []).append(f"{chemin} ({motif})")
            if chemin.startswith(DOSSIER_MOTHRA + "/") and not chemin.endswith(EXTENSIONS_TYPESCRIPT):
                # autre chemin de Mothra : la suite npm, plus les suites que les tests nomment ; jamais l'exécution complète
                for suite, motif in suites_du_chemin(chemin, py, shell, textes).items():
                    raisons.setdefault(suite, []).append(f"{chemin} ({motif})")
            continue
        if documentation(chemin):
            continue
        suites = suites_du_chemin(chemin, py, shell, textes)
        if not suites:
            complets.append(chemin)
            continue
        for suite, motif in suites.items():
            raisons.setdefault(suite, []).append(f"{chemin} ({motif})")
    if not complets:
        appliquer_regle_du_train(racine, chemins, raisons, py, shell, textes, npm, contenu.plage if contenu is not None else None)
    return raisons, complets


def appliquer_regle_du_train(racine: Path, chemins: list[str], raisons: dict[str, list[str]], py: list[str], shell: dict[str, str],
                             textes: dict[str, str], npm: dict[str, str], plage: str | None = None) -> None:
    """D2 : les suites du train ne restent que si un chemin de la branche est un chemin du train (raison « train touché (<chemin>) », toutes les suites du train) ;
    sinon elles sont écartées, sauf une suite que la protection des données réelles déclare (D5) et sauf, en cas de doute, celle que nomment seules les suites du
    train pour un chemin qui n'est pas dans la liste (Q4 : jamais un trou silencieux). La suite d'une branche qui ne touche pas le train tourne la nuit sur main et dans le train."""
    train = sorted(n for n in (set(py) | set(shell.values())) if est_suite_train(n))
    touche = next((c for c in chemins if est_chemin_train(c, py, shell)), None)
    if touche is not None:
        for nom in train:
            raisons.setdefault(nom, []).insert(0, f"{RAISON_TRAIN} ({touche})")
        return
    protegees = suites_de_protection(racine, plage)
    if protegees is None:
        return
    gardees: set[str] = set(protegees)
    for chemin in chemins:
        if documentation(chemin) or suites_cartographiees(chemin, py, npm):
            continue
        trouvees = suites_du_chemin(chemin, py, shell, textes)
        if trouvees and all(est_suite_train(n) for n in trouvees):
            gardees.update(trouvees)
    for nom in train:
        if nom in raisons and nom not in gardees and nom not in TOUJOURS:
            del raisons[nom]


def lire_table_apprise(racine: Path) -> dict[str, list[str]]:
    """{chemin : [suites]} de tests/select_suites_appris.tsv (deux colonnes séparées par une tabulation, # et lignes vides ignorés) ; absente : {}. Lève ListeInvalide : illisible ou ligne mal formée."""
    chemin = racine / TABLE_APPRISE
    if not chemin.exists():
        return {}
    try:
        texte = chemin.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ListeInvalide(f"table apprise illisible ({TABLE_APPRISE})") from None
    liens: dict[str, list[str]] = {}
    for numero, brute in enumerate(texte.splitlines(), start=1):
        if not brute.strip() or brute.startswith("#"):
            continue
        colonnes = brute.split("\t")
        if len(colonnes) != 2 or not colonnes[0].strip() or not re.fullmatch(r"[A-Za-z0-9_.-]+", colonnes[1]):
            raise ListeInvalide(f"{TABLE_APPRISE}, ligne {numero} mal formée")
        liens.setdefault(colonnes[0], []).append(colonnes[1])
    return liens


def ajouter_liens_appris(racine: Path, chemins: list[str], raisons: dict[str, list[str]]) -> None:
    """Ajoute à chaque chemin de la plage ou de l'index les suites que la table lui lie (jamais un retrait) ; un lien vers une suite qui n'existe pas est ignoré et nommé sur stderr. Lève ListeInvalide."""
    liens = lire_table_apprise(racine)
    if not liens:
        return
    connues = set(suites_python(racine)) | set(suites_shell(racine).values())
    for chemin in chemins:
        for suite in liens.get(chemin, []):
            if suite in connues:
                raisons.setdefault(suite, []).append(f"{chemin} ({RAISON_APPRISE})")
            else:
                print(f"{PREFIXE}lien appris ignoré : la suite « {suite} » n'existe pas ({chemin})", file=sys.stderr)


def lire_liste_lecteurs(racine: Path) -> tuple[dict[str, str], dict[str, str]]:
    """({suite : pourquoi} des lecteurs déclarés, {suite : raison} des exemptions) de tests/openspec_readers.txt (light-spec-finish, D6).
    Lignes vides et lignes commençant par « # » ignorées. Lève ListeInvalide : fichier absent ou illisible, ligne mal formée, suite en double."""
    chemin = racine / LISTE_LECTEURS
    try:
        texte = chemin.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ListeInvalide(f"liste des suites qui lisent openspec/ introuvable ou illisible ({LISTE_LECTEURS})") from None
    lecteurs: dict[str, str] = {}
    exemptees: dict[str, str] = {}
    for numero, brute in enumerate(texte.splitlines(), start=1):
        ligne = brute.strip()
        if not ligne or ligne.startswith("#"):
            continue
        exemption = LIGNE_EXEMPTION.match(ligne)
        lecteur = None if exemption else LIGNE_LECTEUR.match(ligne)
        if not exemption and not lecteur:
            raise ListeInvalide(f"{LISTE_LECTEURS}, ligne {numero} mal formée : « {ligne} »")
        suite = (exemption or lecteur).group("suite")
        if suite in lecteurs or suite in exemptees:
            raise ListeInvalide(f"{LISTE_LECTEURS}, ligne {numero} : la suite « {suite} » est présente deux fois")
        if exemption:
            exemptees[suite] = exemption.group("raison").strip()
        else:
            lecteurs[suite] = ligne
    return lecteurs, exemptees


def lecteurs_openspec(racine: Path) -> dict[str, str]:
    """{suite : raison} des suites que le chemin allégé lance (light-spec-finish, D6, question Q10) : (a) les gardes toujours sélectionnées ;
    (b) les suites de la liste déclarée tests/openspec_readers.txt (les exemptions n'en font pas partie). Lève ListeInvalide."""
    lecteurs, _ = lire_liste_lecteurs(racine)
    trouvees: dict[str, str] = {nom: RAISON_GARDE for nom in TOUJOURS}
    for suite in lecteurs:
        trouvees.setdefault(suite, RAISON_DECLAREE)
    return trouvees


def _suites_de_protection(texte: str) -> set:
    """Les noms de suites de la liste de protection (change test-strategy-old-removal, design D1.10 et D4b) : une suite par ligne, « # » commence une raison, le nom est le premier mot
    avant un éventuel « : ». Lecture seule, pas d'exception : un texte sans ligne rend l'ensemble vide. Remplace : la lecture de cette liste par l'ancien outil des types de preuve. Retrait : permanent tant que la règle de compte lit la liste."""
    noms = set()
    for brute in texte.splitlines():
        ligne = brute.split("#", 1)[0].strip()
        if ligne:
            noms.add(ligne.split(":", 1)[0].split()[0])
    return noms


def suites_des_tests_touches(racine: Path, chemins: list[str], plage: str | None = None) -> dict[str, str]:
    """Repli sur le code 3 (réserve 273) : {suite : raison} des gardes toujours sélectionnées, de chaque suite de tests/suites_protection.txt qui existe dans tests/ (touchée ou non,
    lue par suites_de_protection) et des suites dont un test est touché (un chemin sous tests/<suite>/, ou un script de tests/suites_shell.txt). Hors protection, seuls les tests
    touchés comptent : un fichier hors tests/ n'ajoute rien. Remplace : rien. Retrait : quand le lanceur lit cette liste et que le code 3 n'est plus qu'un cas résiduel."""
    py = set(suites_python(racine))
    shell = suites_shell(racine)
    liste = dict(TOUJOURS)
    protection = suites_de_protection(racine, plage)
    for suite in sorted(py if protection is None else protection & py):
        liste.setdefault(suite, "suite de protection (tests/suites_protection.txt)")
    for chemin in chemins:
        morceaux = chemin.split("/")
        if chemin in shell:
            liste.setdefault(shell[chemin], f"{chemin} (test touché)")
        elif len(morceaux) > 2 and morceaux[0] == "tests" and morceaux[1] in py:
            liste.setdefault(morceaux[1], f"{chemin} (test touché)")
    return liste


def main(argv: list[str]) -> int:
    racine = Path.cwd()
    arguments = list(argv)
    if arguments in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    lecteurs = MOT_OPTION in arguments
    if lecteurs:
        arguments.remove(MOT_OPTION)
    plage = None
    passe_mac = None
    gardes = None
    while arguments:
        if arguments[0] == "--gardes" and gardes is None:   # la liste des gardes à une révision, pour l'enveloppe de la poussée
            if len(arguments) < 2 or not arguments[1] or arguments[1].startswith("-"):
                return erreur_usage("--gardes demande une révision")
            gardes = arguments[1]
            arguments = arguments[2:]
            continue
        if arguments[0] == "--passe-mac-exigee" and passe_mac is None:   # R-20261215-61, -78 : le critère unique de la passe Mac, pour tools/preuve_arbre.py
            if len(arguments) < 2 or "..." not in arguments[1] or arguments[1].startswith("-"):
                return erreur_usage("--passe-mac-exigee demande une plage <base>...<sommet>")
            passe_mac = arguments[1]
            arguments = arguments[2:]
        elif arguments[0] == "--root":
            if len(arguments) < 2:
                return erreur_usage("--root demande un dossier")
            racine = Path(arguments[1])
            arguments = arguments[2:]
        elif arguments[0] == "--range" and plage is None:
            if len(arguments) < 2 or "..." not in arguments[1] or arguments[1].startswith("-"):
                return erreur_usage("--range demande une plage <base>...<sommet>")
            plage = arguments[1]
            arguments = arguments[2:]
        else:
            return erreur_usage("python3 tools/select_suites.py [--root DOSSIER] [--range BASE...SOMMET | --gardes REVISION]")
    if lecteurs and plage is not None:
        return erreur_usage("--range ne se combine pas avec --openspec-readers")
    if gardes is not None:
        if lecteurs or plage is not None or passe_mac is not None:
            return erreur_usage("--gardes ne se combine qu'avec --root")
        texte = _lire_version(racine, gardes, LISTE_PROTECTION)
        noms = _suites_de_protection(texte) if texte is not None else set()
        if not noms:
            print(f"{PREFIXE}liste des gardes illisible ou sans nom à la révision {gardes}", file=sys.stderr)
            return 2
        for nom in sorted(noms):
            print(nom)
        return 0
    if passe_mac is not None:
        if lecteurs or plage is not None:
            return erreur_usage("--passe-mac-exigee ne se combine pas avec --range ni --openspec-readers")
        print(f"{PREFIXE}passe Mac : {'exigée' if passe_mac_exigee(racine, passe_mac) else 'non exigée'}")
        return 0
    if lecteurs:
        sonde = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=racine, capture_output=True) if racine.is_dir() else None
        if sonde is None or sonde.returncode != 0:
            print(f"{PREFIXE}pas un dépôt Git : {racine}", file=sys.stderr)
            return 2
        try:
            trouvees = lecteurs_openspec(racine)
        except ListeInvalide as erreur:
            print(f"{PREFIXE}{erreur}", file=sys.stderr)
            return 2
        for suite, raison in sorted(trouvees.items()):
            print(f"{PREFIXE}{suite} : {raison}")
        return 0
    chemins = chemins_indexes(racine) if plage is None else chemins_plage(racine, plage)
    if chemins is None:
        print(f"{PREFIXE}pas un dépôt Git : {racine}" if plage is None else f"{PREFIXE}plage illisible : {plage}", file=sys.stderr)
        return 2
    try:
        raisons, complets = selectionner(racine, chemins, Contenu(racine, plage))
    except ListeInvalide as erreur:
        print(f"{PREFIXE}{erreur}", file=sys.stderr)
        return 2
    if not complets:   # la table apprise vient après toutes les autres règles ; le code 3 est décidé avant qu'elle soit lue
        try:
            ajouter_liens_appris(racine, chemins, raisons)
        except ListeInvalide as erreur:
            print(f"{PREFIXE}{erreur}", file=sys.stderr)
            complets = [TABLE_APPRISE]
    if complets:
        print(f"{PREFIXE}exécution complète requise : {', '.join(complets)}")
        try:
            repli = suites_des_tests_touches(racine, chemins, plage)
        except ListeInvalide as erreur:
            print(f"{PREFIXE}{erreur}", file=sys.stderr)
            return 2
        for suite in sorted(repli):
            print(f"{PREFIXE}{suite} : {repli[suite]}")
        return 3
    for suite in sorted(raisons):
        print(f"{PREFIXE}{suite} : {' ; '.join(raisons[suite][:3])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
