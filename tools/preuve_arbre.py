#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
PMZilla Lab : UNE fonction calcule la preuve d'un arbre (change ci-local-runner, design D8, tâche 12.4).

    python3 -I tools/preuve_arbre.py <arbre> [--worktree <chemin>]

Exemple (l'arbre est un hachage Git de 40 caractères) :

    python3 tools/preuve_arbre.py 0123456789abcdef0123456789abcdef01234567

`preuve(arbre, worktree=None)` rend :
  - `complete` : l'empreinte du runner complet du worktree (pmzilla-run-all-ok) égale l'arbre (repli de l'auteur, gardé : R-20261101-76) ;
  - sinon `conteneur` : `ci/preuves` du dossier de données du lab porte l'arbre avec les trois phases (portable, base, e2e) ET pmzilla-run-mac-ok
    du dossier Git commun (écrit par `bash tests/run_all.sh --mac`, D7) le porte aussi ;
  - sinon `ciblee` : l'empreinte de branche du worktree (pmzilla-run-branch-ok, `run_all.sh --branch`) égale l'arbre (jusqu'à D10) ;
  - sinon None.
`complete` et `ciblee` ne se lisent qu'avec un worktree ; `conteneur` se lit sans (le dossier Git commun est alors celui du dossier courant).

CLI : imprime le mot (`complete`, `conteneur`, `ciblee`) ou `aucune`. Codes de sortie : 0 une preuve, 1 aucune preuve, 2 calcul impossible ou usage
(Git en échec quand le fichier du Mac doit être lu, arbre mal formé). Un appelant qui reçoit 2, ou toute autre sortie, n'a PAS de preuve (fermé).
Le module ne lit que : ces quatre fichiers, ci/preuves-index sur demande, ci/preuves-train, et le dossier Git commun (git rev-parse). Il n'écrit rien, sauf UNE ligne de ci/preuves-train du dossier de données
(`--ecrire-train <arbre> <porte>`, seul écrivain, appelé par l'ancien train retiré après une porte verte et avant la fusion ; change train-proof-time-type-matrix, design D5, D6, I6). Bibliothèque standard seulement.

La note des preuves du train (`ci/preuves-train`) : première ligne `# pmzilla-preuves-train format 1`, puis une ligne par arbre : l'arbre (40 hexadécimaux), la porte (legere, courte, suite, complete), l'horodatage UTC, séparés par
des tabulations ; fichier du seul propriétaire (0600) ; les lignes de plus d'un an tombent à chaque écriture. `preuves_train_path()` donne le fichier, `preuve_du_train(arbre, fichier=None)` dit si une ligne porte l'arbre (fichier
absent, illisible ou ligne mal formée : faux, fermé), `ecrire_train(arbre, porte, fichier=None)` ajoute la ligne ; `--lire-train <arbre>` (lu par le crochet pre-push) imprime `train` (code 0) ou `aucune` (code 1), usage : code 2.
Remplace : rien (le crochet ne lisait que des preuves d'inscription). Retrait : avec le change train-proof-time-type-matrix.

workflow-pruning (parties U et E ; R-20261204-05, -06) : `conteneur-seul` (la ligne de preuve du conteneur de l'arbre, trois phases, sans la passe Mac) seulement avec un worktree et une base de l'appelant et
pour une branche dont aucun chemin n'est de classe sensible ou juge (`select_suites.passe_mac_exigee`, R-20261215-61, -78 ; la marque de retour U-D6 la supprime) ; ordre des mots : complete, conteneur, conteneur-seul, legere, ciblee. Les lignes de
ci/preuves ont trois champs (anciennes) ou quatre (le quatrième : l'empreinte du runner de tools/ci_local.sh, U-D2). `preuve_reutilisable(arbre, worktree, cle, runner)`, ligne de commande
`<arbre> --reutilisable --cle <clé> --runner <empreinte>` : « conteneur », « conteneur,mac » (0), « aucune <raison> » (1), calcul impossible (2) : la seule décision de la reprise, lue par l'ancien train retiré.
Remplace : la lecture des seules lignes de trois champs. Retrait : la reprise tombe avec une décision de l'auteur ; conteneur-seul avec sa clause de retour rendue permanente.

Preuve d'index (tooling-proof-in-container, T2, D1, R-20261104-7 P5) :

    python3 -I tools/preuve_arbre.py --index <arbre> [--suites a,b]

`index_proven(arbre, suites, fichier)` : une ligne verte de `ci/preuves-index` du dossier de données (ou du fichier que nomme CI_LOCAL_PREUVES_INDEX, pour
les tests) porte l'arbre et couvre les suites demandées (`complet`, ou toutes les suites nommées). La ligne de commande imprime `conteneur-index` (code 0)
ou `aucune` (code 1) ; usage ou arbre mal formé : code 2. Une ligne d'index, même `complet`, n'est pas une preuve de commit par elle-même : `preuve()` ne la lit que sur demande
(ci-dessous). Appelant : tests/run_all.sh (écriture de l'empreinte ciblée d'une session). Écrit par tools/ci_local.sh, seulement après un passage `--index` vert.
Remplace : rien (le runner de session écrivait l'empreinte ciblée sans preuve du conteneur). Retrait : permanent, tant que le pre-commit exige un passage vert.

La passe d'index complète tient lieu de la partie conteneur (gates-rebase-and-index-proof, D6, R-20261127-08 (7)) :

    python3 -I tools/preuve_arbre.py <arbre> [--worktree <chemin>] --index-complet

`preuve(arbre, worktree, avec_index_complet=True)` : `conteneur` vaut aussi quand pmzilla-run-mac-ok porte l'arbre ET qu'une ligne de ci/preuves-index du dossier de données (jamais le
fichier d'une variable d'essai) porte l'arbre avec le champ « suites » exactement `complet` (`index_complete_proven`). Une ligne de suites nommées ne compte jamais ; sans la demande (faux par
défaut, forme du crochet pre-push), la définition d'avant reste, sans la ligne d'index. La passe `--index` sans suite ne s'écrit qu'après les trois phases vertes (tools/ci_local.sh).
Remplace : pour un arbre qui a sa passe d'index complète, le second passage du conteneur (`ci_local.sh run <branche>`) avant l'inscription. Retrait : permanent tant que le conteneur est la preuve ;
tombe si la passe d'index cesse de lancer les trois phases.

Preuve légère d'une branche documentaire (change light-gate-doc-branches, design D1 à D6, R-20261203-32 ; décisions de l'auteur R-20261203-37) :

    python3 -I tools/preuve_arbre.py --legere <base>...<sommet> [--repo <dossier>]
    python3 -I tools/preuve_arbre.py --legere <base>...<sommet> --arbre <arbre> [--repo <dossier>]

`documentaire(repo, base, sommet)` rend `(suites, None)` ou `(None, raison)` : la plage est documentaire quand sa différence (`git diff --name-only --no-renames -z base...sommet`) n'est pas vide, que chacun de ses chemins est
sous `openspec/` ou `_bmad-output/` (`chemins_documentaires`), que le contrôle de masquage de tools/finish_checks.py (`masking-range`, lancé en SOUS-PROCESSUS, jamais importé, jamais relu ici : le crochet pre-commit importe
ce module, un import ferait entrer finish_checks.py dans le périmètre (A)) ne trouve aucun chemin de masquage, que l'ensemble léger se calcule (`ensemble_leger` : l'union de `select_suites.py --range` et de
`select_suites.py --openspec-readers`, sous-processus aussi ; code 3 de la plage, suite du Mac de tests/suites_mac.txt, garde manquante `identifiants_personnels` ou `secret_scan`, nom hors de la règle des noms de suite
du script de CI : jamais documentaire) et que la porte légère n'est pas suspendue (la marque `ci/porte-legere-suspendue` du dossier de données : présente, ou illisible, suspend ; aucun outil ne l'écrit ni ne la retire ; paramètre
`suspension` pour les tests, aucune variable d'environnement). Toute erreur de calcul est « non documentaire » (« calcul impossible »), jamais un refus propre : l'appelant prend le chemin complet. Raisons :
`porte légère suspendue`, `calcul impossible`, `aucun chemin changé`, `chemin hors de openspec/ et _bmad-output/ : <chemin>`, `chemin de masquage : <chemin>`, `exécution complète requise par la sélection`,
`suite du Mac dans la sélection : <suite>`.
`preuve_legere(repo, base, sommet, arbre)` rend les suites quand la plage est documentaire, que `arbre` est celui du sommet et qu'UNE ligne de ci/preuves-index du dossier de données (jamais le fichier d'une variable
d'essai) porte l'arbre et couvre tout l'ensemble (les lignes ne s'additionnent pas ; `complet` couvre), sinon None. `preuve(…, base=, tip=)` rend alors `legere` entre `conteneur` et `ciblee`, avec un worktree.
La ligne de commande `--legere` imprime `legere : <suites>` (code 0) ou `complete requise : <raison>` (code 1) ; avec `--arbre`, `legere` (code 0) seulement quand `preuve_legere` tient pour cet arbre, sinon `aucune` (code 1) ;
usage ou panne : code 2, rien sur la sortie standard. Le dépôt est le dossier courant, ou `--repo`. Ce module lit tests/suites_mac.txt du dépôt donné (liste du Mac, R-20261203-37 : elle est dans RACINES_GARDES_A).
Appelants : l'ancien train retiré (`proof_of`, `add`, `list`, passage), l'ancien train retiré (`--legere`, porte légère) et tools/hooks/pre-push (`--legere --arbre`, poussée de main).
Remplace : pour une branche documentaire, la preuve complète de l'inscription et de la porte (R-20261106-17 Q3). Retrait : avec la porte légère, sur décision de l'auteur.

La famille de l'outillage dans l'ensemble court (train-proof-time-tooling-family, design D3, interface I2 ; R-20261206-10, -89) : `ensemble_court` rend aussi `EnsembleCourt.reportees`, un dictionnaire {suite : chemin de la plage qui l'a
sélectionnée} des suites de tests/suites_outillage.txt (`famille_outillage.famille`) que la plage ne touche que par une simple mention : ni leur dossier de tests, ni un fichier qu'elles lisent vraiment (`famille_outillage.lectures`),
ni un chemin de tools/finish_protected.txt ou de la liste retirée des chemins du runner (lus au sommet) ; elles vont à la preuve lourde de la nuit. Une garde toujours sélectionnée, une suite du masquage, une suite dont les lectures ne se
déterminent pas ne sont jamais reportées ; une des trois listes illisible : « calcul impossible ». La ligne de commande `--courte` imprime alors une seconde ligne `reportees : <suite>=<chemin>,…` (triée par suite), que lit l'ancien train retiré.
La marque de la session : `raison_suspension(repo, base, suspension)` rend `porte légère suspendue` (marque de la session) ou None ; les ensembles léger (`documentaire`) et court (`ensemble_court`) l'appellent. Aucune marque de nuit ni plafond de fusions n'est lu
(voie 1, change test-strategy-night-without-freeze) : une nuit en échec ne suspend rien.
Remplace : la sélection de toute suite de l'outillage qui nomme un fichier de la plage. Retrait : avec la règle de contact, sur décision de l'auteur.

Appelants : l'ancien train retiré (`proof_of`, import à la demande, avec la demande), tools/hooks/pre-commit et tests/run_all.sh --staged (avec la demande) et tools/hooks/pre-push (`python3 -I`,
sans la demande, pour l'arbre poussé : `complete` ou `conteneur` passent, `ciblee` jamais).

Remplace : les deux lectures séparées de l'empreinte complète et de l'empreinte de branche de l'ancien train retiré (déplacées ici, une seule source).
Retrait : `ciblee` tombe avec D10 (`--branch`, dix trains verts sur conteneurs) ; le module reste tant que la preuve `conteneur` existe.
"""
from __future__ import annotations

import collections
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

HEX40 = re.compile(r"[0-9a-f]{40}")
FINGERPRINT = "pmzilla-run-all-ok"        # écrit par tests/run_all.sh (lancement complet) ; source du nom : tests/run_all.sh
BRANCH_FINGERPRINT = "pmzilla-run-branch-ok"   # écrit par `tests/run_all.sh --branch` ; source du nom : tests/run_all.sh
MAC_FINGERPRINT = "pmzilla-run-mac-ok"     # écrit par `tests/run_all.sh --mac` (D7) ; source du nom : tests/run_all.sh
PHASES = ("portable", "base", "e2e")        # source : ci/passage.sh (D2) ; les trois sont exigées
GIT_TIMEOUT = 30
_GIT_REMOVED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS",
                "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS")


class PreuveImpossible(Exception):
    """Le calcul ne peut pas aboutir (Git en échec, arbre mal formé) : l'appelant n'a pas de preuve."""


def _git(repo, *args):
    env = {k: v for k, v in os.environ.items() if k not in _GIT_REMOVED}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT, env=env, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    return r.returncode, r.stdout


def fingerprint_of(path):
    """L'arbre noté par le dernier runner complet réussi dans ce worktree (fichier lu par le crochet pre-push), ou None."""
    code, out = _git(path, "rev-parse", "--path-format=absolute", "--git-path", FINGERPRINT)
    if code != 0 or not out.strip():
        return None
    try:
        texte = Path(out.strip()).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return texte if HEX40.fullmatch(texte) else None


def branch_fingerprint_of(path):
    """(arbre, suites) de l'empreinte de branche (« <arbre><tab><suites séparées par des virgules> »), ou None quand le fichier manque ou est mal
    formé. Jamais l'empreinte ciblée par commit (pmzilla-run-targeted-ok : lue par aucune fonction de ce module)."""
    code, out = _git(path, "rev-parse", "--path-format=absolute", "--git-path", BRANCH_FINGERPRINT)
    if code != 0 or not out.strip():
        return None
    try:
        texte = Path(out.strip()).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    champs = texte.split("\t")
    if len(champs) != 2 or not HEX40.fullmatch(champs[0]):
        return None
    return champs[0], [s for s in champs[1].split(",") if s]


def preuves_path():
    """ci/preuves du dossier de données du lab (même source que tools/ci_local.sh : tools/lab_paths)."""
    import lab_paths
    return lab_paths.data_folder() / "ci" / "preuves"


def container_phases(arbre, fichier=None):
    """Les phases de la ligne de `ci/preuves` pour cet arbre (liste), ou None quand le fichier manque ou n'a pas de ligne de cet arbre.
    Ligne : <arbre><tab><clé d'image><tab><phases séparées par des virgules>. Une ligne mal formée est ignorée."""
    try:
        texte = (fichier or preuves_path()).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    trouvee = None
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) in (3, 4) and champs[0] == arbre:   # workflow-pruning, U-D2 : une ligne de trois ou de quatre champs ; une autre forme est ignorée
            trouvee = [p for p in champs[2].split(",") if p]
    return trouvee


def container_proven(arbre, fichier=None):
    """True quand la ligne de ci/preuves pour l'arbre porte EXACTEMENT portable,base,e2e dans cet ordre (D6) ; une autre liste n'est pas une preuve."""
    phases = container_phases(arbre, fichier)
    return phases is not None and tuple(phases) == PHASES


def mac_path(worktree=None):
    """pmzilla-run-mac-ok du dossier Git commun du worktree (du dossier courant sans worktree). PreuveImpossible quand Git ne répond pas."""
    code, out = _git(worktree or os.getcwd(), "rev-parse", "--path-format=absolute", "--git-common-dir")
    if code != 0 or not out.strip():
        raise PreuveImpossible("git")
    return Path(out.strip()) / MAC_FINGERPRINT


def mac_proven(arbre, worktree=None, fichier=None):
    """True quand pmzilla-run-mac-ok porte une ligne égale à l'arbre."""
    try:
        texte = (fichier or mac_path(worktree)).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return arbre in texte.split("\n")


PASSE_MAC_NON_EXIGEE = "select_suites : passe Mac : non exigée"   # la ligne de `select_suites.py --passe-mac-exigee` ; source : tools/select_suites.py


def _passe_mac_exigee(repo, base, tip, outils=None):
    """Le critère unique de la passe Mac (R-20261215-61, -78), calculé par `select_suites.py --passe-mac-exigee` (sous-processus : ce module n'importe pas select_suites) ; fermé : seule la ligne « non exigée » du code 0 la lève."""
    try:
        if not _plage_valide(base, tip):
            return True
        code, sortie = _lancer([sys.executable, "-I", _outil("select_suites.py", outils), "--passe-mac-exigee", f"{base}...{tip}", "--root", repo])
        return not (code == 0 and sortie.strip() == PASSE_MAC_NON_EXIGEE)
    except Exception:
        return True


def preuve(arbre, worktree=None, preuves=None, mac=None, avec_index_complet=False, index=None, base=None, tip=None, suspension=None, outils=None, marque=None):
    """« complete », « conteneur », « conteneur-seul », « legere », « ciblee » ou None, dans cet ordre (D8 ; light-gate-doc-branches, D3 ; workflow-pruning, U-D3). `marque` : la marque de retour de la passe Mac, pour les tests. `preuves`, `mac` et `index` : chemins des fichiers, pour les tests.
    `base` et `tip` (la plage de la branche) avec un worktree : la preuve légère (`preuve_legere`) vient entre `conteneur` et `ciblee` ; sans eux, jamais. `suspension` et `outils` : pour les tests.
    `avec_index_complet` (faux par défaut, gates-rebase-and-index-proof, D6) : une ligne `complet` de ci/preuves-index porte aussi la partie conteneur de `conteneur`.
    PreuveImpossible quand le fichier du Mac doit être lu et que Git ne répond pas."""
    if not isinstance(arbre, str) or not HEX40.fullmatch(arbre):
        raise PreuveImpossible("arbre")
    if worktree is not None and fingerprint_of(worktree) == arbre:
        return "complete"
    partie_conteneur = container_proven(arbre, preuves) or (avec_index_complet and index_complete_proven(arbre, index))
    if partie_conteneur and mac_proven(arbre, worktree, mac):
        return "conteneur"
    # workflow-pruning, U-D3 : la preuve du conteneur seule, sans la passe Mac, pour une branche dont la sélection ne nomme aucune suite du Mac ; seulement avec un worktree ET une base de l'appelant
    # (le crochet pre-push n'en donne aucune : il n'obtient jamais ce mot)
    if partie_conteneur and worktree is not None and base and not _marque_presente(marque) and not _passe_mac_exigee(worktree, base, tip or "HEAD", outils=outils):
        return "conteneur-seul"
    if worktree is not None and base and tip and preuve_legere(worktree, base, tip, arbre, outils=outils, suspension=suspension, index=index) is not None:
        return "legere"
    if worktree is not None:
        branche = branch_fingerprint_of(worktree)
        if branche is not None and branche[0] == arbre:
            return "ciblee"
    return None


INDEX_FILE_VARIABLE = "CI_LOCAL_PREUVES_INDEX"   # variable d'essai de tools/ci_local.sh (T2, R-20261104-7 P5 (ii)) ; source du nom : tools/ci_local.sh
SUITE_NAME = re.compile(r"[A-Za-z0-9_]+")        # source : tools/ci_local.sh (nom_suite_valide)
COMPLETE = "complet"                              # champ « suites » d'une ligne écrite par un passage complet ; source : tools/ci_local.sh


def preuves_index_donnees_path():
    """ci/preuves-index du dossier de données du lab (même source que tools/ci_local.sh), jamais le fichier d'une variable d'essai."""
    import lab_paths
    return lab_paths.data_folder() / "ci" / "preuves-index"


def preuves_index_path():
    """ci/preuves-index du dossier de données du lab (même source que tools/ci_local.sh), ou le fichier que nomme CI_LOCAL_PREUVES_INDEX (tests)."""
    nomme = os.environ.get(INDEX_FILE_VARIABLE)
    if nomme:
        return Path(nomme)
    return preuves_index_donnees_path()


def index_complete_proven(arbre, fichier=None):
    """True quand UNE ligne de ci/preuves-index porte l'arbre avec le champ « suites » exactement `complet` (gates-rebase-and-index-proof, D6) : le passage `--index`
    sans suite, dont les trois phases sont vertes. Le fichier est celui du dossier de données du lab, ou le fichier passé en paramètre (les tests) : jamais
    CI_LOCAL_PREUVES_INDEX ni aucune variable d'environnement. Une ligne de suites nommées, ou qui nomme `complet` parmi d'autres, ne compte jamais."""
    try:
        texte = (fichier or preuves_index_donnees_path()).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) == 3 and champs[0] == arbre and champs[2] == COMPLETE:
            return True
    return False


def index_proven(arbre, suites=(), fichier=None):
    """True quand UNE ligne du fichier des preuves d'index porte cet arbre (tooling-proof-in-container, T2, D1) et couvre la demande : son champ
    « suites » est `complet`, ou contient toutes les suites demandées. Sans suite demandée, une ligne de l'arbre suffit. Ligne :
    <arbre><tab><clé d'image><tab><suites séparées par des virgules, ou complet>, sans champ de verdict (seule une exécution verte l'écrit). Une ligne mal
    formée est ignorée. Les lignes ne s'additionnent pas : une seule doit couvrir la demande. Seule la ligne `complet` compte pour preuve(), sur demande (index_complete_proven)."""
    try:
        texte = (fichier or preuves_index_path()).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    demande = set(suites)
    # Décision R-20261104-58 Q1 (a). Remplace : l'acceptation d'un champ qui contient complet. Retrait : permanent tant que complet désigne le mode complet de la preuve d'index.
    exige_complet = COMPLETE in demande   # le mode complet n'est prouvé que par une ligne « complet » exacte, jamais par une liste qui le nomme
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) not in (3, 5) or champs[0] != arbre:   # train-proof-time-base-e2e-phases, I7 : une ligne à cinq champs se lit comme sa partie portable
            continue
        if champs[2] == COMPLETE:
            return True
        if not exige_complet and demande <= set(s for s in champs[2].split(",") if s):
            return True
    return False


# --- preuve légère d'une branche documentaire (light-gate-doc-branches, D1 à D3 et D6) ------------------------------------------------------------------------

PREFIXES_DOCUMENTAIRES = ("openspec/", "_bmad-output/")
SUSPENSION_NOM = "porte-legere-suspendue"          # la marque du retour arrière (D6) : ci/ du dossier de données ; aucun outil ne l'écrit ni ne la retire
SUITE_LEGERE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]*")   # la règle des noms de suite de tools/ci_local.sh (nom_suite_valide) : [A-Za-z0-9_-]+, jamais un tiret en tête
GARDES_LEGERES = ("identifiants_personnels", "secret_scan")  # toujours dans l'ensemble léger (D2)
LISTE_DU_MAC = "tests/suites_mac.txt"
SOUS_PROCESSUS_DELAI = 300
_LIGNE_SELECTEUR = re.compile(r"select_suites : (\S+)(?: : .*)?")
_LIGNE_RAISON = re.compile(r"select_suites : (\S+)(?: : (.*))?")
DOCUMENTAIRE_IMPOSSIBLE = "calcul impossible"
SELECTION_COMPLETE = "exécution complète requise par la sélection"


