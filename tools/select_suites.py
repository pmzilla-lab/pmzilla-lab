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
et ne change aucun code 3 ; absente : vide ; illisible ou mal formée : code 2 (le repli du code 3 la lit aussi, échec fermé) ; un lien vers une suite inexistante est ignoré et nommé sur stderr.

Reports (R-20261221-54 (2)) : run_all, portables_mac et les suites ci_local* (sauf la mesure du masquage) que la plage ne touche pas (table PERIMETRES_LOURDS) sont retirées de la sélection et dites, une ligne chacune,
« select_suites : reportée à la nuit : <suite> (périmètre non touché) » (jamais une garde, une protectrice, une suite de TOUJOURS) ; le lanceur les retire du reste du produit.
Groupes d'atelier (change test-strategy-suite-scopes) : outils_figes, preuve_mecanique et finish_checks (avec leurs membres) suivent la même règle, sans filet : seuls leur périmètre, la table apprise et, pour outils_figes, la règle du doute les gardent ; ils tournent sinon aux passes de 18:00 et 01:00.

Sortie : une ligne « select_suites : <suite> : <raison> » par suite (code 0), ou « select_suites : exécution complète requise : <chemins> »
(code 3), suivie alors des lignes « select_suites : <suite> : <raison> » de l'union du repli (change test-strategy-code3-touched-first, D1) : gardes toujours sélectionnées, suites de tests/suites_protection.txt, suites dont un test est touché, suites que les règles ordinaires et la table apprise donnent aux autres chemins, suites dont un test nomme un chemin d'exécution complète par son chemin entier ou en importe le module (jamais par le seul radical), et les suites protectrices de tests/suites_protectrices.txt (D7, union de la base et du sommet). Code 2 : usage, hors dépôt Git, liste des suites shell mal formée, textes de tests ou table apprise illisibles sous le code 3, liste des protectrices absente ou illisible au sommet (numéro de ligne dans le message). Le sélecteur ne lance aucun test, n'écrit aucun fichier et ne lit que l'index (ou la plage), tests/ et, par le classeur tools/voie_protegee.py, les listes des chemins sensibles et du masquage.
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

Option --base-tests (change test-strategy-run-db-suites, design D1), with --range only: prints the touched database tests of the suites of the default list of tools/dbtest.sh,
one name per line (`<suite>` or `<suite>--<file>`), sorted, once each (code 0; 2 when it cannot answer). The output of --range alone does not change. Replaces: nothing.

Exemple :
    python3 tools/select_suites.py
"""
import copy
import importlib.util
import json
import os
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
            "tools/preuve_arbre.py",   # lancé par le crochet pre-push (python3 -I), même précédent que commit_names_scan.py (ci-local-runner, D8)
            "tools/suite_engine.sh", "tools/suite_search.py", "workshop.version", "workshop.json"}   # ci/passage.sh n'y est pas : tools/voie_protegee_paths.txt le nomme et exige déjà l'exécution complète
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
# guard-claude-md-split, tâche 3.3 (design D5) : les trois fichiers que la découpe de CLAUDE.md crée sélectionnent la suite de la découpe et les suites dont un test
# lit le texte des consignes (celles dont le texte nomme l'outil de découpe : calculées à chaque lancement, aucune liste ni aucun nombre écrits) ; jamais l'exécution complète.
# Retrait : avec la découpe.
CONSIGNES_DECOUPEES = ("docs/pmzilla/postures/routage.md", "docs/pmzilla/processus.md", "mothra/docs/session.md")
OUTIL_DECOUPE = "decoupe_consignes"
RAISON_CONSIGNES_DECOUPEES = "texte des consignes découpé (lu par ses tests)"
SUITE_MANUEL = "manual"
CHEMIN_MANUEL = "docs/pmzilla/manuel.md"
MOT_OPTION = "--openspec-readers"
LISTE_LECTEURS = "tests/openspec_readers.txt"
RAISON_GARDE = "garde toujours sélectionnée"
RAISON_DECLAREE = f"déclarée ({LISTE_LECTEURS})"
LIGNE_LECTEUR = re.compile(r"^(?P<suite>[A-Za-z0-9_.-]+)(?:\s+#.*)?$")
LISTE_SHELL = "tests/suites_shell.txt"
LIGNE_SUITE_SHELL = re.compile(r"^(?P<chemin>tests/[A-Za-z0-9_./-]+\.sh)\s+(?P<nom>[A-Za-z0-9_-]+)\s+(?:sh|bash|zsh)$")
DBTEST_SCRIPT = "tools/dbtest.sh"
DBTEST_DEFAULT_LINE = re.compile(r"^SUITES_PAR_DEFAUT=\(([^)]*)\)", re.MULTILINE)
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
# Change test-strategy-code3-touched-first (D7, R-20261220-31) : les quatre suites protectrices, jamais coupées sous le code 3 ; lues dans l'union de la base et du sommet,
# absentes ou illisibles au sommet : code 2 (plus strict que la liste sœur). Remplace : rien. Retrait : quand le code 3 n'est plus qu'un cas résiduel.
LISTE_PROTECTRICES = "tests/suites_protectrices.txt"
RAISON_PROTECTRICE = f"suite protectrice ({LISTE_PROTECTRICES})"
# Change test-strategy-escapes (D2) : la table apprise des échappements (chemin, suite), lue APRÈS toutes les autres règles, celle du train comprise ; elle ajoute des suites et n'en retire aucune, ne change aucun code 3.
# Absente : vide (la sélection d'avant) ; présente mais illisible ou mal formée : code 2 (repli complet du lanceur, fermé par défaut). Remplace : rien. Retrait : permanent tant que le sélecteur choisit les suites avant une poussée.
TABLE_APPRISE = "tests/select_suites_appris.tsv"
# Change test-strategy-slow-suites-split (D3, D4) : la liste permanente des familles de suites (une ligne « <origine> <membre> [<membre> ...] # <raison> ») ; le sélecteur ajoute, après toutes ses règles,
# les membres de la famille de chaque suite choisie (raison « famille de <origine> ») ; un membre de la famille d'une suite du train est une suite du train. Absente : aucune famille (la sélection d'avant) ;
# présente mais illisible ou mal formée : code 3 (fermé par défaut, comme la table apprise). Remplace : rien. Retrait : avec la liste, quand les trois suites lentes ne sont plus découpées.
LISTE_FAMILLES = "tests/suites_familles.txt"
LIGNE_EXEMPTION =re.compile(r"^!(?P<suite>[A-Za-z0-9_.-]+)\s*:\s*(?P<raison>\S.*)$")


class ListeInvalide(Exception):
    """La liste déclarée des lecteurs d'openspec est absente, illisible ou mal formée."""


# Change test-strategy-workshop-suite-selection: the search of suites lives in the module suite_search, which holds no rule of this
# product. It is loaded on demand only, from the version of the workshop named by workshop.version, else from the neighbouring copy. The names below keep their signatures and give the module its values before each call.
SEARCH_UNAVAILABLE = "recherche de l'atelier introuvable"
SEARCH_REFUSED = "résultat de recherche refusé : "
SEARCH_FILE = "suite_search.py"
VERSION_LINE_FILE = "workshop.version"
VERSION_LINE = re.compile(r"([0-9a-f]{40})\n?")
VERSIONS_FOLDER = "workshop-versions"
GIT_REPOSITORY_VARIABLES = ("GIT_DIR", "GIT_COMMON_DIR")
# File named by the caller (tests/run_all.sh, in its own temporary folder): the path of the module really loaded is written there. No other output changes. Replaces: nothing. Removal: with workshop.version.
SEARCH_PROOF_VARIABLE = "SELECT_SUITES_SEARCH_PROOF"
READ_SUFFIXES = (".py", ".sh")
MODULE_RULES = {"folder": "tools", "suffix": ".py",
                "pattern": r"^[ \t]*(?:from[ \t]+{module}(?:\.[\w.]+)?[ \t]+import\b|import[ \t]+(?:[\w.]+[ \t]*,[ \t]*)*{module}\b(?!\.py))"}
PACKAGE_JSON_PATTERN = DOSSIER_MOTHRA + r"/[^/]+/package\.json"
PACKAGE_JSON_REASON = "package.json d'un sous-paquet de Mothra (cartographie)"
MEMBER_FOLDER = "tests/{suite}/"
_search_module = None


class SearchRefused(Exception):
    """The search of the workshop cannot be used, refuses a value or gives a result this entry does not accept: code 2."""


def _search_path() -> Path:
    """The neighbouring copy only when the tree names no version; else the module of the named version, installed beside the repository."""
    here = Path(__file__).resolve().parent
    line_file = here.parent / VERSION_LINE_FILE
    if not os.path.lexists(line_file):
        return here / SEARCH_FILE
    named = VERSION_LINE.fullmatch(line_file.read_text(encoding="utf-8"))
    if not named:
        raise ValueError(VERSION_LINE_FILE)
    lab_paths = importlib.import_module("lab_paths")   # no import statement: the closure of the heavy scopes must not change
    environment = {name: value for name, value in os.environ.items() if name != lab_paths.VAR_CONTENT}
    # lab_paths starts Git with the environment of the process: a Git hook or a caller that names another repository must not move the versions folder.
    set_aside = {name: os.environ.pop(name) for name in GIT_REPOSITORY_VARIABLES if name in os.environ}
    try:
        content = lab_paths.content_root(environment, here.parent)
    finally:
        os.environ.update(set_aside)
    return lab_paths.lab_folder(content) / VERSIONS_FOLDER / named.group(1) / "tools" / SEARCH_FILE