def suspension_path():
    """La marque de suspension de la porte légère : ci/porte-legere-suspendue du dossier de données du lab (jamais une variable d'essai)."""
    import lab_paths
    return lab_paths.data_folder() / "ci" / SUSPENSION_NOM


def _suspendue(suspension=None):
    """True quand la marque existe, quel que soit son contenu, ou quand sa présence ne se lit pas (D6). Fermé : une panne suspend."""
    try:
        os.stat(suspension if suspension is not None else suspension_path())
    except FileNotFoundError:
        return False
    except Exception:
        return True
    return True


def raison_suspension(repo, base, suspension=None):
    """`porte légère suspendue` (la marque de la session) ou None : le lecteur unique que les ensembles léger et court appellent. Jamais d'exception : une panne suspend. Le paramètre est pour les tests ;
    aucun chemin ne vient de l'environnement. Aucune marque de nuit ni plafond n'est lu (voie 1, change test-strategy-night-without-freeze)."""
    try:
        return "porte légère suspendue" if _suspendue(suspension) else None
    except Exception:   # fermé
        return "porte légère suspendue"


def chemins_documentaires(chemins):
    """True quand la liste n'est pas vide et que chaque chemin est sous `openspec/` ou `_bmad-output/` (fonction pure, D1) ; `openspec-notes/` ou `_bmad-output2/` ne le sont pas."""
    chemins = list(chemins)
    return bool(chemins) and all(c.startswith(PREFIXES_DOCUMENTAIRES) for c in chemins)