def _load_search():
    global _search_module
    if _search_module is None:
        try:
            spec = importlib.util.spec_from_file_location("suite_search", _search_path())
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except (Exception, SystemExit) as error:   # a module that leaves, even with 0, is not a search
            raise SearchRefused(SEARCH_UNAVAILABLE) from error
        _search_module = module
        proof = os.environ.get(SEARCH_PROOF_VARIABLE)
        if proof:
            try:
                Path(proof).write_text(f"{module.__file__}\n", encoding="utf-8")
            except OSError:   # no proof written: the caller gives no green record
                pass
    return _search_module


def _search(**given):
    """The module, given the values of one call: those the call reads, the others neutral."""
    module = _load_search()
    values = {"label": PREFIXE, "suites": {}, "read_suffixes": READ_SUFFIXES, "module_rules": MODULE_RULES,
              "families_list": LISTE_FAMILLES, "learnt_table": TABLE_APPRISE,
              "exact_only": {"pattern": PACKAGE_JSON_PATTERN, "suites": [], "reason": PACKAGE_JSON_REASON},
              "scopes": {}, "no_net_path": SUITES_MAC, "is_documentation": documentation, "mapped_suites": suites_cartographiees,
              "is_isolated_suite": est_suite_train, "isolated_reason": RAISON_TRAIN, "package_suites": {},
              "list_error": ListeInvalide, "never_deferred": None}
    values.update(given)
    try:
        module.configure(**values)
    except module.SettingError as error:
        raise SearchRefused(str(error)) from None
    return module


def _keeping_all(chosen: dict, call):
    """The result of a call that may change the chosen suites: none of those chosen before may disappear."""
    before = set(chosen)
    result = call()
    lost = sorted(before - set(chosen))
    if lost:
        raise SearchRefused(SEARCH_REFUSED + lost[0])
    return result


def _declared_suites(py: list[str], shell: dict[str, str]) -> dict[str, list[str]]:
    """{suite: places}: the folders of the Python suites first, then the shell test scripts."""
    suites = {name: [f"tests/{name}/"] for name in py}
    for path, name in shell.items():
        suites.setdefault(name, []).append(path)
    return suites


def _package_json_rule(py: list[str]) -> dict:
    return {"pattern": PACKAGE_JSON_PATTERN, "suites": [s for s in SUITES_PACKAGE_JSON_SOUS_PAQUET if s in py],
            "reason": PACKAGE_JSON_REASON}


def database_suites(root: Path) -> list[str]:
    """The default list of tools/dbtest.sh. Raises ListeInvalide when it cannot be read."""
    try:
        text = (root / DBTEST_SCRIPT).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise ListeInvalide(f"script de la base jetable illisible ({DBTEST_SCRIPT})") from None
    line = DBTEST_DEFAULT_LINE.search(text)
    if not line or not line.group(1).split():
        raise ListeInvalide(f"liste par défaut absente ({DBTEST_SCRIPT})")
    return line.group(1).split()


def touched_database_tests(root: Path, paths: list[str]) -> list[str]:
    """Names `<suite>` or `<suite>--<file>` of the database tests that the changed paths touch (change test-strategy-run-db-suites, D1), sorted, once each.
    A test file is touched when the range adds or changes it, or when it names a changed path or imports a changed module (the criteria of suites_du_chemin, applied
    to one file). A changed helper of a suite, or a changed path under db/ that no test file of the suite db names (suite db), touches the whole suite."""
    npm_folders = {name: folder for folder, name in suites_npm(root).items()}
    folders: dict[str, str] = {}   # suite -> folder of its database tests
    tests: dict[str, tuple[str, str]] = {}   # path of a test file -> (suite, name)
    for suite in database_suites(root):
        if suite in npm_folders:
            folder, ending = f"{npm_folders[suite]}/server/test/db/", ".test.ts"
            files = sorted((root / folder).glob(f"*{ending}"))
        else:
            folder, ending = f"tests/{suite}/", ".py"
            files = sorted((root / folder).glob("test_*.py"))
        folders[suite] = folder
        for file in files:
            tests[folder + file.name] = (suite, f"{suite}--{file.name[:-len(ending)]}")
    texts = {path: (root / path).read_text(encoding="utf-8", errors="replace") for path in tests}
    whole: set[str] = set()
    names: set[str] = set()
    for path in paths:
        if path in tests:
            names.add(tests[path][1])
        for suite, folder in folders.items():
            rest = path[len(folder):] if path.startswith(folder) else ""
            if not rest or "__pycache__" in rest:
                continue
            is_test = "/" not in rest and (rest.endswith(".test.ts") if suite in npm_folders else rest.startswith("test_") and rest.endswith(".py"))
            if not is_test:
                whole.add(suite)
        if documentation(path):
            continue
        naming = suites_du_chemin(path, [], {}, texts)
        names.update(tests[test][1] for test in naming)
        if path.startswith("db/") and "db" in folders and not any(tests[test][0] == "db" for test in naming):
            whole.add("db")
    return sorted(whole | {name for name in names if name.split("--")[0] not in whole})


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
    return _search(suites=_declared_suites(py, shell)).suite_texts(racine)