def _plage_valide(base, tip):
    return all(isinstance(x, str) and x and not x.startswith("-") and not any(c.isspace() for c in x) and "..." not in x for x in (base, tip))


def _lancer(arguments, cwd=None):
    """(code, sortie standard) d'un sous-processus à liste d'arguments fixe, entrée fermée ; (127, "") quand il ne peut pas partir. Jamais le shell."""
    env = {k: v for k, v in os.environ.items() if k not in _GIT_REMOVED}
    try:
        r = subprocess.run([str(a) for a in arguments], capture_output=True, text=True, timeout=SOUS_PROCESSUS_DELAI, env=env, cwd=cwd, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return 127, ""
    return r.returncode, r.stdout


def _outil(nom, outils=None):
    return Path(outils) / nom if outils is not None else Path(__file__).resolve().parent / nom


def _suites_du_mac(repo):
    """Les noms de tests/suites_mac.txt du dépôt (« <suite>:<genre> # raison »), ou None quand la liste ne se lit pas."""
    try:
        texte = (Path(repo) / LISTE_DU_MAC).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    noms = set()
    for ligne in texte.splitlines():
        entree = ligne.partition("#")[0].strip()
        if entree:
            noms.add(entree.split(":")[0].strip())
    return noms


def _raisons_du_selecteur(sortie):
    """{suite : raison} des lignes `select_suites : <suite> : <raison>` d'une sortie (raison vide quand la ligne n'en porte pas), ou None quand une ligne n'est pas de cette forme."""
    raisons = {}
    for ligne in sortie.splitlines():
        if not ligne.strip():
            continue
        trouvee = _LIGNE_RAISON.fullmatch(ligne)
        if trouvee is None:
            return None
        raisons.setdefault(trouvee.group(1), trouvee.group(2) or "")
    return raisons


def _suites_du_selecteur(sortie):
    """Les noms des lignes `select_suites : <suite> : <raison>` d'une sortie, ou None quand une ligne n'est pas de cette forme."""
    noms = []
    for ligne in sortie.splitlines():
        if not ligne.strip():
            continue
        trouvee = _LIGNE_SELECTEUR.fullmatch(ligne)
        if trouvee is None:
            return None
        noms.append(trouvee.group(1))
    return noms


PHASE_BASE_OU_E2E = "phase base ou e2e requise"
SUITES_E2E = ("e2e", "e2e_steps")
EnsembleCourt = collections.namedtuple("EnsembleCourt", "conteneur mac reportees", defaults=(None,))   # les suites du conteneur (portable) et celles du Mac, triées ; les gardes sont toujours dans le conteneur ; `reportees` : {suite de l'outillage reportée à la nuit : chemin de la plage qui l'a sélectionnée} (None pour une construction à deux champs)
_LIGNE_SUITES_AVEC_BASE = re.compile(r"^SUITES_PAR_DEFAUT=\(([^)]*)\)", re.MULTILINE)
_LIGNE_SUITES_NPM = re.compile(r"^SUITES_NPM=\((.*)\)[ \t]*$", re.MULTILINE)


def _chemins_de_la_plage(repo, base, tip):
    code, sortie = _lancer(["git", "-C", repo, "diff", "--name-only", "--no-renames", "-z", f"{base}...{tip}"])
    return [c for c in sortie.split("\0") if c] if code == 0 else None


def _ensemble_de_la_selection(repo, base, tip, outils, lecteurs_toujours):
    """`(suites, chemins, None)` ou `(None, None, raison)` : l'union de `select_suites.py --range`, des lecteurs d'openspec/ (toujours, ou seulement quand un chemin de la plage est sous openspec/) et des gardes
    toujours sélectionnées (design D2 de reduire-gestes-auteur-preuve-courte ; l'ensemble léger de light-gate-doc-branches, D2, en est le cas `lecteurs_toujours`)."""
    if not _plage_valide(base, tip):
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    chemins = _chemins_de_la_plage(repo, base, tip)
    if chemins is None:
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    selecteur = _outil("select_suites.py", outils)
    code, sortie_plage = _lancer([sys.executable, "-I", selecteur, "--range", f"{base}...{tip}", "--root", repo])
    if code == 3:
        return None, None, SELECTION_COMPLETE   # train-proof-time-base-e2e-phases, D3 : le code 3 du sélecteur est toujours l'exécution complète, pour tout chemin (jamais une tolérance par phase)
    if code != 0:
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    de_la_plage = _raisons_du_selecteur(sortie_plage)   # {suite : raison} : les raisons servent à la règle de contact de la famille de l'outillage (train-proof-time-tooling-family, D3)
    if de_la_plage is None:
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    if not (lecteurs_toujours or any(c.startswith("openspec/") for c in chemins)):
        return dict(de_la_plage), chemins, None
    code, sortie_lecteurs = _lancer([sys.executable, "-I", selecteur, "--openspec-readers", "--root", repo])
    if code != 0:
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    des_lecteurs = _raisons_du_selecteur(sortie_lecteurs)
    if des_lecteurs is None:
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    return {**des_lecteurs, **de_la_plage}, chemins, None


def _suites_refusees(suites):
    """Vrai quand l'ensemble ne tient pas : vide, un nom hors de la règle de tools/ci_local.sh, ou une garde toujours sélectionnée manquante."""
    return not suites or not all(SUITE_LEGERE.fullmatch(s) for s in suites) or not all(g in suites for g in GARDES_LEGERES)


def ensemble_leger(repo, base, tip, outils=None):
    """`(suites, None)` ou `(None, raison)` : l'union triée de `select_suites.py --range <base>...<tip>` et de `select_suites.py --openspec-readers`, lancés comme sous-processus depuis le dossier d'outils de ce module,
    à la racine `repo` (D2). Le code 3 de la plage : « exécution complète requise par la sélection » ; tout autre code, une ligne illisible, une garde manquante, un nom hors de la règle, un ensemble vide : « calcul impossible » ;
    une suite de tests/suites_mac.txt : « suite du Mac dans la sélection : <suite> ». Depuis reduire-gestes-auteur-preuve-courte (D2), cas particulier de `ensemble_court` : les mêmes appels, sans contrôle des phases du
    conteneur ni lecture du masquage (une plage documentaire n'en touche aucun), et une suite du Mac refusée."""
    suites, _, raison = _ensemble_de_la_selection(repo, base, tip, outils, lecteurs_toujours=True)
    if raison is not None:
        return None, raison
    suites = sorted(suites)
    if _suites_refusees(suites):
        return None, DOCUMENTAIRE_IMPOSSIBLE
    du_mac = _suites_du_mac(repo)
    if du_mac is None:
        return None, DOCUMENTAIRE_IMPOSSIBLE
    for suite in suites:
        if suite in du_mac:
            return None, f"suite du Mac dans la sélection : {suite}"
    return suites, None


def _suites_avec_base(repo, tip):
    """Les suites que la phase base du conteneur lance : la liste par défaut de tools/dbtest.sh au sommet (une seule source, jamais copiée), ou None quand elle ne se lit pas."""
    code, texte = _lancer(["git", "-C", repo, "show", f"{tip}:tools/dbtest.sh"])
    trouvee = _LIGNE_SUITES_AVEC_BASE.search(texte) if code == 0 else None
    if trouvee is None:
        return None
    noms = trouvee.group(1).split()
    return set(noms) if noms and all(SUITE_LEGERE.fullmatch(n) for n in noms) else None


def _suite_d_un_fichier_de_test(repo, tip, chemin):
    """La suite d'un fichier de test de masquage : `tests/<suite>/…` quand ce dossier existe au sommet, la suite npm de mothra/ déclarée par SUITES_NPM de tests/run_all.sh pour un .ts ou .tsx de mothra/ ; sinon None
    (la suite ne se nomme pas : jamais devinée)."""
    morceaux = chemin.split("/")
    if len(morceaux) > 2 and morceaux[0] == "tests":
        code, _ = _lancer(["git", "-C", repo, "cat-file", "-e", f"{tip}:tests/{morceaux[1]}"])
        return morceaux[1] if code == 0 and SUITE_LEGERE.fullmatch(morceaux[1]) else None
    if morceaux[0] == "mothra" and chemin.endswith((".ts", ".tsx")):
        code, texte = _lancer(["git", "-C", repo, "show", f"{tip}:tests/run_all.sh"])
        ligne = _LIGNE_SUITES_NPM.search(texte) if code == 0 else None
        for entree in (ligne.group(1).split() if ligne else []):
            dossier, _, nom = entree.partition(":")
            if dossier == "mothra" and SUITE_LEGERE.fullmatch(nom):
                return nom
    return None


LISTE_PROTEGEE = "tools/finish_protected.txt"          # source : tools/finish_checks.py (LISTE_PROTEGEE), lue ici au sommet seulement


def _motifs_du_sommet(repo, tip, chemin):
    """Les motifs d'une liste de tools/ lue au sommet (un par ligne, `#` commence un commentaire), ou None quand elle ne se lit pas : le format de tools/finish_checks.py (`motifs_proteges`)."""
    code, texte = _lancer(["git", "-C", repo, "show", f"{tip}:{chemin}"])
    if code != 0:
        return None
    return [m for m in (ligne.split("#", 1)[0].strip() for ligne in texte.splitlines()) if m]


def _couvert(chemin, motifs):
    """Un motif qui finit par `/` est un préfixe de chemin ; sinon un joker de type Git (`*` traverse les dossiers) : la règle de tools/finish_checks.py (`couvert`)."""
    return any(chemin.startswith(m) if m.endswith("/") else fnmatch.fnmatchcase(chemin, m) for m in motifs)


def _chemins_nommes(raison, chemins):
    """Les chemins de la plage que la raison du sélecteur nomme (`<chemin> (<motif>) ; …`), dans l'ordre des octets."""
    plage = set(chemins)
    nommes = {segment.split(" (")[0].strip() for segment in raison.split(" ; ")} & plage
    return sorted(nommes, key=lambda c: c.encode("utf-8"))


def _reportees(repo, tip, chemins, suites, raisons, masquees):
    """{suite : chemin} des suites de la famille de l'outillage que la plage ne touche que par une mention (train-proof-time-tooling-family, D3), ou None quand une des trois listes ne se lit pas.
    Une suite reste : une garde toujours sélectionnée, une suite du masquage, une suite que le sélecteur ne nomme pas par un chemin de la plage, une suite dont les lectures ne se déterminent pas, une suite dont la plage touche
    le dossier de tests de n'importe quelle suite de la famille (scénario « Tooling touched »), un fichier lu ou un chemin d'une des deux listes de l'outillage."""
    import famille_outillage   # à la demande : les aides qui copient ce module sans lui n'ont pas la porte courte (calcul impossible), mais gardent le reste
    famille, _ = famille_outillage.famille(repo, tip)
    protegees = _motifs_du_sommet(repo, tip, LISTE_PROTEGEE)
    if famille is None or protegees is None:
        return None
    reportees = {}
    for suite in suites:
        if suite not in famille or suite in GARDES_LEGERES or suite in masquees:
            continue
        nommes = _chemins_nommes(raisons.get(suite, ""), chemins)
        if not nommes:
            continue
        lues, _ = famille_outillage.lectures(repo, tip, suite)
        if lues is None:
            continue
        if any(any(c.startswith(f"tests/{f}/") for f in famille) or c in lues or _couvert(c, protegees) for c in chemins):
            continue
        reportees[suite] = nommes[0]
    return reportees


def _ensemble_brut(repo, base, tip, outils=None):
    """Pas partagé de `ensemble_court` et de `ensemble_suite` (train-proof-time-base-e2e-phases, D1, jamais une copie) : `((suites triées, chemins, suites du Mac, suites avec base, chemins de masquage, {suite : raison du sélecteur},
    suites du masquage), None)` ou `(None, raison)`, avant tout contrôle des phases base et e2e. Les deux derniers champs servent à la règle de contact de la famille de l'outillage (`_reportees`, train-proof-time-tooling-family, D3).
    Peut lever : l'appelant ferme."""
    # Le contrôle du chemin de masquage passe avant le sélecteur (décision d'Ulysse sur l'ordre) : une plage de masquage que le sélecteur ne sait pas mapper (une migration) garde la raison « chemin de masquage ».
    masques, tests, raison = _masquage_et_tests(repo, base, tip, outils, exiger_tests=True)
    if raison is not None:
        return None, raison
    raisons, chemins, raison = _ensemble_de_la_selection(repo, base, tip, outils, lecteurs_toujours=False)
    if raison == SELECTION_COMPLETE and masques:
        return None, "chemin de masquage"
    if raison is not None:
        return None, raison
    masquees = set()   # les suites du masquage ne sont jamais reportées
    touche = bool(masques)
    for chemin in tests:   # l'ensemble de masquage du sommet, que la plage touche un chemin de masquage ou non (DN1 : une suite de masquage n'est jamais reportée)
        suite = _suite_d_un_fichier_de_test(repo, tip, chemin)
        if suite is None and touche:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        if suite is None:
            continue   # aucun chemin touché : un fichier dont la suite ne se nomme pas ne vise aucune suite
        if touche:
            raisons.setdefault(suite, "")   # un chemin de masquage touché : toute suite de l'ensemble est sélectionnée
        masquees.add(suite)
    suites = sorted(raisons)
    if _suites_refusees(suites):
        return None, DOCUMENTAIRE_IMPOSSIBLE
    du_mac = _suites_du_mac(repo)
    avec_base = _suites_avec_base(repo, tip)
    if du_mac is None or avec_base is None:
        return None, DOCUMENTAIRE_IMPOSSIBLE
    return (suites, chemins, du_mac, avec_base, list(masques or []), raisons, masquees), None


def ensemble_court(repo, base, tip, outils=None):
    """`(EnsembleCourt(conteneur, mac), None)` ou `(None, raison)` ; jamais d'exception (design D2 de reduire-gestes-auteur-preuve-courte). L'ensemble court est l'union de : `select_suites.py --range` (le code 3 : « exécution
    complète requise par la sélection ») ; des lecteurs d'openspec/ quand un chemin de la plage est sous openspec/ ; des gardes toujours sélectionnées ; des suites de chaque fichier de test de l'ensemble de masquage quand
    `finish_checks.py masking-range` liste un chemin de masquage (le champ `tests` de sa sortie JSON : l'union des trois lectures de la liste ; un fichier dont la suite ne se nomme pas : « calcul impossible »). Phase portable seulement :
    une suite lancée par la phase base du conteneur (la liste par défaut de tools/dbtest.sh moins les suites du Mac), une suite ou un chemin de bout en bout : « phase base ou e2e requise ». Les suites de tests/suites_mac.txt vont dans `mac`."""
    try:
        if _plage_valide(base, tip) and _chemins_de_la_plage(repo, base, tip) is not None:   # une plage qui ne se lit pas reste « calcul impossible » (plus bas)
            suspendue = raison_suspension(repo, base)   # la marque de la session
            if suspendue is not None:
                return None, suspendue
        brut, raison = _ensemble_brut(repo, base, tip, outils)
        if raison is not None:
            return None, raison
        suites, chemins, du_mac, avec_base, _, raisons, masquees = brut
        if any(c.startswith("tests/e2e/") for c in chemins) or any(s in SUITES_E2E for s in suites) or any(s in avec_base - du_mac for s in suites):
            return None, PHASE_BASE_OU_E2E
        reportees = _reportees(repo, tip, chemins, suites, raisons, masquees)
        if reportees is None:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        suites = [s for s in suites if s not in reportees]
        return EnsembleCourt([s for s in suites if s not in du_mac], [s for s in suites if s in du_mac], reportees), None
    except Exception:   # fermé
        return None, DOCUMENTAIRE_IMPOSSIBLE


def preuve_courte(repo, base, tip, arbre, outils=None, index=None):
    """L'ensemble court quand la preuve courte de `arbre` tient (design D1), sinon None : `arbre` est celui du sommet, la plage a un ensemble court, UNE ligne de ci/preuves-index du dossier de données (`index` pour les tests ;
    jamais le fichier de CI_LOCAL_PREUVES_INDEX) porte l'arbre et couvre les suites du conteneur, et, quand l'ensemble nomme des suites du Mac, l'empreinte de branche (ciblée) de l'arbre les couvre."""
    try:
        if not isinstance(arbre, str) or not HEX40.fullmatch(arbre) or not _plage_valide(base, tip):
            return None
        code, sortie = _lancer(["git", "-C", repo, "rev-parse", "--verify", "-q", f"{tip}^{{tree}}"])
        if code != 0 or arbre != sortie.strip():
            return None
        court, _ = ensemble_court(repo, base, tip, outils=outils)
        if court is None:
            return None
        fichier_index = preuves_index_donnees_path() if index is None else index
        if not index_proven(arbre, court.conteneur, fichier_index):
            return None
        if court.mac:
            ciblee = branch_fingerprint_of(repo)
            if ciblee is None or ciblee[0] != arbre or not set(court.mac) <= set(ciblee[1]):
                return None
        return court
    except Exception:   # fermé
        return None


# --- l'ensemble de la porte suite (train-proof-time-base-e2e-phases, D1 à D3, D5, D8 ; interfaces I5 et I7) ----------------------------------------------------------------------

EnsembleSuite = collections.namedtuple("EnsembleSuite", "conteneur mac reportees base e2e")   # base : tuple trié de suites, ou la chaîne « toutes » ; e2e : bool
LISTE_E2E = "tools/finish_e2e_paths.txt"      # source unique des chemins d'interface (lue comme le contrôle 16 de tools/finish_checks.py la lit)
CHEMINS_BASE_ENTIERE = ("docker-compose.yml", "tools/dbtest.sh")   # image ou source de la base : la porte complète, quel que soit le code du sélecteur (D2)
IMAGE_OU_SOURCE_DE_LA_BASE = "image ou source de la base"
TOUTES = "toutes"
DEPENDANCES = "dépendances"
APRES_PEP723 = "# /// script"


def _chemin_de_dependance(chemin):
    """Vrai pour un chemin que `tools/ci_local.sh cle` hache ou que le cadrage garde complet (D3) : image, verrous, versions de Node, `package.json` de mothra/, pyproject.toml, uv.lock, composants épinglés."""
    nom = chemin.rsplit("/", 1)[-1]
    if chemin in ("ci/Dockerfile", "pyproject.toml", "uv.lock", "mothra/package-lock.json", "mothra/.node-version", "docs/pmzilla/composants.yaml"):
        return True
    if chemin.startswith("tools/") and chemin.endswith(".py.lock"):
        return True
    return chemin.startswith("mothra/") and nom == "package.json"


def _a_un_bloc_script(repo, tip, chemin):
    """Vrai quand le fichier Python du sommet porte un bloc `# /// script` (PEP 723) : il entre dans la clé de l'image. Illisible : faux (le fichier est alors supprimé ou binaire)."""
    if not chemin.endswith(".py"):
        return False
    code, texte = _lancer(["git", "-C", repo, "show", f"{tip}:{chemin}"])
    return code == 0 and any(ligne.rstrip() == APRES_PEP723 for ligne in texte.splitlines())


def _specs_e2e(repo, base, tip):
    """Les chemins de tools/finish_e2e_paths.txt : l'union des lectures à origin/main, à main local, à la base de la plage et au sommet (comme le contrôle 16). None quand aucune lecture ne donne d'entrée."""
    entrees = []
    lue = False
    for rev in ("origin/main", "main", base, tip):
        code, texte = _lancer(["git", "-C", repo, "show", f"{rev}:{LISTE_E2E}"])
        if code != 0:
            continue
        lue = True
        for ligne in texte.splitlines():
            ligne = ligne.split("#", 1)[0].strip()
            if ligne and ligne not in entrees:
                entrees.append(ligne)
    if not lue or not entrees or any(e.startswith((":", "-")) for e in entrees):
        return None
    return entrees


def ensemble_suite(repo, base, tip, outils=None, **lecteurs):
    """`(EnsembleSuite(conteneur, mac, reportees, base, e2e), None)` ou `(None, raison)` ; jamais d'exception (D1 à D3, I5). Les suites du conteneur, du Mac et reportées sont celles d'`ensemble_court` (même pas partagé) ;
    la suite sélectionnée que la phase base lance passe du conteneur à `base` ; `docker-compose.yml` et `tools/dbtest.sh` donnent la porte complète « image ou source de la base » (après le masquage, avant le sélecteur) ; e2e : un chemin de la liste,
    tests/e2e/ ou la suite e2e ou e2e_steps. Raisons de la porte complète : la suspension de C1 (`raison_suspension`, si elle existe dans ce module ; `lecteurs` lui est passé par mots-clés), `dépendances`,
    `chemin de masquage`, celles d'`ensemble_court`, `aucune phase base ni e2e requise` et `calcul impossible`."""
    try:
        if not _plage_valide(base, tip):
            return None, DOCUMENTAIRE_IMPOSSIBLE
        chemins = _chemins_de_la_plage(repo, base, tip)
        if chemins is None:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        suspendue = raison_suspension(repo, base, **lecteurs)   # I4 de C1 : lue d'abord ; `lecteurs` = ses paramètres par mots-clés (les essais)
        if suspendue is not None:
            return None, suspendue
        masques_d_abord, _, raison = _masquage_et_tests(repo, base, tip, outils)   # D2 : le chemin de masquage d'abord, puis les dépendances
        if raison is not None:
            return None, raison
        if masques_d_abord:
            return None, "chemin de masquage"
        if any(c in CHEMINS_BASE_ENTIERE for c in chemins):   # D2 : après le masquage, avant le sélecteur et les dépendances
            return None, IMAGE_OU_SOURCE_DE_LA_BASE
        if any(_chemin_de_dependance(c) or _a_un_bloc_script(repo, tip, c) for c in chemins):
            return None, DEPENDANCES
        specs = _specs_e2e(repo, base, tip)
        if specs is None:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        code, sortie = _lancer(["git", "-C", repo, "diff", "--name-only", "--no-renames", "-z", f"{base}...{tip}", "--", *specs])
        if code != 0:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        chemins_e2e = [c for c in sortie.split("\0") if c]
        brut, raison = _ensemble_brut(repo, base, tip, outils)
        if raison is not None:
            return None, raison
        suites, chemins, du_mac, avec_base, masques, raisons, masquees = brut
        if len(masques) > 0:
            return None, "chemin de masquage"
        reportees = _reportees(repo, tip, chemins, suites, raisons, masquees)   # la règle de contact de C1 (famille de l'outillage), la même que celle d'`ensemble_court`
        if reportees is None:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        suites = [s for s in suites if s not in reportees]
        e2e = bool(chemins_e2e) or any(c.startswith("tests/e2e/") for c in chemins) or any(s in SUITES_E2E for s in suites)
        entiere = any(c.startswith("db/migrations/") for c in chemins)   # déjà refusé par le masquage : garde de défense
        base_suites = TOUTES if entiere else tuple(s for s in suites if s in avec_base - du_mac)
        if entiere:
            e2e = True
        if not base_suites and not e2e:
            return None, "aucune phase base ni e2e requise"
        dans_base = set() if entiere else set(base_suites)
        return EnsembleSuite([s for s in suites if s not in du_mac and s not in dans_base], [s for s in suites if s in du_mac], reportees, base_suites, e2e), None
    except Exception:   # fermé
        return None, DOCUMENTAIRE_IMPOSSIBLE


def index_proven_suite(arbre, ensemble, fichier=None):
    """True quand UNE ligne de ci/preuves-index porte l'arbre, couvre le conteneur (ou est `complet`), a `base:toutes` ou une base qui couvre celle de l'ensemble, et `e2e:oui` quand l'ensemble demande le bout en bout (I7).
    Une ligne de trois champs ne couvre qu'un ensemble sans base ni e2e ; les lignes ne s'additionnent pas. Jamais d'exception."""
    try:
        texte = (fichier or preuves_index_path()).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    demande = set(ensemble.conteneur)
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) not in (3, 5) or champs[0] != arbre:
            continue
        if champs[2] == COMPLETE:
            return True
        if not demande <= set(s for s in champs[2].split(",") if s):
            continue
        if len(champs) == 3:
            if ensemble.base == () and not ensemble.e2e:
                return True
            continue
        base_ligne, e2e_ligne = champs[3], champs[4]
        if not base_ligne.startswith("base:") or e2e_ligne not in ("e2e:oui", "e2e:non"):
            continue
        if ensemble.e2e and e2e_ligne != "e2e:oui":
            continue
        valeur = base_ligne[len("base:"):]
        if valeur == TOUTES:
            return True
        if ensemble.base == TOUTES:
            continue
        deja = set() if valeur == "aucune" else set(s for s in valeur.split(",") if s)
        if set(ensemble.base) <= deja:
            return True
    return False