def nom_cherche(chemin: str) -> str:
    return _search().searched_name(chemin)


def suites_du_chemin(chemin: str, py: list[str], shell: dict[str, str], textes: dict[str, str]) -> dict[str, str]:
    return _search(suites=_declared_suites(py, shell), exact_only=_package_json_rule(py)).suites_for_path(chemin, textes)


def lire_familles(racine: Path) -> dict[str, list[str]]:
    """{origine : [membres hors origine]} de tests/suites_familles.txt (test-strategy-slow-suites-split, D3) ; absente : {}. Lève ListeInvalide : illisible ou ligne mal formée."""
    return _search().read_families(racine)


def origine_de(nom: str, familles: dict[str, list[str]] | None) -> str | None:
    """L'origine de la famille qui porte la suite (l'origine elle-même ou l'un de ses membres) ; None hors famille."""
    if not familles:   # no family: nothing to load, and no configure() inside a call of the module (is_isolated_suite)
        return None
    return _search().family_origin(nom, familles)


def ajouter_familles(raisons: dict[str, list[str]], familles: dict[str, list[str]] | None, connues: set[str]) -> None:
    """D4 : chaque membre (origine comprise) de la famille de chaque suite choisie, raison « famille de <origine> » ; une suite déjà choisie garde ses raisons ; jamais un nom de suite inconnue."""
    module = _search()
    _keeping_all(raisons, lambda: module.add_families(raisons, familles, connues))


def ajouter_familles_repli(repli: dict[str, str], familles: dict[str, list[str]] | None, connues: set[str]) -> None:
    """D4 sous le code 3 : la même règle sur la liste de repli ({suite : raison})."""
    module = _search()
    _keeping_all(repli, lambda: module.add_fallback_families(repli, familles, connues))


def est_suite_train(nom: str, familles: dict[str, list[str]] | None = None) -> bool:
    """Vrai pour une suite du train (D2) : jamais la mesure du masquage (D5), jamais une suite de protection ; un membre de la famille d'une suite du train en est une aussi (D4)."""
    if nom == SUITE_MESURE_MASQUAGE:
        return False
    if nom in SUITES_TRAIN or nom == "ci_local" or nom.startswith("ci_local_"):
        return True
    origine = origine_de(nom, familles)
    return origine is not None and origine in SUITES_TRAIN


def est_chemin_train(chemin: str, py: list[str], shell: dict[str, str], familles: dict[str, list[str]] | None = None) -> bool:
    """Vrai pour un chemin du train (D1) : la liste déclarée CHEMINS_TRAIN, ou un chemin sous le dossier de tests d'une suite du train (python ou shell listée)."""
    if chemin.startswith(CHEMINS_TRAIN):
        return True
    morceaux = chemin.split("/")
    if len(morceaux) > 2 and morceaux[0] == "tests":
        if morceaux[1] in py and est_suite_train(morceaux[1], familles):
            return True
        if any(est_suite_train(nom, familles) and script.startswith(f"tests/{morceaux[1]}/") for script, nom in shell.items()):
            return True
    return chemin in shell and est_suite_train(shell[chemin], familles)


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


def selectionner(racine: Path, chemins: list[str], contenu: "Contenu | None" = None, repli: bool = False,
                 familles: dict[str, list[str]] | None = None) -> tuple[dict[str, list[str]], list[str]]:
    """(raisons par suite, chemins qui exigent l'exécution complète). `contenu` lit les changements des réglages (Q6) ; absent, ces fichiers gardent l'exécution complète.
    `repli` (code 3, D1 (b)) : la règle du train s'applique aussi quand un chemin exige l'exécution complète, pour que les raisons des autres chemins soient celles du code 0."""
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
        if chemin in CONSIGNES_DECOUPEES:
            for suite, texte in textes.items():
                if suite == OUTIL_DECOUPE or OUTIL_DECOUPE in texte:
                    raisons.setdefault(suite, []).append(f"{chemin} ({RAISON_CONSIGNES_DECOUPEES})")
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
    if not complets or repli:
        appliquer_regle_du_train(racine, chemins, raisons, py, shell, textes, npm, contenu.plage if contenu is not None else None, familles)
    return raisons, complets