def preuve_suite(repo, base, tip, arbre, outils=None, index=None):
    """L'ensemble de la porte suite quand sa preuve tient pour `arbre` (D8), sinon None : l'arbre est celui du sommet, la plage a un ensemble, UNE ligne de ci/preuves-index du dossier de données le couvre (I7) et,
    quand l'ensemble nomme des suites du Mac, l'empreinte de branche (ciblée) de l'arbre les couvre."""
    try:
        if not isinstance(arbre, str) or not HEX40.fullmatch(arbre) or not _plage_valide(base, tip):
            return None
        code, sortie = _lancer(["git", "-C", repo, "rev-parse", "--verify", "-q", f"{tip}^{{tree}}"])
        if code != 0 or arbre != sortie.strip():
            return None
        ensemble, _ = ensemble_suite(repo, base, tip, outils=outils)
        if ensemble is None:
            return None
        fichier_index = preuves_index_donnees_path() if index is None else index
        if not index_proven_suite(arbre, ensemble, fichier_index):
            return None
        if ensemble.mac:
            ciblee = branch_fingerprint_of(repo)
            if ciblee is None or ciblee[0] != arbre or not set(ensemble.mac) <= set(ciblee[1]):
                return None
        return ensemble
    except Exception:   # fermé
        return None


def _masquage_et_tests(repo, base, tip, outils=None, exiger_tests=False):
    """(chemins de masquage, fichiers de test de l'ensemble de masquage, None) ou (None, None, raison) : `finish_checks.py masking-range` en SOUS-PROCESSUS, jamais importé ; code 0 avec une liste vide est le seul passage sans chemin.
    Avec `exiger_tests` (la preuve courte, D2), le champ `tests` de la sortie JSON est exigé (liste de textes), chemins listés ou non (DN5) ; la porte légère ne le lit pas."""
    option = ["--tests"] if exiger_tests else []
    code, sortie = _lancer([sys.executable, "-I", _outil("finish_checks.py", outils), "masking-range", f"{base}...{tip}", "--repo", repo, "--json", *option])
    if code not in (0, 1):
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    try:
        lue = json.loads(sortie)
    except ValueError:
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    chemins = lue.get("paths") if isinstance(lue, dict) and lue.get("format") == 1 else None
    if not isinstance(chemins, list) or not all(isinstance(c, str) for c in chemins) or (code == 1 and not chemins):
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    tests = lue.get("tests")
    if exiger_tests and (not isinstance(tests, list) or not all(isinstance(t, str) for t in tests)):
        return None, None, DOCUMENTAIRE_IMPOSSIBLE
    return chemins, tests or [], None


def _chemins_de_masquage(repo, base, tip, outils=None):
    """(liste, None) des chemins de masquage de la plage, ou (None, raison)."""
    chemins, _, raison = _masquage_et_tests(repo, base, tip, outils)
    return (chemins, None) if raison is None else (None, raison)


def documentaire(repo, base, tip, outils=None, suspension=None):
    """`(suites, None)` quand la plage `<base>...<tip>` est documentaire (D1), sinon `(None, raison)` ; jamais d'exception. Les conditions : la marque de suspension absente, une différence non vide, chaque chemin sous
    `openspec/` ou `_bmad-output/`, aucun chemin de masquage (sous-processus), l'ensemble léger calculable (D2). `outils` et `suspension` : pour les tests."""
    try:
        if _suspendue(suspension):
            return None, "porte légère suspendue"
        if not _plage_valide(base, tip):
            return None, DOCUMENTAIRE_IMPOSSIBLE
        code, sortie = _lancer(["git", "-C", repo, "diff", "--name-only", "--no-renames", "-z", f"{base}...{tip}"])
        if code != 0:
            return None, DOCUMENTAIRE_IMPOSSIBLE
        chemins = [c for c in sortie.split("\0") if c]
        if not chemins:
            return None, "aucun chemin changé"
        if not chemins_documentaires(chemins):
            hors = next(c for c in chemins if not c.startswith(PREFIXES_DOCUMENTAIRES))
            return None, f"chemin hors de openspec/ et _bmad-output/ : {hors}"
        masques, raison = _chemins_de_masquage(repo, base, tip, outils)
        if raison is not None:
            return None, raison
        if masques:
            return None, f"chemin de masquage : {masques[0]}"
        return ensemble_leger(repo, base, tip, outils)
    except Exception:   # fermé : toute panne est « non documentaire », jamais une preuve
        return None, DOCUMENTAIRE_IMPOSSIBLE