def appliquer_regle_du_train(racine: Path, chemins: list[str], raisons: dict[str, list[str]], py: list[str], shell: dict[str, str],
                             textes: dict[str, str], npm: dict[str, str], plage: str | None = None,
                             familles: dict[str, list[str]] | None = None) -> None:
    """D2 : les suites du train ne restent que si un chemin de la branche est un chemin du train (raison « train touché (<chemin>) », toutes les suites du train) ;
    sinon elles sont écartées, sauf une suite que la protection des données réelles déclare (D5) et sauf, en cas de doute, celle que nomment seules les suites du
    train pour un chemin qui n'est pas dans la liste (Q4 : jamais un trou silencieux). La suite d'une branche qui ne touche pas le train tourne la nuit sur main et dans le train."""
    train = sorted(n for n in (set(py) | set(shell.values())) if est_suite_train(n, familles))
    touche = next((c for c in chemins if est_chemin_train(c, py, shell, familles)), None)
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
        if trouvees and all(est_suite_train(n, familles) for n in trouvees):
            gardees.update(trouvees)
    for nom in train:
        if nom in raisons and nom not in gardees and nom not in TOUJOURS:
            del raisons[nom]


def lire_table_apprise(racine: Path) -> dict[str, list[str]]:
    """{chemin : [suites]} de tests/select_suites_appris.tsv (deux colonnes séparées par une tabulation, # et lignes vides ignorés) ; absente : {}. Lève ListeInvalide : illisible ou ligne mal formée."""
    return _search().read_learnt_table(racine)


def ajouter_liens_appris(racine: Path, chemins: list[str], raisons: dict[str, list[str]]) -> None:
    """Ajoute à chaque chemin de la plage ou de l'index les suites que la table lui lie (jamais un retrait) ; un lien vers une suite qui n'existe pas est ignoré et nommé sur stderr. Lève ListeInvalide."""
    if not lire_table_apprise(racine):
        return
    suites = _declared_suites(suites_python(racine), suites_shell(racine))
    module = _search(suites=suites)
    _keeping_all(raisons, lambda: module.add_learnt_links(racine, chemins, raisons))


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


def _lire_blob(racine: Path, version: str | None, chemin: str) -> str | None:
    """Le texte d'un fichier ordinaire à une version Git (None : l'index) ; None si le chemin est absent, illisible, ou n'est pas un fichier (un dossier à sa place)."""
    objet = f":{chemin}" if version is None else f"{version}:{chemin}"
    try:
        fait = subprocess.run(["git", "cat-file", "blob", objet], cwd=racine, capture_output=True)
    except OSError:
        return None
    if fait.returncode != 0:
        return None
    try:
        return fait.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None


def suites_protectrices(racine: Path, plage: str | None = None) -> set[str]:
    """D7 : les noms de tests/suites_protectrices.txt, lus dans l'union de la base et du sommet (un nom retiré sur la branche reste exigé sur sa poussée).
    Lève ListeInvalide : le fichier est absent ou illisible au sommet, quelle que soit la base (plus strict que tests/suites_protection.txt)."""
    avant, apres = _versions(plage)
    texte_apres = _lire_blob(racine, apres, LISTE_PROTECTRICES)
    if texte_apres is None:
        raise ListeInvalide(f"liste des suites protectrices absente ou illisible au sommet ({LISTE_PROTECTRICES})")
    noms = _suites_de_protection(texte_apres)
    texte_avant = _lire_blob(racine, avant, LISTE_PROTECTRICES)
    if texte_avant is not None:
        noms |= _suites_de_protection(texte_avant)
    return noms


def _module_de_tools(chemin: str) -> str | None:
    """Le nom du module d'un fichier .py directement sous tools/ ; None pour tout autre chemin."""
    return _search()._module_name(chemin)


def _importe(texte: str, module: str) -> bool:
    """Vrai si le texte importe le module (`import <module>` ou `from <module> import`, sous-modules compris), jamais par la simple mention du radical."""
    return _search()._imports(texte, module)


def suites_des_tests_touches(racine: Path, chemins: list[str], plage: str | None = None, raisons: dict[str, list[str]] | None = None,
                             complets: list[str] | None = None) -> dict[str, str]:
    """Repli sur le code 3 (réserve 273, change test-strategy-code3-touched-first D1) : {suite : raison}, l'union de (a) les gardes toujours sélectionnées, chaque suite de
    tests/suites_protection.txt qui existe dans tests/ et les suites dont un test est touché (un chemin sous tests/<suite>/, ou un script de tests/suites_shell.txt) ; (b) et (d) les suites
    que les règles ordinaires et la table apprise donnent aux chemins (`raisons`, calculées par selectionner) ; (c) pour chaque chemin qui exige l'exécution complète (`complets`), les suites
    dont un test le nomme par son chemin entier ou en importe le module (un fichier .py directement sous tools/), jamais par le seul radical (H-6) ; (e) les suites protectrices (D7).
    Lève ListeInvalide (textes de tests ou liste des protectrices illisibles : code 2 au sélecteur). Remplace : la règle « un fichier hors tests/ n'ajoute rien ». Retrait : quand le lanceur n'a plus de code 3."""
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
    for suite in sorted(raisons or {}):
        liste.setdefault(suite, " ; ".join(raisons[suite][:3]))
    if complets:
        try:
            textes = textes_des_suites(racine, sorted(py), shell)
        except (OSError, UnicodeError):
            raise ListeInvalide("textes des tests illisibles") from None
        for chemin in complets:
            module = _module_de_tools(chemin)
            for suite in sorted(textes):
                if suite in liste:
                    continue
                if chemin in textes[suite]:
                    liste[suite] = f"{chemin} (chemin nommé par ses tests)"
                elif module is not None and _importe(textes[suite], module):
                    liste[suite] = f"{chemin} (module importé par ses tests)"
    for suite in sorted(suites_protectrices(racine, plage)):
        liste.setdefault(suite, RAISON_PROTECTRICE)
    return liste