def preuve_legere(repo, base, tip, arbre, outils=None, suspension=None, index=None):
    """Les suites de l'ensemble léger quand la preuve légère de `arbre` tient (D3), sinon None : `arbre` est celui du sommet, la plage est documentaire et UNE ligne de ci/preuves-index du dossier de données
    (`index` pour les tests ; jamais le fichier de CI_LOCAL_PREUVES_INDEX) porte l'arbre et couvre tout l'ensemble."""
    try:
        if not isinstance(arbre, str) or not HEX40.fullmatch(arbre) or not _plage_valide(base, tip):
            return None
        code, sortie = _lancer(["git", "-C", repo, "rev-parse", "--verify", "-q", f"{tip}^{{tree}}"])
        if code != 0 or sortie.strip() != arbre:
            return None
        suites, _ = documentaire(repo, base, tip, outils=outils, suspension=suspension)
        if suites is None:
            return None
        return suites if index_proven(arbre, suites, index if index is not None else preuves_index_donnees_path()) else None
    except Exception:   # fermé
        return None



# --- la passe Mac à l'inscription, la reprise de la preuve par le train (workflow-pruning, design U-D1, U-D3, U-D6 ; R-20261204-05, -06) -----------------------------------------------------------
MARQUE_MAC_NOM = "passe-mac-inscription-requise"   # la marque du retour arrière (U-D6) : ci/ du dossier de données ; aucun outil ne l'écrit ni ne la retire, aucune variable d'essai ne la nomme
EMPREINTE_RUNNER = re.compile(r"[0-9a-f]{64}")


def marque_mac_path():
    """La marque de retour de la passe Mac à l'inscription : ci/passe-mac-inscription-requise du dossier de données du lab (jamais une variable d'essai)."""
    import lab_paths
    return lab_paths.data_folder() / "ci" / MARQUE_MAC_NOM


def _marque_presente(marque=None):
    """True quand la marque existe, quel que soit son contenu, ou quand sa présence ne se lit pas (fermé : une panne vaut la marque)."""
    try:
        os.stat(marque if marque is not None else marque_mac_path())
    except FileNotFoundError:
        return False
    except Exception:
        return True   # fermé : une panne de lecture vaut la marque
    return True


def preuve_reutilisable(arbre, worktree, cle, runner, preuves=None, mac=None):
    """La reprise de la preuve d'inscription par le train (U-D1) : « conteneur » (ci/preuves du dossier de données porte, pour l'arbre, UNE ligne de quatre champs avec exactement portable,base,e2e, la clé d'image et l'empreinte
    du runner donnés), « conteneur,mac » (et pmzilla-run-mac-ok du dossier Git commun porte aussi l'arbre), ou « aucune <raison> ». PreuveImpossible quand le calcul ne peut pas aboutir : une ligne mal formée du fichier (ni trois ni
    quatre champs), un argument mal formé, Git en échec pour le fichier du Mac. Une ligne de trois champs, une autre clé, un autre runner, d'autres phases ne sont jamais reprises. Le Mac seul, sans ligne du conteneur qui convienne,
    n'est pas une reprise. Un fichier absent ou sans ligne de l'arbre : « aucune ». Lecture seule. Seule fonction de la décision : aucune seconde copie de la règle dans l'ancien train retiré."""
    if not isinstance(arbre, str) or not HEX40.fullmatch(arbre) or not isinstance(cle, str) or not cle or any(c.isspace() for c in cle) \
            or not isinstance(runner, str) or not EMPREINTE_RUNNER.fullmatch(runner):
        raise PreuveImpossible("arguments")
    try:
        texte = (preuves or preuves_path()).read_text(encoding="utf-8")
    except FileNotFoundError:
        return "aucune ligne de preuve de l'arbre"
    except (OSError, UnicodeDecodeError):
        raise PreuveImpossible("fichier des preuves illisible")
    ligne_de_l_arbre = None
    for ligne in texte.splitlines():
        if not ligne.strip():
            continue
        champs = ligne.split("\t")
        if len(champs) not in (3, 4) or not HEX40.fullmatch(champs[0]):
            raise PreuveImpossible("ligne mal formée")
        if champs[0] == arbre:
            ligne_de_l_arbre = champs
    if ligne_de_l_arbre is None:
        return "aucune ligne de preuve de l'arbre"
    if len(ligne_de_l_arbre) != 4:
        return "aucune ligne de quatre champs pour l'arbre"
    if tuple(p for p in ligne_de_l_arbre[2].split(",") if p) != PHASES:
        return "aucune ligne avec les trois phases"
    if ligne_de_l_arbre[1] != cle:
        return "aucune ligne de la clé d'image de main"
    if ligne_de_l_arbre[3] != runner:
        return "aucune ligne de l'empreinte du runner de main"
    return "conteneur,mac" if mac_proven(arbre, worktree, mac) else "conteneur"


def _main_reutilisable(argv):
    """`<arbre> --reutilisable --cle <clé> --runner <empreinte> [--worktree <chemin>]` : « conteneur » ou « conteneur,mac » (code 0), « aucune <raison> » (code 1), usage ou calcul impossible (code 2, rien sur la sortie standard)."""
    usage = "preuve_arbre : usage : preuve_arbre.py <arbre> --reutilisable --cle <clé> --runner <empreinte> [--worktree <chemin>]"
    reste = [a for a in argv if a != "--reutilisable"]
    options, positionnels = {}, []
    while reste:
        if reste[0] in ("--cle", "--runner", "--worktree"):
            if len(reste) < 2 or reste[0] in options:
                print(usage, file=sys.stderr)
                return 2
            options[reste[0]] = reste[1]
            reste = reste[2:]
        else:
            positionnels.append(reste[0])
            reste = reste[1:]
    if len(positionnels) != 1 or "--cle" not in options or "--runner" not in options:
        print(usage, file=sys.stderr)
        return 2
    try:
        mot = preuve_reutilisable(positionnels[0], options.get("--worktree"), options["--cle"], options["--runner"])
    except PreuveImpossible as e:
        print(f"preuve_arbre : calcul impossible ({e})", file=sys.stderr)
        return 2
    except Exception:   # fermé
        print("preuve_arbre : calcul impossible", file=sys.stderr)
        return 2
    print(mot)
    return 1 if mot.startswith("aucune") else 0


def _main_legere(argv):
    """`--legere <base>...<sommet> [--arbre <arbre>] [--repo <dossier>]` (D3) : 0 et `legere : <suites>` (ou `legere` avec --arbre), 1 et `complete requise : <raison>` (ou `aucune`), 2 pour l'usage ou une panne."""
    usage = "preuve_arbre : usage : preuve_arbre.py --legere <base>...<sommet> [--arbre <arbre>] [--repo <dossier>]"
    arguments = list(argv)
    if not arguments or arguments[0] != "--legere" or len(arguments) < 2:
        print(usage, file=sys.stderr)
        return 2
    plage, reste = arguments[1], arguments[2:]
    options = {}
    while reste:
        if reste[0] not in ("--arbre", "--repo") or len(reste) < 2 or reste[0] in options:
            print(usage, file=sys.stderr)
            return 2
        options[reste[0]] = reste[1]
        reste = reste[2:]
    base, trois, tip = plage.partition("...")
    arbre = options.get("--arbre")
    if not trois or not _plage_valide(base, tip) or (arbre is not None and not HEX40.fullmatch(arbre)):
        print(usage, file=sys.stderr)
        return 2
    repo = options.get("--repo") or os.getcwd()
    try:
        if arbre is not None:
            if preuve_legere(repo, base, tip, arbre) is None:
                print("aucune")
                return 1
            print("legere")
            return 0
        suites, raison = documentaire(repo, base, tip)
    except Exception:   # fermé
        print("preuve_arbre : calcul impossible", file=sys.stderr)
        return 2
    if suites is None:
        print(f"complete requise : {raison}")
        return 1
    print("legere : " + " ".join(suites))
    return 0


def _main_courte(argv):
    """`--courte <base>...<sommet> [--arbre <arbre>] [--repo <dossier>]` (reduire-gestes-auteur-preuve-courte, D1, D2) : 0 et `courte : <suites du conteneur> · mac <suites|aucune>` (ou `courte` avec --arbre), 1 et
    `complete requise : <raison>` (ou `aucune`), 2 pour l'usage ou une panne."""
    usage = "preuve_arbre : usage : preuve_arbre.py --courte <base>...<sommet> [--arbre <arbre>] [--repo <dossier>]"
    arguments = list(argv)
    if not arguments or arguments[0] != "--courte" or len(arguments) < 2:
        print(usage, file=sys.stderr)
        return 2
    plage, reste = arguments[1], arguments[2:]
    options = {}
    while reste:
        if reste[0] not in ("--arbre", "--repo") or len(reste) < 2 or reste[0] in options:
            print(usage, file=sys.stderr)
            return 2
        options[reste[0]] = reste[1]
        reste = reste[2:]
    base, trois, tip = plage.partition("...")
    arbre = options.get("--arbre")
    if not trois or not _plage_valide(base, tip) or (arbre is not None and not HEX40.fullmatch(arbre)):
        print(usage, file=sys.stderr)
        return 2
    repo = options.get("--repo") or os.getcwd()
    try:
        if arbre is not None:
            if preuve_courte(repo, base, tip, arbre) is None:
                print("aucune")
                return 1
            print("courte")
            return 0
        court, raison = ensemble_court(repo, base, tip)
    except Exception:   # fermé
        print("preuve_arbre : calcul impossible", file=sys.stderr)
        return 2
    if court is None:
        if raison == DOCUMENTAIRE_IMPOSSIBLE:
            print("preuve_arbre : calcul impossible", file=sys.stderr)
            return 2
        print(f"complete requise : {raison}")
        return 1
    print("courte : " + " ".join(court.conteneur) + " · mac " + (" ".join(court.mac) if court.mac else "aucune"))
    if court.reportees:   # train-proof-time-tooling-family (I2) : les suites de l'outillage reportées à la nuit, que lit l'ancien train retiré
        print("reportees : " + ",".join(f"{suite}={chemin}" for suite, chemin in sorted(court.reportees.items())))
    return 0