# Change suites-lourdes-perimetre (R-20261221-54 (2), cadrage de Winston du 21/12, §2) : avant poussée, run_all, les suites ci_local (sauf la mesure du masquage) et portables_mac ne sont lancées que si la
# plage touche leur périmètre, la table du code sous test ci-dessous (source unique) ; sinon le sélecteur les dit « reportée à la nuit » et le lanceur les retire du reste du produit (elles tournent à 01:00 sur main).
# Un motif terminé par « / » est un préfixe de dossier ; un autre est un chemin exact ; PREFIXES_LOURDS sont des préfixes de nom de fichier (la liste du train pour ci_local, Q4 a) ; EXCLUS_LOURDS retire du préfixe
# un chemin que la suite n'exerce pas (preuve_arbre.py : exercé par run_all seul). La fermeture des imports Python (modules de tools/ importés par un module de la table) est calculée à chaque lancement.
# Inconnu : rien de reporté (plage illisible, listes des gardes illisibles). Jamais reportées : les gardes, les protectrices, les TOUJOURS, la mesure du masquage. Remplace : la sélection de ces suites par la seule mention d'un radical.
# Retrait : quand ces suites ne tournent plus avant poussée.
SUITE_RUN_ALL = "run_all"
SUITE_PORTABLES = "portables_mac"
ORDRE_DES_SUITES = "tools/suite_order.py"   # le chemin commun aux trois périmètres, écrit une fois : il n'est pas groupé avec un autre chemin de la liste fermée de la route B (une seule définition, finish_checks.py)
PERIMETRES_LOURDS = {
    "run_all": {
        "exacts": ("tests/run_all.sh", "tests/suites_shell.txt", "tests/dossier_nuit/lecteurs_admis.json", ORDRE_DES_SUITES, "tools/db.py",
                   "tools/voie_protegee.py", "tools/preuve_arbre.py", "tools/famille_outillage.py", "tools/lab_paths.sh", "tools/lab_paths.py", "tools/npm_lock_check.py",
                   "tools/npm_ci_conditions.py", "tools/ci_local.sh", "ci/Dockerfile", "mothra/package.json", "edition/manifest.yaml", "tools/morning_state.sh",
                   "tools/finish_lock.py", "tools/select_suites.py", "tools/clearance_masquage.py", "tools/porte_masquage.py", "tools/echappements.py",
                   "tools/suite_engine.sh", "tools/suite_search.py", "workshop.version", "workshop.json"),
        "dossiers": ("tests/run_all/", "tests/ci_local/"),
        "motifs": (r"mothra/[^/]+/package\.json",),
        "prefixes": (),
    },
    "ci_local": {
        "exacts": ("tools/ci_local.sh", "ci/passage.sh", "tools/e2e_steps.sh", "ci/Dockerfile", "docker-compose.yml", "tools/finish_lock.sh", "tools/finish_lock.py", "tools/lab_paths.sh",
                   ORDRE_DES_SUITES, "tools/voie_protegee.py", "tools/dbtest.sh", "tests/mothra_donnees/reglages_fictifs.yaml", "mothra/.node-version",
                   "tests/run_all.sh", "tools/suite_engine.sh", "workshop.version", "workshop.json",
                   # R-20261222-17 : des tests des enveloppes, seuls ceux qui lancent ou lisent ci_local
                   "tests/outils_figes/test_outils_figes.py", "tests/outils_figes/test_gestes.py", "tests/outils_figes/test_enveloppes_forme_p.py",
                   "tests/outils_figes/test_forme_p_avant_relance.py", "tests/outils_figes/test_npm_ci_enveloppe.py"),
        "dossiers": ("tests/ci_local/",),
        "motifs": (),
        "prefixes": CHEMINS_TRAIN,
    },
    "portables_mac": {
        "exacts": ("tools/portables_mac.sh", "tools/com.pmzilla.portables-mac.plist", "tools/finish_lock.py", "tools/lab_paths.sh", "tools/nuit_trunk.py", "tools/echappements.py",
                   "tools/night_settings.json", "tools/night_settings.py", ORDRE_DES_SUITES, "tools/select_suites.py", "tools/voie_protegee.py", "tests/run_all.sh", "docs/pmzilla/installation.md",
                   "docs/pmzilla/manuel.md", "docs/pmzilla/orchestration.md", "tools/suite_engine.sh", "tools/suite_search.py", "workshop.version", "workshop.json"),
        "dossiers": ("tests/portables_mac/",),
        "motifs": (),
        "prefixes": (),
    },
    # Change test-strategy-suite-scopes (lot 1, décision du 23/12) : les trois groupes d'atelier ("suites" : leurs membres). Leur périmètre seul les garde (pas de filet), il ne fait que reporter.
    "outils_figes": {
        "suites": ("outils_figes", "outils_figes_environnement", "outils_figes_pousser", "outils_figes_worktree"),
        "exacts": ("tools/releve_forme.py", "tools/releve_forme.py.lock", "tools/releves_forme.txt"),
        "dossiers": ("tools/outils_figes/", "tests/outils_figes/", "tests/outils_figes_environnement/", "tests/outils_figes_pousser/", "tests/outils_figes_worktree/"),
        "motifs": (),
        "prefixes": (),
    },
    "preuve_mecanique": {
        "suites": ("preuve_mecanique",),
        "exacts": ("tools/preuve_mecanique.py",),
        "dossiers": ("tests/preuve_mecanique/",),
        "motifs": (),
        "prefixes": (),
    },
    "finish_checks": {
        "suites": ("finish_checks", "finish_checks_controles", "finish_checks_symboles", "finish_checks_tranches"),
        "exacts": ("tools/finish_checks.py",),
        "dossiers": ("tests/finish_checks/", "tests/finish_checks_controles/", "tests/finish_checks_symboles/", "tests/finish_checks_tranches/"),
        "motifs": (r"tools/finish_[a-z0-9_]+\.txt",),   # ses listes de données (H4), sans les nommer : le sélecteur ne les lit pas, seul tools/voie_protegee.py classe
        "prefixes": (),
    },
}
SUITES_MAC = "tests/suites_mac.txt"   # R-20261222-47 : ne garde plus aucun des trois groupes d'avant, filet compris (leurs tests le nomment par son chemin entier)
EXCLUS_LOURDS = {"ci_local": ("tools/preuve_arbre.py",)}
RAISON_REPORTEE = "reportée à la nuit"