def _main_suite(argv):
    """`--suite <base>...<sommet> [--arbre <arbre>] [--repo <dossier>]` (D8, I5) : 0 et `suite : <suites|aucune> · base <…> · e2e <oui|non> · mac <…>` (ou `suite` avec --arbre), 1 et `complete requise : <raison>`
    (ou `aucune`), 2 pour l'usage ou une panne."""
    usage = "preuve_arbre : usage : preuve_arbre.py --suite <base>...<sommet> [--arbre <arbre>] [--repo <dossier>]"
    arguments = list(argv)
    if not arguments or arguments[0] != "--suite" or len(arguments) < 2:
        print(usage, file=sys.stderr)
        return 2
    plage, reste = arguments[1], arguments[2:]
    options = {}
    while reste:
        if reste[0] not in ("--arbre", "--repo") or len(reste) < 2 or reste[0] in options:
            print(usage, file=sys.stderr)
            return 2
        options[reste[0]] = reste[1]
        reste = reste[2:]
    base, trois, tip = plage.partition("...")
    arbre = options.get("--arbre")
    if not trois or not _plage_valide(base, tip) or (arbre is not None and not HEX40.fullmatch(arbre)):
        print(usage, file=sys.stderr)
        return 2
    repo = options.get("--repo") or os.getcwd()
    try:
        if arbre is not None:
            if preuve_suite(repo, base, tip, arbre) is None:
                print("aucune")
                return 1
            print("suite")
            return 0
        ensemble, raison = ensemble_suite(repo, base, tip)
    except Exception:   # fermé
        print("preuve_arbre : calcul impossible", file=sys.stderr)
        return 2
    if ensemble is None:
        if raison == DOCUMENTAIRE_IMPOSSIBLE:
            print("preuve_arbre : calcul impossible", file=sys.stderr)
            return 2
        print(f"complete requise : {raison}")
        return 1
    base_texte = TOUTES if ensemble.base == TOUTES else (" ".join(ensemble.base) or "aucune")
    print("suite : " + (" ".join(ensemble.conteneur) or "aucune") + " · base " + base_texte + " · e2e " + ("oui" if ensemble.e2e else "non")
          + " · mac " + (" ".join(ensemble.mac) if ensemble.mac else "aucune"))
    if ensemble.reportees:
        print("reportees : " + ",".join(f"{suite}={chemin}" for suite, chemin in sorted(ensemble.reportees.items())))
    return 0


def _main_index(argv):
    """`--index <arbre> [--suites a,b]` : « conteneur-index » et le code 0, ou « aucune » et le code 1 ; usage ou arbre mal formé : code 2."""
    usage = "preuve_arbre : usage : preuve_arbre.py --index <arbre> [--suites a,b]"
    if len(argv) not in (2, 4) or argv[0] != "--index" or not HEX40.fullmatch(argv[1]):
        print(usage, file=sys.stderr)
        return 2
    suites = ()
    if len(argv) == 4:
        if argv[2] != "--suites":
            print(usage, file=sys.stderr)
            return 2
        suites = tuple(s for s in argv[3].split(",") if s)
        if not all(SUITE_NAME.fullmatch(s) for s in suites):
            print(usage, file=sys.stderr)
            return 2
    try:
        trouvee = index_proven(argv[1], suites)
    except Exception:   # fermé : toute panne est un calcul impossible, jamais une preuve
        print("preuve_arbre : calcul impossible", file=sys.stderr)
        return 2
    if not trouvee:
        print("aucune")
        return 1
    print("conteneur-index")
    return 0


ENTETE_TRAIN = "# pmzilla-preuves-train format 1"
PORTES_TRAIN = ("legere", "courte", "suite", "complete")
HORODATAGE_TRAIN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
CONSERVATION_TRAIN_JOURS = 365


def preuves_train_path():
    """ci/preuves-train du dossier de données du lab (même source que ci/preuves : tools/lab_paths) ; l'écrivain et le lecteur passent tous deux par ici (I6)."""
    import lab_paths
    return lab_paths.data_folder() / "ci" / "preuves-train"


def _ligne_train(ligne):
    """(arbre, porte, horodatage) d'une ligne bien formée de la note du train, sinon None."""
    champs = ligne.split("\t")
    if len(champs) != 3 or not HEX40.fullmatch(champs[0]) or champs[1] not in PORTES_TRAIN or not HORODATAGE_TRAIN.fullmatch(champs[2]):
        return None
    return champs


def preuve_du_train(arbre, fichier=None):
    """True quand une ligne bien formée de ci/preuves-train porte cet arbre ; fichier absent, illisible ou sans ligne de l'arbre : faux (fermé). Une ligne d'index ne compte jamais."""
    if not isinstance(arbre, str) or not HEX40.fullmatch(arbre):
        return False
    try:
        texte = (fichier or preuves_train_path()).read_text(encoding="utf-8")
    except Exception:   # fermé
        return False
    for ligne in texte.splitlines():
        champs = _ligne_train(ligne)
        if champs is not None and champs[0] == arbre:
            return True
    return False


def ecrire_train(arbre, porte, fichier=None, maintenant=None):
    """Ajoute la ligne `<arbre><tab><porte><tab><UTC>` à ci/preuves-train (entête posé au besoin, fichier 0600, lignes de plus d'un an retirées) ; lève OSError ou ValueError quand elle ne s'écrit pas, sans rien laisser de créé."""
    import datetime
    import tempfile
    if not isinstance(arbre, str) or not HEX40.fullmatch(arbre) or porte not in PORTES_TRAIN:
        raise ValueError("arbre ou porte")
    cible = Path(fichier) if fichier else preuves_train_path()
    maintenant = maintenant or datetime.datetime.now(datetime.timezone.utc)
    limite = maintenant - datetime.timedelta(days=CONSERVATION_TRAIN_JOURS)
    gardees = []
    try:
        ancien = cible.read_text(encoding="utf-8")
    except FileNotFoundError:
        ancien = ""
    for ligne in ancien.splitlines():
        champs = _ligne_train(ligne)
        if champs is None:
            continue   # l'entête et toute ligne mal formée ne sont pas reprises
        date = datetime.datetime.strptime(champs[2], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        if date >= limite:
            gardees.append(ligne)
    gardees.append(f"{arbre}\t{porte}\t{maintenant.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    cible.parent.mkdir(parents=True, exist_ok=True)
    descripteur, temporaire = tempfile.mkstemp(prefix=".preuves-train.", dir=str(cible.parent))   # mkstemp : mode 0600
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8") as sortie:
            sortie.write(ENTETE_TRAIN + "\n" + "\n".join(gardees) + "\n")
        os.replace(temporaire, cible)
    except BaseException:
        try:
            os.unlink(temporaire)
        except OSError:
            pass
        raise


def _main_train(argv):
    """`--ecrire-train <arbre> <porte>` (code 0, rien sur la sortie standard ; 1 écriture impossible ; 2 usage) ou `--lire-train <arbre>` (`train` code 0, `aucune` code 1, 2 usage)."""
    usage = "preuve_arbre : usage : preuve_arbre.py --ecrire-train <arbre> <porte> | --lire-train <arbre>"
    if len(argv) == 3 and argv[0] == "--ecrire-train" and HEX40.fullmatch(argv[1]) and argv[2] in PORTES_TRAIN:
        try:
            ecrire_train(argv[1], argv[2])
        except Exception:   # fermé
            print("preuve_arbre : écriture de la preuve du train impossible", file=sys.stderr)
            return 1
        return 0
    if len(argv) == 2 and argv[0] == "--lire-train" and HEX40.fullmatch(argv[1]):
        if preuve_du_train(argv[1]):
            print("train")
            return 0
        print("aucune")
        return 1
    print(usage, file=sys.stderr)
    return 2


USAGE = "preuve_arbre : usage : preuve_arbre.py <arbre> [--worktree <chemin>] [--base <commit>] [--index-complet]"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    worktree = None
    if argv in (["--help"], ["-h"]):
        print("usage : preuve_arbre.py <arbre> [--worktree <chemin>] [--index-complet] | --index <arbre> [--suites a,b]")
        return 0
    if argv[:1] in (["--ecrire-train"], ["--lire-train"]):
        return _main_train(argv)
    if "--legere" in argv:
        return _main_legere(argv)
    if "--courte" in argv:
        return _main_courte(argv)
    if "--suite" in argv:
        return _main_suite(argv)
    if "--reutilisable" in argv:
        return _main_reutilisable(argv)
    if "--index" in argv or "--suites" in argv:
        return _main_index(argv)
    base = None
    if "--base" in argv:   # workflow-pruning, U-D3 : la base de l'appelant (main local) ; sans elle, jamais « conteneur-seul » (la forme du crochet pre-push)
        i = argv.index("--base")
        if i + 1 >= len(argv) or not _plage_valide(argv[i + 1], "x"):
            print(USAGE, file=sys.stderr)
            return 2
        base = argv[i + 1]
        del argv[i:i + 2]
    avec_index_complet = False
    if argv.count("--index-complet") == 1:
        argv.remove("--index-complet")
        avec_index_complet = True
    if "--worktree" in argv:
        i = argv.index("--worktree")
        if i + 1 >= len(argv):
            print(USAGE, file=sys.stderr)
            return 2
        worktree = argv[i + 1]
        del argv[i:i + 2]
    if len(argv) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        mot = preuve(argv[0], worktree, avec_index_complet=avec_index_complet, base=base)
    except PreuveImpossible as e:
        print(f"preuve_arbre : calcul impossible ({e})", file=sys.stderr)
        return 2
    except Exception:   # fermé : toute autre panne est un calcul impossible, jamais une preuve
        print("preuve_arbre : calcul impossible", file=sys.stderr)
        return 2
    if mot is None:
        print("aucune")
        return 1
    print(mot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