def _fermeture_imports(racine: Path, exacts: set[str]) -> set[str]:
    """Les modules directs de tools/ importés, de proche en proche, par les modules .py de l'ensemble (lus dans le dossier de --root) ; l'ensemble d'entrée y est compris."""
    return _search()._import_closure(racine, exacts)


def _scope_of(group: str, bounds: dict, suites: list[str]) -> dict:
    """One line of PERIMETRES_LOURDS in the form the search takes."""
    workshop = "suites" in bounds
    return {"suites": suites, "exact": bounds["exacts"], "folders": bounds["dossiers"], "patterns": bounds["motifs"],
            "prefixes": bounds["prefixes"], "excluded": EXCLUS_LOURDS.get(group, ()),
            "member_folder": MEMBER_FOLDER if workshop else None, "chosen_when_touched": group == "ci_local",
            "kept_in_doubt": group == "outils_figes", "workshop_group": workshop}


def _dans_perimetre(chemin: str, groupe: str, perimetre: dict, fermes: set[str]) -> bool:
    return _search()._in_scope(chemin, groupe, _scope_of(groupe, perimetre, []), fermes)


def _named_only_by_envelope_suites(chemin: str, py: list[str], shell: dict[str, str], textes: dict[str, str], npm: dict[str, str], envelope_suites: list[str]) -> bool:
    """La règle du doute de appliquer_regle_du_train, pour outils_figes : seules des suites d'enveloppes et de ci_local (dont au moins une d'enveloppes) nomment ce chemin."""
    module = _search(suites=_declared_suites(py, shell), exact_only=_package_json_rule(py), package_suites=npm)
    return module._named_only_by_doubt_group(chemin, textes, envelope_suites)


def reporter_lourdes(racine: Path, chemins: list[str], raisons: dict[str, list[str]], plage: str | None) -> list[str]:
    """Les suites lourdes (run_all, portables_mac, ci_local et ci_local_* sauf la mesure du masquage, et les groupes d'atelier outils_figes, preuve_mecanique, finish_checks) que la plage ne touche pas : à reporter à la nuit.
    Une suite est touchée quand un chemin de la plage est dans sa table (avec la fermeture des imports) ou quand la table apprise la lie à un chemin (un groupe d'atelier : à l'un de ses membres). En plus, pour les trois
    groupes d'avant : un de leurs tests nomme par son chemin entier, ou importe, un chemin qu'aucune de leurs trois tables ne porte (filet, règle H-6) ; pour outils_figes : règle du doute (seules des suites d'enveloppes et de ci_local nomment un chemin hors de tout périmètre).
    Jamais une garde, une protectrice, une suite de TOUJOURS ni la mesure du masquage. Inconnu : liste vide."""
    try:
        py = suites_python(racine)
        shell = suites_shell(racine)
        protection = suites_de_protection(racine, plage)
        if protection is None:
            return []
        gardees = protection | suites_protectrices(racine, plage) | set(TOUJOURS) | {SUITE_MESURE_MASQUAGE}
        connues = set(py) | set(shell.values())
        groupes = {SUITE_RUN_ALL: [SUITE_RUN_ALL], SUITE_PORTABLES: [SUITE_PORTABLES],
                   "ci_local": sorted(n for n in connues if n == "ci_local" or n.startswith("ci_local_"))}
        groupes["ci_local"] = [n for n in groupes["ci_local"] if n != SUITE_MESURE_MASQUAGE]
        for groupe, perimetre in PERIMETRES_LOURDS.items():
            if "suites" in perimetre:
                groupes[groupe] = list(perimetre["suites"])
        npm = suites_npm(racine)
    except (ListeInvalide, OSError, UnicodeError):
        return []
    scopes = {groupe: _scope_of(groupe, perimetre, groupes[groupe]) for groupe, perimetre in PERIMETRES_LOURDS.items()}
    # the entry judges with values taken before the call; the module only receives copies it may alter
    never_deferred = frozenset(gardees)
    grouped = frozenset(suite for scope in scopes.values() for suite in scope["suites"])
    module = _search(suites=_declared_suites(sorted(py), shell), exact_only=_package_json_rule(py), package_suites=npm,
                     scopes=copy.deepcopy(scopes), never_deferred=set(never_deferred))
    reportees = _keeping_all(raisons, lambda: module.defer_heavy_suites(racine, chemins, raisons))
    # the entry keeps the last word: nothing kept or outside a scope is put off
    refused = sorted(s for s in reportees if s in never_deferred or s not in grouped)
    if refused:
        raise SearchRefused(SEARCH_REFUSED + refused[0])
    return reportees


def imprimer_reportees(reportees: list[str]) -> None:
    for suite in reportees:
        print(f"{PREFIXE}{RAISON_REPORTEE} : {suite} (périmètre non touché)")


def main(argv: list[str]) -> int:
    try:
        return _run(argv)
    except SearchRefused as error:
        print(f"{PREFIXE}{error}", file=sys.stderr)
        return 2
    except SystemExit:   # raised by a call of the module: never its own exit code
        print(f"{PREFIXE}{SEARCH_UNAVAILABLE}", file=sys.stderr)
        return 2


def _run(argv: list[str]) -> int:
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
    base_tests = "--base-tests" in arguments
    if base_tests:
        arguments.remove("--base-tests")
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
    if base_tests and (plage is None or lecteurs or gardes is not None or passe_mac is not None):
        return erreur_usage("--base-tests demande --range seul")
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
    if base_tests:
        try:
            names = touched_database_tests(racine, chemins)
        except (ListeInvalide, OSError) as error:
            print(f"{PREFIXE}{error}", file=sys.stderr)
            return 2
        for name in names:
            print(name)
        return 0
    famille_illisible = False
    try:
        familles = lire_familles(racine)
    except ListeInvalide:
        familles, famille_illisible = {}, True   # fermé par défaut : code 3, la liste nommée (comme la table apprise)
    try:
        raisons, complets = selectionner(racine, chemins, Contenu(racine, plage), repli=True, familles=familles)
        # la table apprise vient après toutes les autres règles ; illisible : code 2 (D1, échec fermé : le repli la lit aussi)
        ajouter_liens_appris(racine, chemins, raisons)
    except ListeInvalide as erreur:
        print(f"{PREFIXE}{erreur}", file=sys.stderr)
        return 2
    if famille_illisible:
        complets = [*complets, LISTE_FAMILLES]
    if complets:
        try:
            repli = suites_des_tests_touches(racine, chemins, plage, raisons, complets)
        except ListeInvalide as erreur:
            print(f"{PREFIXE}{erreur}", file=sys.stderr)
            return 2
        ajouter_familles_repli(repli, familles, set(suites_python(racine)) | set(suites_shell(racine).values()))
        reportees = reporter_lourdes(racine, chemins, raisons, plage)
        for suite, liste in raisons.items():
            if liste and liste[0].startswith(_load_search().SCOPE_REASON):
                repli[suite] = liste[0]
        print(f"{PREFIXE}exécution complète requise : {', '.join(complets)}")
        for suite in sorted(repli):
            if suite not in reportees:
                print(f"{PREFIXE}{suite} : {repli[suite]}")
        imprimer_reportees(reportees)
        return 3
    ajouter_familles(raisons, familles, set(suites_python(racine)) | set(suites_shell(racine).values()))
    reportees = reporter_lourdes(racine, chemins, raisons, plage)
    for suite in sorted(raisons):
        if suite not in reportees:
            print(f"{PREFIXE}{suite} : {' ; '.join(raisons[suite][:3])}")
    imprimer_reportees(reportees)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
