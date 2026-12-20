#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
PMZilla Lab : contrôles 19, 5, 6, 14, 16 et 20 de fin de branche en lecture seule, pour une branche ou un arbre. Seule implémentation de ces
contrôles (la fin unitaire tools/finish_branch.sh, qui en lisait la sortie JSON, est retirée par B9)
(change finish-train-foundations, design D9 à D17 ; contrôle 16 : change finish-e2e-proof-shared ; contrôle 20, règle de Node unique, base unique et
chemins de la base en fichier de données : change finish-single-b3-b6, groupe 4, D13 à D17).

    python3 tools/finish_checks.py branch <branche> [--repo DIR] [--json]
    python3 tools/finish_checks.py tree <arbre> [--repo DIR] [--json]
    python3 tools/finish_checks.py protected [--repo DIR] [--json]
    python3 tools/finish_checks.py clearance --branch <b> --tip <sha> [--json]  (les lignes du registre des décisions d'une branche de masquage)
    python3 tools/finish_checks.py masking-range <base>...<sommet> [--repo DIR] [--json [--tests]]   (--tests : le champ `tests`, les fichiers de test de l'ensemble de masquage au sommet, pour la preuve courte ; les chemins de la plage que la liste de masquage couvre : 0 aucun, 1 il y en a, 2 usage, 4 liste illisible)
    python3 tools/finish_checks.py decision --tip <sha> --controle6 pass|exempt --branche <nom>=<sommet> [--branche …] [--essai <état>] [--repo DIR] --json   (la décision du train sans question : 0 lue, 2 usage, 4 calcul impossible)
    python3 tools/finish_checks.py decision-lines                                 (la sortie JSON de « decision » sur l'entrée standard, un fait par ligne)
    python3 tools/finish_checks.py node-match <trouvé> <attendu>
    python3 tools/finish_checks.py extract verdicts|phrase|details|error [<id>]      (la sortie JSON de « branch » sur l'entrée standard)

À lancer sous « python3 -I ». « branch » calcule les contrôles 19, 5, 6, 14, 16 et 20 pour la branche locale nommée, sur
merge-base(origin/main, sommet)..sommet, avec les phrases de refus de la fin unitaire, sans s'arrêter au premier refus, puis dit
quels fichiers de l'outillage protégé la branche touche. Quand main local existe et diffère d'origin/main, une seconde base
merge-base(main, sommet) (« base_local » dans le JSON) s'ajoute : l'union des chemins des deux différences s'applique aux contrôles 19, 5, 6
et 14, et les listes sont lues à origin/main, à main et au sommet : une seule règle de base pour toutes les fins. « tree » calcule les contrôles 14, 16 puis 6 pour un arbre (chemins changés
depuis origin/main, ligne de pmzilla-dbtest-ok puis de pmzilla-e2e-ok pour cet arbre ; le 6 par empreinte des fichiers évalués calculée sur l'arbre : finish-single-b3-b6, B6, D19). Le contrôle 14 lit la liste tools/finish_db_paths.txt (chemins du code de
la base) et le contrôle 16 la liste tools/finish_e2e_paths.txt (chemins d'interface), chacune en union comme les autres listes ; absente
partout : refusé, jamais sans objet. Le contrôle 20 lit la ligne SUITES_NPM=(…) de tests/run_all.sh du sommet : sans suite npm, ou branche ouverte
dans aucun dossier, il est sans objet ; sinon le Node trouvé (« node --version », enfant en lecture seule, entrée fermée) doit correspondre à
<dossier>/.node-version selon node_matches (le verrou npm reste au runner, code 7). « node-match » rend 0 (correspond), 1 (diffère), 2 (usage) :
c'est la règle de Node du code 80 du train. « extract » lit sur l'entrée standard la sortie JSON de « branch » et en rend un champ au script de
fin (verdicts : « id verdict » par ligne, dans l'ordre ; sortie 4 si le format n'est pas 1 ou si un contrôle manque). « protected » imprime les motifs de l'outillage protégé (union de ceux
d'origin/main et du sommet courant) et les fichiers protégés que la branche courante touche. Toucher l'outillage protégé ne change pas le
code de sortie : la fin de branche unitaire l'autorise ; c'est l'admission au train qui s'en sert.
Classes (change finish-single-b3-b6, B4, D9) : chaque motif de tools/finish_protected.txt porte une étiquette de commentaire `#[juge]` ou `#[sensible]` ; « branch »
sépare les fichiers touchés en `protected_judges` et `protected_sensitive` (JSON ; `protected_touched` reste, leur union) et le texte donne les lignes « outillage de fin
touché » et « outil sensible touché ». Sans étiquette, ou avec deux classes selon la révision, un motif compte `juge`. Remplace : la ligne unique « outillage protégé touché ».

Train de l'auteur (change autonomous-trains-merge, tranche 1, design D2, D3 et D7). `train_de_l_auteur(rec)` est la fonction UNIQUE qui dit qu'une
branche est un train de l'auteur (`raisons_train_de_l_auteur`) ; la politique automatique (`policy`, `policy-lines`), le champ `runner_proof_touched` et l'ensemble d'essai
CHEMINS_ESSAI sont retirés avec le train et son passage automatique (retrait de l'ancien, R-20261212-14).

Porte légère des branches documentaires (change light-gate-doc-branches, design D1) : « masking-range <base>...<sommet> » est la lecture seule que tools/preuve_arbre.py lance en sous-processus (jamais importée : le crochet
pre-commit importe preuve_arbre.py, un import ferait entrer ce module dans le périmètre (A)). Il calcule merge-base(<base>, <sommet>), appelle `masking_touched` (union de la liste à origin/main, à main local et au sommet : la seule lecture de
tools/finish_masking_paths.txt) et imprime `{"format": 1, "paths": [triés]}` avec --json, sinon un chemin par ligne ; rien n'est écrit. Code 0 aucun chemin, 1 au moins un, 2 plage mal formée, 4 liste ou Git illisible.
Remplace : rien. Retrait : avec la porte légère.

Garde des lignes du registre pour une branche de masquage (change finish-train-bounded-wait, D9, R-20261126-18, R-20261126-122) : « clearance » lit une fois le registre des décisions du lab
(le fichier registre.md du dossier des décisions, sous le dossier des étapes du dossier du lab, lui-même le parent de la racine de contenu) et décide dans la fonction pure `masking_clearance(rows, branch, tip)` : la
branche est admise quand le registre porte la ligne de sa revue Opus complète (`masquage : revue Opus complète`, `bon pour le train`) et celle de sa mesure lue (`masquage : mesure lue`) ou
d'une exception écrite (`masquage : exception écrite` et l'identifiant d'une autre ligne), la revue et la mesure chacune avec le nom de la branche et les douze premiers caractères du sommet exact (jamais un
sommet plus ancien), l'exception écrite avec le nom de la branche et l'identifiant d'une autre ligne seulement (design D9 : elle n'est pas liée au sommet, la revue l'est). Seules les lignes `| R-…` de cinq cellules dont le statut ne commence pas par `remplacée` comptent ; un nom de branche est un mot entier. Code de sortie : 0 admise, 1 non
admise (raisons), 2 usage, 4 registre absent ou illisible (`calcul impossible (registre des décisions absent ou illisible)`) ; 3 n'est jamais rendu. Lecture seule : aucun fichier écrit, aucun
texte du registre imprimé hors des identifiants. Le train le lit pour une branche dont le champ `masking_touched` n'est pas vide, sans --auto. Remplace : la vérification à la main des lignes par la
session (R-20261126-87) ; retrait : permanent tant que les branches de masquage passent par le train de l'auteur.

Route R2, décision du train et causes de retour (change workflow-pruning, design E-D11 et N-D2 à N-D7 ; R-20261204-01, -09 et -22). « Route R2 » est la route de la question de l'auteur : elle n'est plus « tout chemin de .claude/ »
mais l'ensemble fermé que lit UNE seule fonction de chemin, `chemin_r2` (tout CLAUDE.md à toute profondeur, mothra/CLAUDE.md ENTIER, .claude/settings*.json, .claude/deny/, .claude/quarantaine/, les skills .claude/skills/pmzilla-*, l'agent
pmzilla-critic et les fichiers évalués des postures) : `route_r2(chemins, verdict_6)` l'appelle, `train_de_l_auteur`, l'admission du train (champ `r2_paths`) et `decision` aussi, jamais une seconde copie ; le verdict du contrôle 6 est celui que
l'appelant a déjà lu, jamais recalculé, et un verdict ou une liste illisible est la route R2 (le doute garde la question). Le reste de .claude/ (commandes, autres agents, skills BMAD et tiers) est l'atelier délégué : le train ordinaire, avec une revue Opus
complète au sommet exact (cause `atelier .claude/ délégué : revue Opus complète requise`, 85 sans elle). `causes_de_retour` est l'UNE fonction des causes qui renvoient une branche à la route R2 (« renvoi au train R2 : <cause> » : règle deny retirée de l'ensemble
assemblé à deux révisions, permissions.allow étendu, autre clé de réglage ou crochet changé, ligne retirée de la section Confidentiality du CLAUDE.md racine, commande ou chemin refusé nommé par une ligne ajoutée sous .claude/commands/ ou .claude/skills/, calcul impossible) ;
elle lit le dépôt et n'écrit jamais sous .claude/. « decision » (fonction `decision`, pure sur le dépôt) rend en JSON format 1 la route R2 du train, ses chemins et, par branche, les causes, la revue au sommet et le code (0, 85 ou 86) ; le script du train ne calcule aucune cause en shell,
il imprime celles que `decision-lines` lui donne. Le champ `documentary` du JSON de « branch » (branche documentaire : `branche_documentaire`) et le contrôle 5 par son nom seul (le dernier segment du nom de la branche ; plus de lien par un chemin modifié) servent l'admission de E-D2 et E-D7 ;
le contrôle 19 ne refuse plus le fichier des tâches d'un change qu'une branche de code antérieure coche (question 5). Remplace : « .claude/ et tout CLAUDE.md sont la route R2 » (autonomous-trains-merge, D2), le lien du contrôle 5 par un chemin modifié et le refus du contrôle 19 sur
tasks.md. Retrait : sur la décision de l'auteur, ou au partage de CLAUDE.md entre produit et atelier (R-20261204-09 (2)) ; `documentary` et le contrôle 5 par nom : si l'archive quitte la dernière branche de code.

Le module ne fait ni fetch, ni fusion, ni push, n'écrit aucune référence, aucun fichier, aucun objet. Branches non contrôlables (code 3) : main, spike/*, une
branche locale inconnue et lot/* (un train se contrôle branche par branche). Les listes (chemins de la base, chemins d'interface, fichiers évalués,
outillage protégé) sont lues dans origin/main, dans main local ET dans le sommet : leur union s'applique, une branche
ne peut pas se desserrer en retirant une entrée. Sortie JSON versionnée par « format », la logique est dans les fonctions de service
check_branch, check_tree, check_tree_14, protected_patterns et protected_touched, qui rendent des enregistrements.

Codes de sortie : 0 tous les contrôles calculés passent ou sont sans objet ; 1 au moins un contrôle refuse ; 2 usage ;
  3 branche non contrôlable (main, spike/*, branche locale inconnue, lot/*) ;
  4 calcul impossible (origin/main introuvable, base commune introuvable, git en échec, liste de l'outillage protégé illisible,
  erreur inattendue : le type seulement).

    python3 tools/finish_checks.py branch feat/ma-branche
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import importlib.util
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # lecture seule : l'import des modules voisins n'écrit aucun fichier .pyc
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_paths  # noqa: E402
# Revue d'Argus tour 4, H2 : tools/causes_r2.py est chargé par son chemin exact, jamais par sys.path (un paquet tools/causes_r2/ ou un module d'extension à côté ne le masque pas) ; sys.modules est posé avant l'import nommé.
_chemin_causes = Path(__file__).resolve().parent / "causes_r2.py"
_deja_charge = sys.modules.get("causes_r2")
# Réemploi : un seul objet module, que les mutants de test_route_r2 visent. Limite : seul du code exécuté avant ce chargeur (comme lab_paths.py) pourrait poser un faux module dans sys.modules ; un paquet, un .so ou un .pyc ont un autre __file__ ou sont fermés par la voie protégée et la cause au train.
if getattr(_deja_charge, "__file__", None) is None or Path(_deja_charge.__file__).resolve() != _chemin_causes:   # déjà chargé depuis ce même fichier : le même objet module, pas une seconde copie
    _spec_causes = importlib.util.spec_from_file_location("causes_r2", str(_chemin_causes))
    _module_causes = importlib.util.module_from_spec(_spec_causes)
    sys.modules["causes_r2"] = _module_causes
    _spec_causes.loader.exec_module(_module_causes)
from causes_r2 import (FICHIERS_R2, FICHIERS_R2_CLAUDE, GARANTIE_MASQUAGE, GARDE_ROUTES, PREFIXE_RETOUR, couvert, PREFIXES_R2_CLAUDE, _regles_deny, _reglages,  # noqa: E402,F401
                       liaisons_etrangeres, noms_partages, causes_de_retour, chemin_atelier, chemin_r2)   # route R2 (change test-strategy-trunk-push, D9) : une source, tools/causes_r2.py, autonome
# Les modules autonomes de la copie figée de la fusion protégée (change test-strategy-protected-merge, D5) : une seule source, jamais une copie ici. clearance_masquage porte la liste de masquage, la clearance et le filtre de chemins ;
# tri_gardes porte le tri des gardes. Impossible est celle de clearance_masquage : une liste de masquage illisible lève la même classe ici et là.
from clearance_masquage import Impossible, masking_clearance, masking_paths, masking_rows, motifs_proteges  # noqa: E402,F401
from tri_gardes import CLASSE_NEUTRE, CLASSE_PLUS_PERMISSIF, CLASSE_PLUS_STRICT, trier_branche_gardes, trier_changement_gardes  # noqa: E402,F401
# posture_eval_fingerprint est importé dans controle_6 seulement : un module d'empreinte cassé donne le refus 6 dédié, jamais l'échec de tout le module (53)

PREFIXE = "finish_checks : "
FORMAT = 1
ORIGINE = "refs/remotes/origin/main"
LISTE_JEU = "tests/postures/fichiers-evalues.txt"
LISTE_PROTEGEE = "tools/finish_protected.txt"
LISTE_E2E = "tools/finish_e2e_paths.txt"   # source unique des chemins d'interface (finish-e2e-proof-shared D1) ; jamais copiée dans ce module
LISTE_DB = "tools/finish_db_paths.txt"     # source unique des chemins du code de la base (finish-single-b3-b6 D15) ; remplace l'ancien tableau CHEMINS_BASE de la fin unitaire (retirée par B9)
LISTE_MASQUAGE = "tools/finish_masking_paths.txt"   # source unique des chemins de masquage (la garde du passage automatique, D2 et D4) ; champ `masking_touched` de « branch », jamais copiée ailleurs
ID_CONTROLES = ("19", "5", "6", "14", "16", "20")
DELAI_NODE = 30   # secondes accordées à « node --version » ; au-delà, Node est dit introuvable (refus, jamais un passage)

# Racines de la fermeture de l'outillage protégé (design D16). Un nom qui finit par « / » désigne chaque fichier suivi du dossier.
# finish-single-b7-b9, B9 (D8) : tools/finish_branch.sh et tools/finish_worktree.sh, retirés, cèdent la place au train, seul script de fin. Remplace : ces deux racines.
# Retrait : permanent tant que le train est le script de fin.
RACINES_FERMETURE = ("tests/run_all.sh", "tools/hooks/",
                     "tools/morning_state.sh", "tools/install_hooks.sh")

# Graines déclarées de D16 (motifs, écrits dans tools/finish_protected.txt avec leur raison). Celles qui désignent un .py ou un .sh de
# tools/ sont aussi des racines de la récursion : leurs imports, sources et lancements entrent dans la fermeture.
GRAINES_FERMETURE = (".claude/", "CLAUDE.md", "*/CLAUDE.md", ".gitattributes", "ci/",
                     "tools/dbtest.sh", "tools/ci_local.sh", "tools/run_worktree.sh", "tools/worktree.sh", "tools/gh_issue.py", "tools/composants.py",
                     "tools/settings_assemble.py", "tools/npm_guard.py", "tools/npm_ci_conditions.py", "tools/garde_session.py", "tools/db_backup.sh", "tools/offsite_backup.sh",
                     "tools/lab_paths.*", "tools/secret_scan*", "tools/sensitive_names.py", "tools/commit_names_scan.py",
                     "tools/identifiants_personnels.py", "tools/posture_eval_fingerprint.py", "tools/select_suites.py",
                     "tools/range_scan.py", "tools/finish_checks.py", "tools/finish_protected.txt",
                     "tests/hooks/", "tests/settings_deny/", "tests/run_all/", "tests/finish_*", "tests/db/test_couverture_base.py",
                     "tests/range_scan/", "tests/finish_checks/")


class NonControlable(Exception):
    """Une branche non contrôlable (code 3) : le message est le motif."""


# --- analyse des listes (partagée avec tests/db/test_couverture_base.py) -------------------------------------------------------------

def bloc_bash(texte: str, ouverture: str) -> list[str]:
    """Les mots entre guillemets ou nus du tableau Bash « ouverture(...) » ; les lignes de commentaire sont ignorées. Sert à tests/db/test_couverture_base.py
    pour SUITES_PAR_DEFAUT de tools/dbtest.sh ; les chemins de la base ne sont plus un tableau Bash (tools/finish_db_paths.txt, lu par motifs_proteges)."""
    m = re.search(r"^" + re.escape(ouverture) + r"=\((.*?)\)\s*$", texte, re.S | re.M)
    if not m:
        return []
    corps = "\n".join(ligne for ligne in m.group(1).splitlines() if not ligne.lstrip().startswith("#"))
    return [entre_guillemets or nu for entre_guillemets, nu in re.findall(r'"([^"]+)"|(\S+)', corps)]


# --- Git, en lecture seule ------------------------------------------------------------------------------------------------------------

# Variables de l'environnement qui changent ce que Git lit (dépôt, arbre de travail, index, lecture des chemins) : jamais transmises.
_GIT_RETIREES = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS", "GIT_DIR", "GIT_WORK_TREE",
                 "GIT_COMMON_DIR", "GIT_INDEX_FILE")


def _env() -> dict:
    env = dict(os.environ)
    for nom in _GIT_RETIREES:
        env.pop(nom, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def _git(repo, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=_env())
    except OSError:
        raise Impossible("git en échec")


def _sortie(repo, *args: str) -> str:
    """La sortie de la commande Git, sans le saut de ligne final ; un échec de Git est un calcul impossible."""
    fait = _git(repo, *args)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    return fait.stdout.decode("utf-8", errors="replace").strip()


def _commit(repo, rev: str) -> str | None:
    fait = _git(repo, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}")
    return fait.stdout.decode().strip() if fait.returncode == 0 else None


def _arbre(repo, rev: str) -> str | None:
    fait = _git(repo, "rev-parse", "--verify", "-q", f"{rev}^{{tree}}")
    return fait.stdout.decode().strip() if fait.returncode == 0 else None


def _afficher(repo, rev: str, chemin: str) -> str | None:
    """Le texte du fichier à une révision, ou None quand il n'y est pas. Un `git show` en échec n'est None que si `git ls-tree` confirme l'absence du chemin à cette révision ; sinon (objet illisible,
    révision inconnue) c'est un calcul impossible : l'échec de Git refuse, il ne vaut jamais « rien à perdre » (trains-sans-auteur, réserve R2 de la contre-relecture)."""
    fait = _git(repo, "show", f"{rev}:{chemin}")
    if fait.returncode == 0:
        return fait.stdout.decode("utf-8", errors="replace")
    absent = _git(repo, "ls-tree", "--name-only", rev, "--", chemin)
    if absent.returncode == 0 and not absent.stdout.strip():
        return None
    raise Impossible("git en échec")


def _chemins_changes(repo, de: str, vers: str, specs: list[str] | None = None) -> list[str]:
    commande = ["diff", "--name-only", "--no-renames", "-z", de, vers]
    if specs is not None:
        commande += ["--", *specs]
    fait = _git(repo, *commande)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    return [p.decode("utf-8", errors="replace") for p in fait.stdout.split(b"\0") if p]


def _base_origine(repo) -> str:
    base = _commit(repo, ORIGINE)
    if base is None:
        raise Impossible("origin/main introuvable")
    return base


def _depot_lisible(repo) -> None:
    if _git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise Impossible("git en échec")


def _base_commune(repo, origine: str, sommet: str) -> str:
    fait = _git(repo, "merge-base", origine, sommet)
    if fait.returncode != 0 or not fait.stdout.strip():
        raise Impossible("base commune introuvable")
    return fait.stdout.decode().strip()


def _chemins_union(repo, bases: list[str], vers: str, specs: list[str] | None = None) -> list[str]:
    """L'union (dans l'ordre) des chemins changés entre chaque base et `vers`."""
    return _union(*(_chemins_changes(repo, base, vers, specs) for base in bases))


def _union(*listes) -> list[str]:
    vus, resultat = set(), []
    for liste in listes:
        for entree in liste:
            if entree not in vus:
                vus.add(entree)
                resultat.append(entree)
    return resultat


def _liste_union(repo, revs, chemin: str, analyse) -> tuple[list[str], bool]:
    """L'union des entrées d'une liste lues à chaque révision, et si elle a pu être lue quelque part."""
    entrees, lue = [], False
    for rev in revs:
        texte = _afficher(repo, rev, chemin)
        if texte is None:
            continue
        lue = True
        entrees.append(analyse(texte))
    return _union(*entrees), lue


# --- les contrôles ----------------------------------------------------------------------------------------------------------------------

def _controle(identifiant: str, verdict: str, phrase: str, details: list[str] | None = None) -> dict:
    return {"id": identifiant, "verdict": verdict, "phrase": phrase, "details": details or []}


def _lisible_par_le_script(chemin: str) -> bool:
    """Le script lit « git diff --name-only » sans -z, avec core.quotepath par défaut : un chemin non ASCII sort entre guillemets, un
    guillemet ou un saut de ligne brouille la lecture. Le module refuse l'exemption dans ces cas (miroir du script, sens strict)."""
    return chemin.isascii() and '"' not in chemin and "\n" not in chemin and "\r" not in chemin


def _branche_de_specification(modifies: list[str]) -> bool:
    return bool(modifies) and all(chemin.startswith("openspec/") and _lisible_par_le_script(chemin) for chemin in modifies)


def _specification_sur_chaque_base(repo, bases: list[str], sommet: str) -> bool:
    """L'exemption ne vaut que si, depuis CHAQUE base, l'ensemble des chemins changés est non vide et tout sous openspec/."""
    return all(_branche_de_specification(_chemins_changes(repo, base, sommet)) for base in bases)


# Change integration-ff-envelope, design D9 (R-20261126-27 (1)) : le motif d'une branche d'intégration `integ/<change>-t<n>`, SOURCE du motif de l'enveloppe
# figée tools/outils_figes/integration.sh (qui en tient une copie bash, comparée à cette fonction par un test de dérive). <change> : lettres minuscules et chiffres en
# groupes joints par un seul tiret ; <n> : chiffres. Un nom en `-<chiffres>` sans `t` (une sous-branche) n'est jamais une cible.
# Remplace : pour une branche `integ/`, la règle du dernier segment des contrôles 19 et 5 (qui prenait `<change>-t<n>`, un nom sans change). Retrait : avec l'enveloppe
# d'intégration (la branche qui la retire reprend le dernier segment pour `integ/`) ; cette fonction est partagée avec le change delivery-risk-lanes (design D7) : la
# première des deux branches de code fusionnées la crée, la seconde l'étend, aucune ne change la règle de l'autre.
MOTIF_INTEGRATION = re.compile(r"integ/([a-z0-9]+(?:-[a-z0-9]+)*)-t([0-9]+)")


def est_branche_d_integration(branche: str) -> bool:
    """Vrai pour `integ/<change>-t<n>` exactement (une cible d'intégration), faux pour toute autre branche, sous-branches `integ/` comprises."""
    return MOTIF_INTEGRATION.fullmatch(branche) is not None


def change_propre(branche: str) -> str:
    """Le change propre d'une branche : `<change>` pour `integ/<change>-t<n>`, le dernier segment du nom pour toute autre branche (règle inchangée)."""
    trouve = MOTIF_INTEGRATION.fullmatch(branche)
    return trouve.group(1) if trouve else branche.rsplit("/", 1)[-1]


def controle_19(branche: str, modifies: list[str], specification: bool | None = None) -> dict:
    """Une branche ne porte qu'un change : un chemin du dossier d'un change actif autre que le sien refuse (règle de verif_19)."""
    if _branche_de_specification(modifies) if specification is None else specification:
        return _controle("19", "exempt", "contrôle 19 : sans objet (branche de spécification)")
    propre = change_propre(branche)
    autres, archives, cochees = set(), set(), set()
    for chemin in modifies:
        if chemin.startswith("openspec/changes/archive/"):
            morceaux = chemin[len("openspec/changes/archive/"):].split("/")
            if len(morceaux) >= 2:   # un fichier directement sous l'archive (.gitkeep) n'est jamais un change actif
                nom = morceaux[0]
                if re.sub(r"^\d{4}-\d{2}-\d{2}-", "", nom) != propre:
                    archives.add(nom)
        elif chemin.startswith("openspec/changes/"):
            reste = chemin[len("openspec/changes/"):]
            if "/" in reste and reste.split("/", 1)[0] != propre:
                if reste.endswith("/tasks.md") and reste.count("/") == 1:   # workflow-pruning (question 5) : une branche de code antérieure coche les tâches de son change : le fichier des tâches n'est jamais un refus
                    cochees.add(reste.split("/", 1)[0])
                else:
                    autres.add(reste.split("/", 1)[0])
    details = []
    if cochees:
        details.append(f"la branche coche les tâches d'un change : {', '.join(sorted(cochees))} (permis)")
    if archives:
        details.append(f"la branche modifie l'archive d'un autre change : {', '.join(sorted(archives))} (permis)")
    if autres:
        return _controle("19", "refused", f"contrôle 19 : refusé : la branche touche un autre change OpenSpec : {', '.join(sorted(autres))}",
                         ["une branche ne porte qu'un change ; déplace ce travail dans sa propre branche"])
    return _controle("19", "pass", "contrôle 19 : passe", details)


def controle_5(repo, branche: str, sommet: str, modifies: list[str], specification: bool | None = None) -> dict:
    """Un change OpenSpec lié à la branche par le dernier segment de son nom seulement (workflow-pruning, E-D7 ; R-20261204-22, Q8) et resté au sommet refuse : la dernière branche de code porte le nom du change et l'archive.
    Une branche `integ/<change>-t<n>` n'en lie aucun. Remplace : le lien par un chemin modifié sous openspec/changes/<change>/. Retrait : si l'archive quitte la dernière branche de code."""
    if _branche_de_specification(modifies) if specification is None else specification:
        return _controle("5", "exempt", "contrôle 5 : sans objet (branche de spécification)")
    dernier = None if est_branche_d_integration(branche) else branche.rsplit("/", 1)[-1]
    fait = _git(repo, "ls-tree", "--name-only", sommet, "openspec/changes/")
    if fait.returncode != 0:   # un dossier absent du sommet n'est pas un échec (code 0, sortie vide) ; un échec de Git est un calcul impossible
        raise Impossible("git en échec")
    noms = [ligne[len("openspec/changes/"):] for ligne in fait.stdout.decode("utf-8", errors="replace").splitlines()]
    non_archives = []
    for nom in noms:
        if not nom or nom == "archive":
            continue
        if nom == dernier:   # workflow-pruning, E-D7 : le change n'est lié que par le nom de la branche (le dernier segment), jamais par un chemin modifié
            non_archives.append(nom)
    if non_archives:
        return _controle("5", "refused", "contrôle 5 : refusé : change OpenSpec non archivé", non_archives)
    return _controle("5", "pass", "contrôle 5 : passe")


def _candidats_essais(dossier: Path) -> list[tuple[str, str, str, str, str]]:
    """Les enregistrements complets, validants, non rejugés, en langue par défaut : (date, base, réussies, total, empreinte ou « - »)."""
    lignes = []
    for chemin in sorted(dossier.glob("*/resultats.json")) if dossier.is_dir() else []:
        try:
            d = json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        cas = d.get("cas") or []
        complet = d.get("complet", len(cas) >= 10)
        if not complet or not d.get("validant", True) or d.get("rejuge") or d.get("langue", "fr") != "fr" or not d.get("base"):
            continue
        verifs = [v for c in cas for v in (c.get("verifications") or []) if not v.get("indicateur")]
        reussies = sum(1 for v in verifs if v.get("ok"))
        empreinte = str(d.get("evaluated_fingerprint") or "-").replace("\t", " ")
        lignes.append((str(d.get("date", "?")), str(d["base"]), str(reussies), str(len(verifs)), empreinte))
    return sorted(lignes)


def _lire_liste_jeu(texte: str) -> list[str]:
    """Les entrées de tests/postures/fichiers-evalues.txt : ni lignes vides ni commentaires (même lecture que posture_eval_fingerprint.read_list,
    qu'on n'importe pas ici pour que son échec ne touche que l'empreinte)."""
    return [ligne.strip() for ligne in texte.splitlines() if ligne.strip() and not ligne.lstrip().startswith("#")]


def controle_6(repo, bases: list[str], sommet: str, revs_listes, env) -> dict:
    """Quand un fichier de la liste des fichiers évalués diffère entre une base et le sommet, un jeu d'essai validant est exigé."""
    refus = "contrôle 6 : refusé : jeu d'essai validant absent"
    specs, _ = _liste_union(repo, revs_listes, LISTE_JEU, _lire_liste_jeu)
    if not specs:
        return _controle("6", "refused", refus, ["liste des fichiers évalués absente ou vide"])
    if not _chemins_union(repo, bases, sommet, specs):
        return _controle("6", "exempt", "contrôle 6 : sans objet (aucun fichier évalué changé)")
    # comme le script de fin : FINISH_BRANCH_RECORDS, quand elle n'est pas vide, désigne le dossier des enregistrements
    dossier_env = env.get("FINISH_BRANCH_RECORDS", "")
    if not dossier_env:   # sinon le dossier de données du lab, trouvé par le module partagé ; introuvable : refus (la ligne de la fin unitaire)
        try:
            lab_paths.content_root(env)
        except lab_paths.LabPathsError:
            return _controle("6", "refused", refus, ["le dossier de données du lab est introuvable : les enregistrements du jeu d'essai ne peuvent pas être lus."])
    dossier = Path(dossier_env) if dossier_env else lab_paths.data_folder(env) / "essais"
    try:
        import posture_eval_fingerprint   # ici et non en tête : un module cassé (même une sortie à l'import) est un échec d'empreinte, pas du module
        empreinte_sommet = posture_eval_fingerprint.fingerprint(Path(repo), sommet, specs)
        echec_empreinte = False
    except (Exception, SystemExit):
        empreinte_sommet, echec_empreinte = "", True
    trouve, disparu = "", False
    for date, base_essai, reussies, total, empreinte in _candidats_essais(dossier):
        if empreinte != "-":   # un enregistrement qui porte une empreinte ne se compare que par elle, jamais par l'état testé
            if empreinte_sommet and empreinte == empreinte_sommet:
                trouve = f"{date} ({reussies}/{total}) (empreinte des fichiers évalués)"
            continue
        if _commit(repo, base_essai) is None:
            disparu = True
            continue
        if not _chemins_changes(repo, base_essai, sommet, specs):
            trouve = f"{date} ({reussies}/{total})"
    if trouve:
        return _controle("6", "pass", "contrôle 6 : passe", [f"jeu d'essai validant trouvé : {trouve}"])
    if echec_empreinte:
        return _controle("6", "refused", refus, ["l'empreinte des fichiers évalués du sommet n'a pas pu être calculée (tools/posture_eval_fingerprint.py) : "
                                                 "aucun passage ne peut être compté par empreinte.",
                                                 "Corrige l'outil ou la liste des fichiers évalués, puis relance."])
    if disparu:
        return _controle("6", "refused", refus, ["l'état testé n'existe plus : relance le jeu d'essai sur l'état commité de la branche."])
    return _controle("6", "refused", refus, ["CLAUDE.md, une posture, Critic, le vocabulaire ou la mémoire figée ont changé sans passage complet "
                                             "validant pour ce sommet.",
                                             "Lance le jeu d'essai sur l'état commité, puis relance."])


def _controle_14(repo, bases: list[str], vers: str, arbre: str, revs_listes) -> dict:
    """Quand un chemin de CHEMINS_BASE a changé depuis une base, la ligne de l'arbre doit figurer dans pmzilla-dbtest-ok du dossier Git commun."""
    refus = "contrôle 14 : refusé : passage dbtest vert absent"
    specs, _ = _liste_union(repo, revs_listes, LISTE_DB, motifs_proteges)   # même format que la liste protégée : « # », lignes vides, espaces
    if not specs:
        return _controle("14", "refused", refus, [f"liste des chemins de la base absente ou illisible : {LISTE_DB}"])
    if not _chemins_union(repo, bases, vers, specs):
        return _controle("14", "exempt", "contrôle 14 : sans objet (code de la base inchangé)")
    commun = _sortie(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    try:
        lignes = (Path(commun) / "pmzilla-dbtest-ok").read_text(encoding="utf-8").splitlines()
    except OSError:
        lignes = []
    if arbre and arbre in lignes:   # jamais un arbre vide contre une ligne vide du registre
        return _controle("14", "pass", "contrôle 14 : passe", ["passage dbtest vert trouvé pour l'arbre du sommet"])
    return _controle("14", "refused", refus, ["Le code de la base a changé sans passage vert de tools/dbtest.sh pour cet arbre."])


def _controle_16(repo, bases: list[str], vers: str, arbre: str, revs_listes) -> dict:
    """Quand un chemin de tools/finish_e2e_paths.txt a changé depuis une base, la ligne de l'arbre doit figurer dans pmzilla-e2e-ok du dossier
    Git commun (finish-e2e-proof-shared, D2 à D4). Une seule fonction pour les modes branch et tree. Liste illisible partout : refusé, jamais exempt."""
    refus = "contrôle 16 : refusé : preuve de bout en bout absente"
    specs, _ = _liste_union(repo, revs_listes, LISTE_E2E, motifs_proteges)   # même format que la liste protégée : « # », lignes vides, espaces
    if not specs:
        return _controle("16", "refused", refus, ["liste des chemins d'interface absente ou illisible"])
    if not _chemins_union(repo, bases, vers, specs):
        return _controle("16", "exempt", "contrôle 16 : sans objet (chemins d'interface inchangés)")
    commun = _sortie(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    try:
        lignes = (Path(commun) / "pmzilla-e2e-ok").read_text(encoding="utf-8").splitlines()
    except OSError:
        lignes = []
    if arbre and arbre in lignes:   # jamais un arbre vide contre une ligne vide du registre
        return _controle("16", "pass", "contrôle 16 : passe", ["preuve de bout en bout trouvée pour l'arbre du sommet"])
    return _controle("16", "refused", refus, ["Un chemin d'interface de Mothra a changé sans preuve de bout en bout pour cet arbre.",
                                              "lancer bash tools/dbtest.sh --e2e puis relancer la fin"])


def _version_de_node(texte: str) -> str:
    """Une version de Node comme la fin la lit : espaces retirés, un « v » de tête retiré."""
    version = "".join(texte.split())
    return version[1:] if version.startswith("v") else version


def node_matches(found: str, want: str) -> bool:
    """La règle de Node unique (design D16 ; R-20261030-24, application de R-20261028-30 au registre), celle du contrôle 20 et du code 80 du train : la version trouvée est la version voulue, à l'égalité
    exacte près ou si la voulue est un préfixe de segments de la trouvée (« 22 » ou « 22.11 » pour « 22.11.0 ») ; le « v » de tête est sans
    effet ; une version vide ne correspond jamais."""
    trouvee, voulue = _version_de_node(found), _version_de_node(want)
    return bool(trouvee) and bool(voulue) and (trouvee == voulue or trouvee.startswith(voulue + "."))


def _node_trouve(env) -> str:
    """La sortie de « node --version » (enfant en lecture seule, entrée standard fermée), sans le « v » ; vide si Node manque ou échoue."""
    try:
        fait = subprocess.run(["node", "--version"], capture_output=True, stdin=subprocess.DEVNULL, env=dict(env), timeout=DELAI_NODE)
    except (OSError, subprocess.SubprocessError):
        return ""
    return _version_de_node(fait.stdout.decode("utf-8", errors="replace")) if fait.returncode == 0 else ""


def _dossier_de_la_branche(repo, branche: str) -> str | None:
    """Le dossier du worktree (le dossier courant compris) où la branche est ouverte, ou None."""
    sortie = _sortie(repo, "worktree", "list", "--porcelain")
    dossier = None
    for ligne in sortie.splitlines():
        if ligne.startswith("worktree "):
            dossier = ligne[len("worktree "):]
        elif ligne == f"branch refs/heads/{branche}" and dossier is not None:
            return dossier
    return None


def _controle_20(repo, branche: str, sommet: str, env) -> dict:
    """Quand tests/run_all.sh du sommet déclare des suites npm (ligne SUITES_NPM=(<dossier>:<nom> …)), le Node trouvé doit correspondre (node_matches)
    à <dossier>/.node-version de l'arbre où la branche est ouverte, sinon refus avec la commande « lancer : cd <dossier> && npm ci ». Le verrou npm
    n'est jamais comparé ici : le runner complet l'arrête avec son code 7. Une branche ouverte nulle part n'a rien à contrôler (sans objet)."""
    texte = _afficher(repo, sommet, "tests/run_all.sh") or ""
    m = re.search(r"^SUITES_NPM=\((.*)\)[ \t]*$", texte, re.M)
    entrees = m.group(1).split() if m else []
    if not entrees:
        return _controle("20", "exempt", "contrôle 20 : sans objet (aucune suite npm déclarée)")
    arbre = _dossier_de_la_branche(repo, branche)
    if arbre is None or not os.path.isdir(arbre):
        return _controle("20", "exempt", "contrôle 20 : sans objet (branche ouverte nulle part)")
    trouve = None
    for entree in entrees:
        dossier = entree.split(":", 1)[0]
        if not dossier or "/" in dossier or ".." in dossier:
            continue
        if not os.path.isdir(os.path.join(arbre, dossier)):
            continue   # un dossier absent reste l'échec nommé du runner
        try:
            with open(os.path.join(arbre, dossier, ".node-version"), encoding="utf-8", errors="replace") as f:
                voulue = _version_de_node(f.read())
        except OSError:
            voulue = ""
        if trouve is None:
            trouve = _node_trouve(env)
        if not voulue or not node_matches(trouve, voulue):
            raison = f"Node {trouve or 'introuvable'} au lieu de {voulue or '?'}, fixé par {dossier}/.node-version"
            choix = f"choisir la version {voulue or f'fixée par {dossier}/.node-version'} de Node, puis :"
            return _controle("20", "refused", f"contrôle 20 : refusé : dépendances npm à mettre en conformité avant la fin ({raison})",
                             [choix, f"lancer : cd {arbre}/{dossier} && npm ci"])
    return _controle("20", "pass", "contrôle 20 : passe")


# --- outillage protégé ------------------------------------------------------------------------------------------------------------------

def protected_patterns(repo, tip: str = "HEAD") -> list[str]:
    """Les motifs de l'outillage protégé : union de ceux d'origin/main, de main local et de `tip` (jamais l'arbre de travail seul)."""
    revs = _union(*([r] for r in (ORIGINE, "refs/heads/main", tip) if _commit(repo, r) is not None))
    motifs, lue = _liste_union(repo, revs, LISTE_PROTEGEE, motifs_proteges)
    if not lue:
        raise Impossible("liste de l'outillage protégé illisible")
    return motifs


def protected_touched(repo, base: str | list[str], tip: str, patterns: list[str] | None = None) -> list[str]:
    """Les fichiers protégés que le sommet change depuis la base (ou depuis chacune des bases, en union), triés ;
    la liste lue est l'union d'origin/main, de main local et du sommet."""
    motifs = protected_patterns(repo, tip) if patterns is None else patterns
    bases = [base] if isinstance(base, str) else base
    return sorted(chemin for chemin in _chemins_union(repo, bases, tip) if couvert(chemin, motifs))


def masking_touched(repo, base: str | list[str], tip: str, patterns: list[str] | None = None) -> list[str]:
    """Les chemins de masquage que le sommet change depuis la base (ou depuis chacune des bases, en union), triés."""
    bases = [base] if isinstance(base, str) else base
    return masking_touched_de(masking_content(repo, bases, tip, patterns))


# --- le contenu des chemins de masquage (reduire-gestes-auteur, D3 à D6 ; R-20261205-35 (2)) -------------------------------------------------------------------

def _est_test_de_masquage(chemin: str) -> bool:
    """Un test de masquage : un fichier de l'ensemble de masquage sous tests/ ou dans un dossier /test/, en .py ou .ts ; tout autre fichier de l'ensemble est du code de masquage (comparé par blob). Pure."""
    return (chemin.startswith("tests/") or "/test/" in chemin) and chemin.endswith((".py", ".ts"))


def _ancre_de_fichier(n) -> bool:
    """Vrai pour une expression ancrée sur `__file__` : Path(__file__), os.path.X(__file__), et ses suites .resolve(), .parent, .parents[n], os.path.dirname(...). Pure."""
    import ast
    if isinstance(n, ast.Call):
        f = n.func
        if isinstance(f, ast.Name) and f.id == "Path" and len(n.args) == 1 and isinstance(n.args[0], ast.Name) and n.args[0].id == "__file__":
            return True
        if isinstance(f, ast.Attribute) and f.attr == "resolve" and _ancre_de_fichier(f.value):
            return True
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Attribute) and isinstance(f.value.value, ast.Name) and f.value.value.id == "os" and f.value.attr == "path" \
                and len(n.args) == 1 and (_ancre_de_fichier(n.args[0]) or (isinstance(n.args[0], ast.Name) and n.args[0].id == "__file__")):
            return True
        return False
    if isinstance(n, ast.Attribute) and n.attr in ("parent", "parents"):
        return _ancre_de_fichier(n.value)
    if isinstance(n, ast.Subscript):
        return isinstance(n.value, ast.Attribute) and n.value.attr == "parents" and _ancre_de_fichier(n.value.value)
    return False


def _normaliser_python(arbre):
    """L'arbre où une expression ancrée sur `__file__` devient un jeton et où chaque import devient l'ensemble trié des noms qu'il importe (module et nom, sans le niveau relatif) : la seule tolérance à un déplacement."""
    import ast

    class Normalise(ast.NodeTransformer):
        def visit(self, noeud):
            if _ancre_de_fichier(noeud):
                return ast.copy_location(ast.Name(id="__CHEMIN_DU_FICHIER__", ctx=ast.Load()), noeud)
            if isinstance(noeud, ast.Import):
                noms = sorted(a.name for a in noeud.names)
                return ast.copy_location(ast.Expr(value=ast.Constant(value="import:" + ",".join(noms))), noeud)
            if isinstance(noeud, ast.ImportFrom):
                noms = sorted(f"{noeud.module or ''}.{a.name}" for a in noeud.names)
                return ast.copy_location(ast.Expr(value=ast.Constant(value="import:" + ",".join(noms))), noeud)
            return self.generic_visit(noeud)

    return ast.fix_missing_locations(Normalise().visit(arbre))


def unites_test_python(texte: str, nom_fichier: str):
    """Les unités d'un test Python de masquage (design D4), une liste triée de (clé, empreinte) : chaque fonction et méthode (`<fichier>::<Classe>.<méthode>` ou `<fichier>::<fonction>`, valeur : SHA-256 du dump de
    l'arbre sans positions, docstrings et décorateurs compris), chaque classe (`<fichier>::<Classe>` : bases, mots-clés, décorateurs et instructions du corps qui ne sont pas des fonctions) et le module
    (`<fichier>::<module>` : instructions de tête qui ne sont pas des définitions). `<fichier>` est le nom sans dossier. None quand le texte ne s'analyse pas. Pure."""
    import ast
    import hashlib
    try:
        arbre = _normaliser_python(ast.parse(texte))
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None

    def somme(noeuds) -> str:
        return hashlib.sha256("\n".join(ast.dump(n, include_attributes=False) for n in noeuds).encode("utf-8")).hexdigest()

    unites = []

    def classe(noeud, prefixe: str):
        cle = f"{nom_fichier}::{prefixe}{noeud.name}"
        reste = [n for n in noeud.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        entete = [ast.Tuple(elts=list(noeud.bases) + [k for k in noeud.keywords] + list(noeud.decorator_list), ctx=ast.Load())] if (noeud.bases or noeud.keywords or noeud.decorator_list) else []
        unites.append((cle, somme(entete + reste)))
        for n in noeud.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                unites.append((f"{cle}.{n.name}", somme([n])))
            elif isinstance(n, ast.ClassDef):
                classe(n, f"{prefixe}{noeud.name}.")

    for n in arbre.body:
        if isinstance(n, ast.ClassDef):
            classe(n, "")
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            unites.append((f"{nom_fichier}::{n.name}", somme([n])))
    unites.append((f"{nom_fichier}::<module>", somme([n for n in arbre.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))])))
    return sorted(unites)


def compte_tests_python(texte: str) -> int | None:
    """Le nombre de fonctions et méthodes dont le nom commence par `test` ; None quand le texte ne s'analyse pas. Pure."""
    import ast
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    return sum(1 for n in ast.walk(arbre) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"))


_IMPORT_TS = (re.compile(r"^\s*import\s.*\sfrom\s+['\"][^'\"]+['\"];?\s*$"), re.compile(r"^\s*import\s+['\"][^'\"]+['\"];?\s*$"))


def _texte_ts_normalise(texte: str) -> str:
    return "\n".join(l for l in texte.splitlines() if l.strip() and not l.lstrip().startswith("//") and not any(p.match(l) for p in _IMPORT_TS))


def unite_test_ts(texte: str, nom_fichier: str):
    """L'unité d'un test TypeScript de masquage (design D4) : (`<fichier>`, SHA-256 du texte sans les lignes d'import entières, les lignes de commentaire seul et les lignes vides). Pure."""
    import hashlib
    return (nom_fichier, hashlib.sha256(_texte_ts_normalise(texte).encode("utf-8")).hexdigest())


def compte_tests_ts(texte: str) -> int:
    """Le nombre d'occurrences de `test(` et `it(` en début d'instruction du texte normalisé. Pure."""
    return len(re.findall(r"^\s*(?:test|it)\(", _texte_ts_normalise(texte), re.M))


def _fichiers_a(repo, rev: str, motifs: list[str]) -> list[str]:
    fait = _git(repo, "ls-tree", "-r", "--name-only", rev)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    return sorted(c for c in fait.stdout.decode("utf-8", errors="replace").splitlines() if couvert(c, motifs))


def _blob(repo, rev: str, chemin: str):
    fait = _git(repo, "rev-parse", f"{rev}:{chemin}")
    return fait.stdout.decode().strip() if fait.returncode == 0 else None


def _etat_des_tests(repo, rev: str, fichiers: list[str]):
    """({clé : [valeurs]}, {fichier : liste d'unités}, nombre de tests, doute) des tests de masquage d'une révision. Un fichier illisible, binaire, qui ne s'analyse pas, une clé en double de valeurs
    différentes ou deux tests TypeScript de même nom donnent le doute."""
    from collections import defaultdict
    cles = defaultdict(list)
    par_fichier = {}
    total, doute = 0, False
    noms_ts = set()
    for chemin in fichiers:
        fait = _git(repo, "show", f"{rev}:{chemin}")
        if fait.returncode != 0 or b"\0" in fait.stdout:
            doute = True
            continue
        texte = fait.stdout.decode("utf-8", errors="replace")
        nom = posixpath.basename(chemin)
        if chemin.endswith(".py"):
            unites = unites_test_python(texte, nom)
            nb = compte_tests_python(texte)
            if unites is None or nb is None:
                doute = True
                continue
            total += nb
        else:
            if nom in noms_ts:
                doute = True
            noms_ts.add(nom)
            unites = [unite_test_ts(texte, nom)]
            total += compte_tests_ts(texte)
        par_fichier[chemin] = unites
        for cle, valeur in unites:
            cles[cle].append(valeur)
    for cle, valeurs in cles.items():
        if len(set(valeurs)) > 1:
            doute = True
    return cles, par_fichier, total, doute


def masking_content(repo, bases, tip: str, patterns: list[str] | None = None) -> dict:
    """Le contenu des chemins de masquage entre les bases et le sommet (reduire-gestes-auteur, D3 à D6), pure sur les lectures Git : `{"format": 1, "code_changed": [...], "tests_changed": [...], "tests_moved": [...],
    "tests_base": n, "tests_tip": n, "doubt": bool}`. Le code de masquage (tout fichier de l'ensemble qui n'est pas un test .py ou .ts) est comparé par blob ; les tests par le multiensemble d'unités de tout
    l'ensemble des tests, à la base et au sommet, quel que soit le dossier d'un fichier ; un fichier déplacé au contenu inchangé est dans `tests_moved`. Un doute (Git en échec, binaire, test qui ne s'analyse pas,
    clé en double de valeurs différentes, deux tests TypeScript de même nom) met tous les chemins de masquage de la différence dans `tests_changed` ou `code_changed`. Une liste de masquage illisible : Impossible."""
    motifs = masking_paths(repo, tip) if patterns is None else patterns
    bases = [bases] if isinstance(bases, str) else list(bases)
    code, tests, deplaces, doute = set(), set(), set(), False
    base_n = tip_n = 0
    for k, base in enumerate(bases):
        try:
            diff = [c for c in _chemins_changes(repo, base, tip) if couvert(c, motifs)]
            f_base, f_tip = _fichiers_a(repo, base, motifs), _fichiers_a(repo, tip, motifs)
            code_base = [c for c in f_base if not _est_test_de_masquage(c)]
            code_tip = [c for c in f_tip if not _est_test_de_masquage(c)]
            for c in sorted(set(code_base) | set(code_tip)):
                if _blob(repo, base, c) != _blob(repo, tip, c):
                    code.add(c)
            t_base = [c for c in f_base if _est_test_de_masquage(c)]
            t_tip = [c for c in f_tip if _est_test_de_masquage(c)]
            cles_b, fich_b, n_b, d_b = _etat_des_tests(repo, base, t_base)
            cles_t, fich_t, n_t, d_t = _etat_des_tests(repo, tip, t_tip)
        except Impossible:
            diff, doute = [c for c in _chemins_changes(repo, base, tip) if couvert(c, motifs)] if _commit(repo, tip) else [], True
            code.update(c for c in diff if not _est_test_de_masquage(c))
            tests.update(c for c in diff if _est_test_de_masquage(c))
            continue
        if k == 0:
            base_n, tip_n = n_b, n_t
        if d_b or d_t:
            doute = True
            tests.update(c for c in diff if _est_test_de_masquage(c))
            continue
        ens_b = sorted((cle, v) for cle, vs in cles_b.items() for v in vs)
        ens_t = sorted((cle, v) for cle, vs in cles_t.items() for v in vs)
        if ens_b != ens_t:
            from collections import Counter
            diff_b, diff_t = Counter(ens_b) - Counter(ens_t), Counter(ens_t) - Counter(ens_b)
            cles_diff = {cle for cle, _ in list(diff_b) + list(diff_t)}
            for chemin, unites in list(fich_b.items()) + list(fich_t.items()):
                if any(cle in cles_diff for cle, _ in unites):
                    tests.add(chemin)
        for chemin in t_tip:
            if chemin not in fich_b and chemin not in tests:
                deplaces.add(chemin)
    return {"format": 1, "code_changed": sorted(code), "tests_changed": sorted(tests), "tests_moved": sorted(deplaces), "tests_base": base_n, "tests_tip": tip_n, "doubt": doute}


def masking_touched_de(contenu: dict) -> list[str]:
    """Les chemins de masquage touchés d'un `masking_content` : le code changé et les fichiers de test dont les unités changent, triés. Pure."""
    return sorted(set(contenu["code_changed"]) | set(contenu["tests_changed"]))


def ligne_masquage(contenu: dict) -> str:
    """La ligne de texte de `branch` sur le contenu de masquage (design D5). Pure ; elle ne calcule rien."""
    if contenu.get("doubt"):
        return "masquage : contenu illisible : branche de masquage"
    touches = masking_touched_de(contenu)
    if touches:
        return "masquage : contenu changé : " + ", ".join(touches)
    return f"masquage : contenu inchangé ({contenu['tests_tip']} tests, {len(contenu['tests_moved'])} fichiers déplacés)"



# Classes de l'outillage protégé (change finish-single-b3-b6, B4, design D9) : chaque ligne de motif de tools/finish_protected.txt se termine par une étiquette
# dans son commentaire, `#[juge]` ou `#[sensible]` (texte libre ensuite). L'étiquette est après « # » : le lecteur d'avant B4 (motifs_proteges) lit les mêmes motifs,
# aucune protection n'est perdue tant qu'un lecteur ancien tourne. Un motif sans étiquette, ou à étiquette inconnue, compte `juge` (le plus strict).
_ETIQUETTE_CLASSE = re.compile(r"\[(juge|sensible)\]")


def classes_proteges(texte: str) -> dict[str, str]:
    """{motif : classe} d'un texte de la liste, dans l'ordre des lignes ; un motif écrit deux fois avec deux classes compte `juge`."""
    classes: dict[str, str] = {}
    for ligne in texte.splitlines():
        motif, _, commentaire = ligne.partition("#")
        motif = motif.strip()
        if not motif:
            continue
        trouvee = _ETIQUETTE_CLASSE.match(commentaire)
        classe = trouvee.group(1) if trouvee else "juge"
        if len(_ETIQUETTE_CLASSE.findall(commentaire)) > 1:  # plus d'une étiquette sur la ligne : refus par défaut
            classe = "juge"
        classes[motif] = "juge" if classes.get(motif, classe) != classe else classe
    return classes


def protected_classes(repo, tip: str = "HEAD") -> dict[str, str]:
    """La classe de chaque motif de l'union (origin/main, main local, `tip`, comme protected_patterns) ; un motif d'une classe à une révision et d'une autre
    à une autre, ou sans étiquette à l'une, compte `juge` (union la plus stricte)."""
    revs = _union(*([r] for r in (ORIGINE, "refs/heads/main", tip) if _commit(repo, r) is not None))
    classes: dict[str, str] = {}
    lue = False
    for rev in revs:
        texte = _afficher(repo, rev, LISTE_PROTEGEE)
        if texte is None:
            continue
        lue = True
        for motif, classe in classes_proteges(texte).items():
            classes[motif] = "juge" if classes.get(motif, classe) != classe else classe
    if not lue:
        raise Impossible("liste de l'outillage protégé illisible")
    return classes


def protected_split(touches: list[str], classes: dict[str, str]) -> tuple[list[str], list[str]]:
    """(fichiers `juge`, fichiers `sensible`) parmi les fichiers protégés touchés, triés ; un fichier couvert par un motif `juge` est `juge`."""
    juges = [motif for motif, classe in classes.items() if classe == "juge"]
    return (sorted(c for c in touches if couvert(c, juges)), sorted(c for c in touches if not couvert(c, juges)))


# --- listes desserrées, prédictions desserrées, tests de la voie modifiés (trains-sans-auteur, design D1 et D5) ------------------------------------

# Les listes de données de l'outillage dont une entrée retirée est un desserrement (D5) ; `tests/suites_classe_a.txt` quand elle existe. Un nom de liste est le chemin lui-même.
LISTES_DE_DONNEES = (LISTE_PROTEGEE, LISTE_MASQUAGE, LISTE_DB, LISTE_E2E, "tests/suites_classe_a.txt")
FICHIER_DES_ENSEMBLES = "tools/finish_checks.py"
FICHIER_DES_ROUTES = "tools/causes_r2.py"   # la règle de chemin de la route R2 et GARDE_ROUTES (change test-strategy-trunk-push, D9) : lus comme un fichier, jamais importés depuis la branche jugée
FICHIERS_DES_ENSEMBLES = (FICHIER_DES_ENSEMBLES, FICHIER_DES_ROUTES)
ENSEMBLES_DONT_L_AJOUT_DESSERRE = ("CHEMINS_ADMIS",)   # un élément ajouté déplace un chemin du train de l'auteur vers la voie (JUGES_B est retirée, reduire-gestes-auteur D1)
ENSEMBLES_DONT_LE_RETRAIT_DESSERRE = ("CHEMINS_SANS_ATTESTATION", "GARANTIE_MASQUAGE", "RACINES_FERMETURE", "GRAINES_FERMETURE", "TESTS_VOISINS_JUGES_B", "RACINES_GARDES_A", "TESTS_GARDE_JIRA", "MODULES_HTTP", "FICHIERS_R2", "GARDES_REVUE_OPUS")
ENSEMBLES_DONT_TOUT_CHANGEMENT_DESSERRE = ()   # vide depuis R-20261129-28 (b) : SITES_DE_LECTURE_GARDES_A, seule liste gelée dont tout changement desserrait, est retirée (D16) ; le mécanisme reste pour une liste gelée future
_ILLISIBLE = object()   # une affectation présente mais qui n'est pas un ensemble ou un tuple littéral : le doute


def _ensembles_du_texte(texte: str) -> dict:
    """{nom : liste d'éléments, ou _ILLISIBLE} des ensembles de D5 que le texte de tools/finish_checks.py affecte, lus par `ast` (jamais importés) : seule une affectation de tête de module à
    un `frozenset(...)`, un tuple, une liste ou un ensemble littéral est lue ; toute autre forme est _ILLISIBLE ; un nom absent n'est pas dans le résultat. Texte qui ne s'analyse pas : None."""
    import ast
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError):
        return None
    voulus = ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE + ENSEMBLES_DONT_TOUT_CHANGEMENT_DESSERRE
    # Toute liaison d'un nom surveillé, où qu'elle soit dans le module (R-20261128-38, revue B1) : affectation, affectation augmentée, cible de tuple, `global`, `nonlocal`, `del`, `:=`, `for`, `with`,
    # `import … as`, `def`, `class`, `except … as`. Un nom lié ailleurs que par son unique affectation littérale de tête est illisible : desserré.
    liaisons, etoile = {nom: 0 for nom in voulus}, False
    for noeud in ast.walk(arbre):
        noms = []
        if isinstance(noeud, ast.Name) and isinstance(noeud.ctx, (ast.Store, ast.Del)):
            noms = [noeud.id]
        elif isinstance(noeud, (ast.Global, ast.Nonlocal)):
            noms = list(noeud.names)
        elif isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            noms = [noeud.name]
        elif isinstance(noeud, ast.alias):
            if noeud.name == "*":   # `from … import *` peut lier n'importe quel nom surveillé (revue S1) : tous deviennent illisibles
                etoile = True
            noms = [(noeud.asname or noeud.name).split(".")[0]]
        elif isinstance(noeud, ast.ExceptHandler) and noeud.name:
            noms = [noeud.name]
        for nom in noms:
            if nom in liaisons:
                liaisons[nom] += 1
    resultat = {}
    for noeud in arbre.body:
        if isinstance(noeud, ast.Assign) and len(noeud.targets) == 1:
            cible, valeur = noeud.targets[0], noeud.value
        elif isinstance(noeud, ast.AnnAssign) and noeud.value is not None:
            cible, valeur = noeud.target, noeud.value
        else:
            continue
        if not isinstance(cible, ast.Name) or cible.id not in voulus or cible.id in resultat:
            continue
        try:
            if isinstance(valeur, ast.Call) and isinstance(valeur.func, ast.Name) and valeur.func.id == "frozenset" and not valeur.keywords and len(valeur.args) <= 1:
                elements = ast.literal_eval(valeur.args[0]) if valeur.args else ()
            else:
                elements = ast.literal_eval(valeur)
            if not isinstance(elements, (tuple, list, set, frozenset)):
                raise ValueError
            if cible.id in ENSEMBLES_DONT_TOUT_CHANGEMENT_DESSERRE:   # des couples de chaînes : chaque couple est lu comme une chaîne (sa représentation)
                if not all(isinstance(e, tuple) and all(isinstance(x, str) for x in e) for e in elements):
                    raise ValueError
                elements = [repr(e) for e in elements]
            elif not all(isinstance(e, str) for e in elements):
                raise ValueError
            resultat[cible.id] = list(elements)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            resultat[cible.id] = _ILLISIBLE
    for nom, n in liaisons.items():
        if n > 1 or (n == 1 and nom not in resultat):
            resultat[nom] = _ILLISIBLE
    if etoile:
        for nom in voulus:
            resultat[nom] = _ILLISIBLE
    return resultat


def _liaisons_nouvelles(repo, base: str, tip: str) -> set[str]:
    """Les noms partagés avec tools/causes_r2.py que tools/finish_checks.py lie au sommet autrement que par l'import nommé, sans qu'il les lie ainsi à la base (une liaison déjà là ne desserre rien de plus ; un
    sommet illisible les donne tous). Lit les textes, n'importe rien."""
    texte_tip = _afficher(repo, tip, FICHIER_DES_ENSEMBLES)
    if texte_tip is None:
        return set()
    texte_base = _afficher(repo, base, FICHIER_DES_ENSEMBLES)
    partages = noms_partages()
    avant = liaisons_etrangeres(texte_base, partages) if texte_base is not None else set()
    return liaisons_etrangeres(texte_tip, partages) - avant


def _ensembles_a(repo, rev: str) -> tuple[bool, dict | None]:
    """(un fichier des ensembles est lu, {nom : liste d'éléments, ou _ILLISIBLE}) à une révision : les ensembles de D5 sont lus comme des fichiers dans tools/finish_checks.py et dans tools/causes_r2.py (change
    test-strategy-trunk-push, D9 : FICHIERS_R2 y vit) ; un nom lisible dans un seul des deux fichiers est celui-là (un import n'est pas une affectation littérale) ; un nom lisible dans les deux, ou dans aucun, est illisible : le doute desserre ; un texte qui ne s'analyse pas : (vrai, None)."""
    lectures: dict = {}
    lu = False
    for fichier in FICHIERS_DES_ENSEMBLES:
        texte = _afficher(repo, rev, fichier)
        if texte is None:
            continue
        lu = True
        ensembles = _ensembles_du_texte(texte)
        if ensembles is None:
            return True, None
        for nom, valeur in ensembles.items():
            lectures.setdefault(nom, []).append(valeur)
    fusion = {}
    for nom, valeurs in lectures.items():
        lisibles = [v for v in valeurs if v is not _ILLISIBLE]
        fusion[nom] = lisibles[0] if len(lisibles) == 1 else _ILLISIBLE   # deux définitions lisibles, ou aucune : le doute desserre (une copie complète ne cache pas un retrait)
    return lu, fusion


def _liste_desserree_depuis(repo, base: str, tip: str, chemin: str) -> bool:
    """Vrai quand la liste de données `chemin` perd, entre `base` et `tip`, une entrée ou (liste protégée) une classe `juge` : une liste absente à la base n'a rien à perdre ; absente au sommet
    alors qu'elle existait, elle a tout perdu. Chaque base est lue contre le sommet seulement : une entrée retirée puis remise dans la branche est présente aux deux, donc pas un desserrement."""
    avant = _afficher(repo, base, chemin)
    if avant is None:
        return False
    apres = _afficher(repo, tip, chemin)
    if chemin == LISTE_PROTEGEE:
        classes_avant, classes_apres = classes_proteges(avant), classes_proteges(apres or "")
        return any(motif not in classes_apres or (classe == "juge" and classes_apres[motif] != "juge") for motif, classe in classes_avant.items())
    return not set(motifs_proteges(avant)) <= set(motifs_proteges(apres or ""))


def listes_desserrees(repo, bases: list[str], tip: str) -> list[str]:
    """Les noms des listes de données et des ensembles de tools/finish_checks.py que la branche desserre (design D5) : une entrée retirée d'une liste de données de l'outillage, une entrée protégée qui passe de
    `juge` à `sensible`, un élément ajouté à CHEMINS_ADMIS, un élément retiré de GARANTIE_MASQUAGE, de TESTS_VOISINS_JUGES_B, de RACINES_GARDES_A, de FICHIERS_R2, de GARDES_REVUE_OPUS ou des ensembles de fermeture, un ensemble que le sommet n'affecte plus par
    un littéral lisible (le doute). Les textes sont lus à chaque base et au sommet ; le module de la branche n'est jamais importé. Un nom une seule fois, quel que soit le nombre d'entrées, trié. Une entrée ajoutée
    à une liste de données n'est jamais un desserrement. Remplace : rien (l'union lue à trois révisions ne protégeait que le train de la branche elle-même). Retrait : permanent tant que les listes de l'outillage sont lues en union."""
    noms = set()
    for base in bases:
        for chemin in LISTES_DE_DONNEES:
            if _liste_desserree_depuis(repo, base, tip, chemin):
                noms.add(chemin)
        lu_base, avant = _ensembles_a(repo, base)
        if not lu_base or avant is None:
            continue
        lu_tip, apres = _ensembles_a(repo, tip)
        if not lu_tip:
            apres = {}
        # G1 : un nom surveillé que tools/causes_r2.py porte et que ce module lie autrement que par son import nommé (affectation, `del`, import renommé ou étoile, redéfinition) est desserré :
        # ce module lit ces noms dans ses globaux (raisons_train_de_l_auteur, route_r2), et une liaison de plus vide la garantie sans toucher le littéral de causes_r2.py
        for nom in _liaisons_nouvelles(repo, base, tip) & set(ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE + ENSEMBLES_DONT_TOUT_CHANGEMENT_DESSERRE):
            noms.add(nom)
        for nom in ENSEMBLES_DONT_L_AJOUT_DESSERRE + ENSEMBLES_DONT_LE_RETRAIT_DESSERRE + ENSEMBLES_DONT_TOUT_CHANGEMENT_DESSERRE:
            if nom not in avant or avant[nom] is _ILLISIBLE:
                continue   # rien à comparer : l'ensemble est nouveau, ou déjà illisible à la base
            if apres is None or nom not in apres or apres[nom] is _ILLISIBLE:
                noms.add(nom)   # le sommet ne l'affecte plus par un littéral lisible : le doute desserre
            elif nom in ENSEMBLES_DONT_L_AJOUT_DESSERRE and not set(apres[nom]) <= set(avant[nom]):
                noms.add(nom)
            elif nom in ENSEMBLES_DONT_LE_RETRAIT_DESSERRE and not set(avant[nom]) <= set(apres[nom]):
                noms.add(nom)
            elif nom in ENSEMBLES_DONT_TOUT_CHANGEMENT_DESSERRE and set(avant[nom]) != set(apres[nom]):
                noms.add(nom)
    return sorted(noms)


FICHIER_PREDICTION = "prediction-masquage.json"
DOSSIER_DES_CHANGES = "openspec/changes/"
_DATE_ARCHIVE = re.compile(r"^\d{4}-\d{2}-\d{2}-")


def _predictions_a(repo, rev: str) -> dict[str, str]:
    """{chemin : texte} des fichiers `prediction-masquage.json` de openspec/changes/ (archive comprise) à la révision."""
    fait = _git(repo, "ls-tree", "-r", "--name-only", rev, "--", DOSSIER_DES_CHANGES)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    resultat = {}
    for chemin in fait.stdout.decode("utf-8", errors="replace").splitlines():
        if chemin.endswith("/" + FICHIER_PREDICTION):
            texte = _afficher(repo, rev, chemin)
            if texte is not None:
                resultat[chemin] = texte
    return resultat


def _change_de_la_prediction(chemin: str) -> str:
    """Le nom du change d'un chemin de prédiction : le dossier sous openspec/changes/, la date de l'archive retirée."""
    morceaux = chemin[len(DOSSIER_DES_CHANGES):].split("/")
    nom = morceaux[1] if morceaux[0] == "archive" and len(morceaux) > 2 else morceaux[0]
    return _DATE_ARCHIVE.sub("", nom) if morceaux[0] == "archive" else nom


def _permet_des_cellules_publiees(texte: str) -> bool:
    """Vrai quand la prédiction autorise des cellules publiées (`permises`), ou quand elle ne se lit pas (le doute desserre)."""
    try:
        d = json.loads(texte)
        return any(v.get("demasquees") != "aucune" for v in d["vues"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return True


def predictions_desserrees(repo, bases: list[str], sommet: str) -> list[str]:
    """Les prédictions de masquage que la branche desserre, `prediction-masquage:<change>`, triées (design D5) : une prédiction présente à une base et changée ou retirée au sommet (sauf un déplacement
    inchangé sous openspec/changes/archive/), ou créée avec `permises`. Pour toute branche, de spécification comprise. Une prédiction créée avec `aucune` passe par la revue de la spécification. Remplace : rien
    (une prédiction n'était pas surveillée). Retrait : avec la porte du masquage, qui lit les prédictions."""
    noms = set()
    au_sommet = _predictions_a(repo, sommet)
    for base in bases:
        a_la_base = _predictions_a(repo, base)
        for chemin, texte in a_la_base.items():
            change = _change_de_la_prediction(chemin)
            if chemin in au_sommet:
                if au_sommet[chemin] != texte:
                    noms.add(f"prediction-masquage:{change}")
            elif not any(autre != chemin and _change_de_la_prediction(autre) == change and ligne == texte
                         for autre, ligne in au_sommet.items() if autre.startswith(DOSSIER_DES_CHANGES + "archive/")):
                noms.add(f"prediction-masquage:{change}")   # retirée, ou déplacée sous l'archive avec un autre texte
        for chemin, texte in au_sommet.items():
            if chemin not in a_la_base and not any(_change_de_la_prediction(chemin) == _change_de_la_prediction(c) for c in a_la_base) and _permet_des_cellules_publiees(texte):
                noms.add(f"prediction-masquage:{_change_de_la_prediction(chemin)}")
    return sorted(noms)


# Réserve des tests voisins, liste fermée (R-20261128-39 (1), R-20261128-37 (1)) : les tests de ces dossiers sont des tests d'outillage, hors de la lecture de `tests_modifies` (reduire-gestes-auteur, D2).
# Retrait : par la classe « voisin » (R-20261128-35 (2)), ou avec la lecture ; jamais lue dans la branche jugée.
TESTS_VOISINS_JUGES_B = ("tests/journal_refus/", "tests/select_suites/")


def _test_de_code_produit(chemin: str, juges: list[str]) -> bool:
    """Vrai pour un fichier sous tests/ ou dans un dossier /test/ que ni une entrée `juge` de la liste protégée ni TESTS_VOISINS_JUGES_B ne couvre. Pure."""
    return (chemin.startswith("tests/") or "/test/" in chemin) and not couvert(chemin, juges) and not couvert(chemin, list(TESTS_VOISINS_JUGES_B))


def tests_modifies(repo, bases: list[str], tip: str, voie=()) -> list[str]:
    """Les fichiers de test de CODE PRODUIT dont la différence d'une base au sommet retire ou change une ligne, ou qui sont supprimés ou renommés (reduire-gestes-auteur, D2 ; R-20261205-41 Q1), triés :
    tout fichier suivi sous tests/ ou dans un dossier /test/ que ni une entrée `juge` de tools/finish_protected.txt ni TESTS_VOISINS_JUGES_B ne couvre ; un test d'outillage n'est plus nommé. Lu dans
    `git diff --no-renames -U0` : un fichier renommé est une suppression de l'ancien chemin et un ajout du nouveau. Fermé par défaut : on ne distingue pas une assertion d'une autre ligne, toute ligne `-`
    (une modification en est une, avec un `+`) fait nommer le fichier ; seule une différence faite de lignes ajoutées n'en nomme aucun. Remplace : la lecture des seuls tests de JUGES_B. Retrait : avec la revue complète."""
    juges = [motif for motif, classe in protected_classes(repo, tip).items() if classe == "juge"]
    noms = set()
    for base in bases:
        for chemin in _chemins_changes(repo, base, tip):
            if chemin in noms or not _test_de_code_produit(chemin, juges):
                continue
            fait = _git(repo, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", base, tip, "--", chemin)   # jamais la configuration de l'utilisateur (couleur, diff externe, textconv : revue B2)
            if fait.returncode != 0:
                raise Impossible("git en échec")
            texte = fait.stdout.decode("utf-8", errors="replace")
            lignes = texte.splitlines()
            debut = next((i for i, ligne in enumerate(lignes) if ligne.startswith("@@")), len(lignes))   # l'en-tête (`---`, `+++`) précède le premier bloc : une ligne retirée « -- x » reste vue
            retiree = any(ligne.startswith("-") for ligne in lignes[debut:])
            if retiree or "\ndeleted file mode" in texte or "\nBinary files" in texte:
                noms.add(chemin)
    return sorted(noms)


# --- fonctions de service -----------------------------------------------------------------------------------------------------------------

def _non_controlable(repo, branche: str) -> str | None:
    if _commit(repo, f"refs/heads/{branche}") is None:
        return "branche locale inconnue"
    if branche == "main":
        return "branche main"
    if branche.startswith("spike/"):
        return "branche spike/*"
    if branche.startswith("lot/"):
        return "branche de train lot/* : contrôler chaque branche du train"
    return None


def check_branch(repo, branche: str, env=None) -> dict:
    """Les contrôles 19, 5, 6, 14, 16 et 20 de la branche, tous calculés, et les fichiers protégés touchés. Jamais d'exception pour un cas attendu :
    le code 3 ou 4 est dans l'enregistrement, avec `error`."""
    env = os.environ if env is None else env
    resultat = {"format": FORMAT, "branch": branche, "tip": None, "base": None, "base_local": None, "documentary": False, "r2_paths": [], "r2_causes": [], "controls": [], "mechanical_touched": [], "loosened_lists": [], "modified_tests": [],
                "a_perimeter_touched": [], "a_perimeter_closed": False, "jira_guard_touched": [], "routes_guard_touched": [], "review_guard_imports": [], "masking_content": {}, "complete_review_required": [], "masking_touched": [],
                "protected_touched": [], "protected_judges": [], "protected_sensitive": [], "exit": 0}   # masking_touched juste avant protected_touched (R-20261123-37) : protected_judges, protected_sensitive et exit se lisent par motifs adjacents, rien ne s'intercale
    try:
        _depot_lisible(repo)
        motif = _non_controlable(repo, branche)
        if motif:
            raise NonControlable(motif)
        sommet = _commit(repo, f"refs/heads/{branche}")
        origine = _base_origine(repo)
        base = _base_commune(repo, origine, sommet)
        # main local, quand il existe et diffère d'origin/main (en avance, en retard ou divergent) : le script de fin compte depuis lui ;
        # le module compte depuis les deux bases, l'union des chemins, et lit les listes aux trois révisions (décision du 2026-10-26, D10)
        principale = _commit(repo, "refs/heads/main")
        if principale is None:
            raise NonControlable("base commune avec main introuvable")   # comme le script de fin (code 3)
        base_locale = _base_commune(repo, principale, sommet) if principale != origine else None
        resultat["tip"], resultat["base"], resultat["base_local"] = sommet, base, base_locale
        bases = _union([base], [base_locale] if base_locale else [])
        modifies = _chemins_union(repo, bases, sommet)
        revs = _union([origine], [principale] if base_locale else [], [sommet])
        motifs = protected_patterns(repo, sommet)
        specification = _specification_sur_chaque_base(repo, bases, sommet)
        resultat["controls"] = [controle_19(branche, modifies, specification), controle_5(repo, branche, sommet, modifies, specification),
                                controle_6(repo, bases, sommet, revs, env),
                                _controle_14(repo, bases, sommet, _arbre(repo, sommet) or "", revs),
                                _controle_16(repo, bases, sommet, _arbre(repo, sommet) or "", revs),
                                _controle_20(repo, branche, sommet, env)]
        resultat["protected_touched"] = protected_touched(repo, bases, sommet, motifs)
        resultat["protected_judges"], resultat["protected_sensitive"] = protected_split(resultat["protected_touched"], protected_classes(repo, sommet))
        perimetre = perimetre_garde_a(repo, revs)   # D15 : calculé AVANT la voie, qui l'exclut (D2) ; l'union des trois révisions (origin/main, main local, sommet)
        resultat["a_perimeter_touched"] = sorted(c for c in modifies if c in set(perimetre["chemins"]))
        resultat["a_perimeter_closed"] = perimetre["ferme"]
        resultat["_a_perimeter_sites"] = perimetre["sites"]   # texte seulement (D14) : jamais dans le JSON (`main` retire les clés qui commencent par « _ »)
        resultat["mechanical_touched"] = voie_mecanique(resultat)   # trains-sans-auteur, D2 : la voie mécanique ; lue depuis ce résultat, jamais une copie d'un ensemble
        resultat["loosened_lists"] = sorted(set(listes_desserrees(repo, bases, sommet)) | set(predictions_desserrees(repo, bases, sommet)))   # D5
        resultat["modified_tests"] = tests_modifies(repo, bases, sommet, resultat["mechanical_touched"])   # D1, R-20261128-37 (2)
        resultat["masking_content"] = masking_content(repo, bases, sommet)   # reduire-gestes-auteur, D3 à D6 : le contenu des chemins de masquage ; liste absente partout, Impossible (code 4)
        resultat["masking_touched"] = masking_touched_de(resultat["masking_content"])   # la garde du passage automatique, D4 : le code changé et les tests dont les unités changent
        resultat["jira_guard_touched"] = garde_jira_touchee(repo, bases, sommet)   # routes-gardes-sensibles, D2 : le refus d'écriture et le filtre du projet interdit du client Jira
        resultat["routes_guard_touched"] = routes_garde_touchee(repo, bases, sommet)   # reduire-gestes-auteur, D10 : les symboles qui décident des routes
        closure = set(imports_des_gardes_revue(repo, revs))
        resultat["review_guard_imports"] = sorted(c for c in modifies if c in closure)   # D2 : les imports au chargement des trois gardes que la branche change
        resultat["complete_review_required"] = revue_complete_requise(resultat)   # D4 : lu après les champs qu'elle lit (périmètre (A), sensibles, masquage, tests modifiés)
        # workflow-pruning : la route R2, ses causes de retour et la branche documentaire, calculées ici une fois (E-D2, E-D11) ; le train lit ces champs, il ne les recalcule pas
        resultat["r2_paths"] = chemins_r2(repo, bases, sommet, modifies)
        resultat["r2_causes"] = causes_de_retour(repo, bases, sommet, modifies)
        verdict_6 = next((c["verdict"] for c in resultat["controls"] if c["id"] == "6"), None)
        resultat["documentary"] = branche_documentaire(modifies, resultat["masking_touched"], resultat["protected_touched"], verdict_6)
        resultat["exit"] = 1 if any(c["verdict"] == "refused" for c in resultat["controls"]) else 0
    except NonControlable as e:
        resultat.update(exit=3, error=f"branche non contrôlable : {e}")
    except Impossible as e:
        resultat.update(exit=4, error=f"calcul impossible ({e})")
    return resultat


def check_tree_14(repo, tree: str) -> dict:
    """Le contrôle 14 pour un arbre : chemins changés depuis origin/main, ligne de pmzilla-dbtest-ok pour cet arbre."""
    resultat = {"format": FORMAT, "tree": tree, "controls": [], "exit": 0}
    try:
        _depot_lisible(repo)
        origine = _base_origine(repo)
        arbre = _arbre(repo, tree)
        if arbre is None:
            raise Impossible("git en échec")
        resultat["tree"] = arbre
        resultat["controls"] = [_controle_14(repo, [origine], arbre, arbre, (origine, arbre))]
        resultat["exit"] = 1 if resultat["controls"][0]["verdict"] == "refused" else 0
    except Impossible as e:
        resultat.update(exit=4, error=f"calcul impossible ({e})")
    return resultat


def check_tree(repo, tree: str, env=None) -> dict:
    """Les contrôles 14, 16 puis 6 pour un arbre : chemins changés depuis origin/main, ligne de pmzilla-dbtest-ok puis de pmzilla-e2e-ok pour cet arbre
    (finish-e2e-proof-shared, D8), puis le jeu d'essai validant par empreinte des fichiers évalués calculée sur l'arbre (finish-single-b3-b6, B6, D19 :
    même fonction que pour une branche, l'arbre à la place du sommet, origin/main pour base). check_tree_14 reste, inchangée, pour ses appelants."""
    env = os.environ if env is None else env
    resultat = {"format": FORMAT, "tree": tree, "controls": [], "exit": 0}
    try:
        _depot_lisible(repo)
        origine = _base_origine(repo)
        arbre = _arbre(repo, tree)
        if arbre is None:
            raise Impossible("git en échec")
        resultat["tree"] = arbre
        revs = (origine, arbre)
        resultat["controls"] = [_controle_14(repo, [origine], arbre, arbre, revs), _controle_16(repo, [origine], arbre, arbre, revs),
                                controle_6(repo, [origine], arbre, revs, env)]
        resultat["exit"] = 1 if any(c["verdict"] == "refused" for c in resultat["controls"]) else 0
    except Impossible as e:
        resultat.update(exit=4, error=f"calcul impossible ({e})")
    return resultat


def protected_report(repo) -> dict:
    """Les motifs effectifs de l'outillage protégé et les fichiers protégés que la branche courante touche."""
    resultat = {"format": FORMAT, "patterns": [], "touched": [], "exit": 0}
    try:
        _depot_lisible(repo)
        origine = _base_origine(repo)
        resultat["patterns"] = protected_patterns(repo, "HEAD")
        sommet = _commit(repo, "HEAD")
        if sommet is None:
            raise Impossible("base commune introuvable")
        base = _base_commune(repo, origine, sommet)
        principale = _commit(repo, "refs/heads/main")   # les deux bases comme protected_touched de check_branch (D10)
        base_locale = _base_commune(repo, principale, sommet) if principale is not None and principale != origine else None
        resultat["touched"] = protected_touched(repo, _union([base], [base_locale] if base_locale else []), sommet, resultat["patterns"])
    except Impossible as e:
        resultat.update(exit=4, error=f"calcul impossible ({e})")
    return resultat


# --- le train de l'auteur et la politique automatique (autonomous-trains-merge, design D2 et D7) ---------------------------------------------

# Les deux ensembles de chemins de la voie mécanique (change runner-mechanical-proof, T3, design D1 ; R-20261118-20, R-20261118-24 Q7, R-20261118-25 (11)). Seul endroit où ils sont
# écrits : aucun autre outil n'en garde une copie (un test de tests/finish_checks/ le lit). Jamais lus dans la branche jugée, ni dans un argument ni dans une variable.
#   - CHEMINS_ADMIS : la voie mécanique (les trois chemins qui ont un témoin, un compte et un passage M) ; une branche dont les chemins d'outillage touchés sont tous là n'est plus
#     un train de l'auteur pour cette raison seule : l'attestation de la preuve mécanique (`preuve-mecanique-absente`) et la revue `faite` au sommet décident.
#   - CHEMINS_RESERVES : l'outillage de fin que aucun témoin ne peut juger ; une branche qui en touchait un était un train de l'auteur, quelle que soit son attestation. Il reprenait l'ancienne
#     constante OUTILLAGE_RESERVE de C2 de session-gestures-transfer (R-20261118-11 (3)). Il est VIDE depuis E3 (D10 de l'essai jetable ; R-20261118-24 Q7 et Q10, R-20261118-25 (11)) :
#     l'essai jetable (retiré avec le train) couvrait ces neuf chemins. La constante reste pour ses lecteurs.
# Remplace : OUTILLAGE_RESERVE (C2). Retrait : l'ensemble réservé a été vidé par E3 ; la constante vide reste tant que ses lecteurs existent.
# --- route R2 après la délégation de l'atelier de .claude/ (change workflow-pruning, design E-D11 ; R-20261204-09) ------------------------------------------------------------
# La route R2 est celle de la question de l'auteur : .claude/ hors agents/, commands/ et skills/ (réglages, deny/, quarantaine/), tout CLAUDE.md, la section de protection de mothra/CLAUDE.md et les fichiers
# évalués des postures (contrôle 6 applicable). UNE seule règle de chemin, appelée par route_r2, train_de_l_auteur, l'admission du train (champ r2_paths) et la décision : aucune copie ailleurs.
# Remplace : « .claude/ et tout CLAUDE.md sont la route R2 » (change autonomous-trains-merge, D2). Retrait : sur la décision de l'auteur, ou au partage de CLAUDE.md entre produit et atelier (R-20261204-09 (2)).
# Règle unique après la mise à jour du coordinateur (revue adverse) : sont de la route R2 les CLAUDE.md (racine et sous-dossiers, mothra/CLAUDE.md ENTIER : aucune section déléguée), .claude/settings*.json, .claude/deny/,
# .claude/quarantaine/, les skills .claude/skills/pmzilla-*, .claude/agents/pmzilla-critic.md et les fichiers évalués des postures (contrôle 6). Le reste de .claude/ (commandes, autres agents, skills BMAD et tiers) est
# l'atelier délégué : le train ordinaire, avec une revue Opus complète au sommet exact.
RACINES_DOCUMENTAIRES = ("openspec/", "docs/", "_bmad-output/")
CAUSE_ATELIER = "atelier .claude/ délégué : revue Opus complète requise"



def route_r2(chemins, verdict_6) -> bool:
    """Un train est de la route R2 quand sa différence change un chemin de la route (chemin_r2) ou que le contrôle 6 de l'arbre du train n'est pas « exempt » (fichiers évalués changés : même lecture que le contrôle 6) ;
    un verdict inconnu ou une liste illisible est la route R2 (le doute garde la question). Pure : le verdict est celui que l'appelant a déjà lu, jamais recalculé ici."""
    try:
        return verdict_6 != "exempt" or any(chemin_r2(c) for c in chemins)
    except TypeError:
        return True


def chemins_r2(repo, bases: list[str], tip: str, chemins: list[str]) -> list[str]:
    """Les chemins de la route R2 parmi ceux d'une différence, triés (chemin_r2 pour tous). Le dépôt et les bases sont gardés pour les appelants ; rien n'est lu ni écrit."""
    return sorted({c for c in chemins if chemin_r2(c)})


def chemins_atelier(repo, bases: list[str], tip: str, chemins: list[str]) -> list[str]:
    """Les chemins de l'atelier délégué (le reste de .claude/ hors route R2), triés : ceux que la revue Opus complète au sommet exact libère hors route R2."""
    return sorted(c for c in chemins if c.startswith(".claude/") and not chemin_r2(c))



def branche_documentaire(modifies, masquage, protegees, verdict_6) -> bool:
    """Une branche documentaire (design E-D2 ; R-20261204-22, Q4) : ses chemins changés ne sont pas vides et tous sous openspec/, docs/ ou _bmad-output/, aucun n'est un chemin de masquage, d'outillage protégé ni un
    chemin qui rend le contrôle 6 applicable. Une liste illisible (None, ou le verdict du contrôle 6 inconnu) donne faux. Pure ; plus large que la porte légère (qui exclut docs/) à dessein : la porte légère décide quelles
    suites tournent, cette règle seulement qui peut accompagner une branche d'outillage de fin, et la porte complète tourne sur ce train. Le train lit le champ, il ne le recalcule jamais."""
    if not isinstance(modifies, list) or not isinstance(masquage, list) or not isinstance(protegees, list) or verdict_6 not in ("pass", "exempt"):
        return False
    return bool(modifies) and not masquage and not protegees and verdict_6 == "exempt" and all(isinstance(c, str) and c.startswith(RACINES_DOCUMENTAIRES) for c in modifies)


CHEMINS_ADMIS = frozenset(("tests/run_all.sh", "ci/passage.sh", "tools/preuve_arbre.py"))
CHEMINS_RESERVES = frozenset()   # vide depuis E3 (D10)
CHEMINS_SANS_ATTESTATION = frozenset(("tools/finish_checks.py", "tools/preuve_mecanique.py", "tools/finish_protected.txt"))   # aucune ligne `tenue` pour ces chemins gardés (D3c du retrait de l'ancien) ; lu par tools/preuve_mecanique.py
ATTESTATIONS = "preuves-mecaniques"   # le fichier `ci/preuves-mecaniques` du dossier de données : écrit par tools/preuve_mecanique.py seul, lu ici (D6)


def train_de_l_auteur(rec) -> bool:
    """La fonction UNIQUE qui dit qu'une branche est un train de l'auteur (D2) : vraie quand `raisons_train_de_l_auteur` en donne une. Depuis reduire-gestes-auteur (D1, D10 ; R-20261205-35 (1), R-20261205-41),
    hors de la route R2 le train de l'auteur ne garde que les données réelles et les symboles qui décident des routes : la garantie du masquage (la porte du masquage comprise, un déplacement sous l'oracle
    compris), une prédiction de masquage desserrée, la garde d'écriture Jira, un symbole de GARDE_ROUTES changé, et les doutes (enregistrement illisible, périmètre (A) non calculable) ; la route R2 (`chemin_r2` :
    CLAUDE.md à toute profondeur, .claude/settings*.json, deny, quarantaine, skills pmzilla-*, l'agent critique, FICHIERS_R2) et le contrôle 6 applicable aussi. Un fichier `juge` hors route R2, un chemin du runner
    ou de la preuve et une liste d'outillage desserrée ne sont plus des raisons : la voie mécanique (`voie_mecanique`) et la preuve seule les jugent. `rec` est l'enregistrement de `check_branch` (le JSON de `branch`) ;
    la clé facultative `claude_paths` y ajoute les chemins de .claude/, de CLAUDE.md et de la garantie du masquage que l'appelant a lus dans la différence. Un enregistrement incomplet ou illisible est un train de
    l'auteur (le doute refuse). Aucun appelant n'en garde de copie.
    Remplace : « tout fichier juge hors de JUGES_B est un train de l'auteur », « une liste desserrée est un train de l'auteur » et « le runner touché hors de la voie en est un ». Retrait : sur la décision de l'auteur seule."""
    return bool(raisons_train_de_l_auteur(rec))


def raisons_train_de_l_auteur(rec) -> list[tuple[str, str]]:
    """Les raisons pour lesquelles une branche est un train de l'auteur (design E-D11 et N-D5 de workflow-pruning ; reduire-gestes-auteur D1, D10), chacune (genre, texte), dans l'ordre des lectures de `train_de_l_auteur` :
    le genre « r2 » est la route R2 (un chemin de la route R2, un fichier évalué des postures, une cause de retour), le genre « autre » toute autre raison (données réelles, garde des routes, doute). Vide : pas un train
    de l'auteur. Pure : la fonction UNIQUE derrière `train_de_l_auteur` (jamais une seconde copie de la règle). Un enregistrement incomplet ou illisible donne une raison « autre » (le doute refuse)."""
    raisons: list[tuple[str, str]] = []
    illisible = [("autre", "enregistrement illisible")]
    try:
        juges = rec["protected_judges"]
        if not isinstance(juges, list):   # un enregistrement mal formé reste un train de l'auteur
            return raisons + illisible
        # le périmètre (A) calculé ne fait pas un train de l'auteur ; il reste lu ici pour deux doutes (champ absent ou mal formé, périmètre non calculable avec une voie non vide)
        touches = rec.get("a_perimeter_touched")
        ferme = rec.get("a_perimeter_closed")
        if not isinstance(touches, list) or not all(isinstance(c, str) for c in touches) or not isinstance(ferme, bool):
            return raisons + [("autre", "périmètre (A) non calculable")]
        # la route R2 : les chemins protégés (mothra/CLAUDE.md n'y est lu que par sa section, portée par `claude_paths`), les chemins que l'appelant a lus dans la différence, et les causes de retour (E-D11 (3), (4))
        chemins = list(rec["protected_touched"]) + list(rec.get("claude_paths", []))
        if any(chemin_r2(c) for c in chemins):
            raisons.append(("r2", "chemin de la route R2"))
        retour = rec.get("r2_causes", [])
        if not isinstance(retour, list) or retour:
            raisons.append(("r2", "cause de retour à la route R2"))
        # D1 : la garantie du masquage et les migrations (lues sur les chemins changés ; la porte du masquage et l'oracle compris, par chemin) ; une prédiction de masquage desserrée.
        # Une liste d'outillage desserrée n'est plus une raison (R-20261205-41 Q1) ; un champ mal formé est un doute.
        if any(couvert(c, list(GARANTIE_MASQUAGE)) for c in chemins):
            raisons.append(("autre", "garantie du masquage"))
        valeur = rec.get("loosened_lists", [])
        if not isinstance(valeur, list):
            raisons.append(("autre", "enregistrement illisible"))
        elif any(isinstance(v, str) and v.startswith("prediction-masquage:") for v in valeur):
            raisons.append(("autre", "prédiction de masquage desserrée"))
        if not isinstance(rec.get("modified_tests", []), list):
            raisons.append(("autre", "enregistrement illisible"))
        # le refus d'écriture du client Jira et le filtre du projet interdit (`jira_guard_touched`) restent le train de l'auteur ; absent ou mal formé : un doute (vrai)
        garde = rec.get("jira_guard_touched")
        if not isinstance(garde, list):
            raisons.append(("autre", "enregistrement illisible"))
        elif garde:
            raisons.append(("autre", "garde d'écriture Jira"))
        # D10 : les symboles qui décident des routes (`routes_guard_touched`) ; absent ou mal formé : un doute (vrai)
        routes = rec.get("routes_guard_touched")
        if not isinstance(routes, list):
            raisons.append(("autre", "enregistrement illisible"))
        elif routes:
            raisons.append(("autre", "garde des routes (R2, masquage)"))
        # le périmètre non calculable (`a_perimeter_closed`) avec une voie non vide (`mechanical_touched`) reste un doute : vrai.
        if ferme:
            voie = rec.get("mechanical_touched")
            if not isinstance(voie, list) or voie:
                raisons.append(("autre", "périmètre (A) non calculable"))
        verdicts = {c["id"]: c["verdict"] for c in rec["controls"]}
        if verdicts["6"] != "exempt":
            raisons.append(("r2", "fichiers évalués des postures (contrôle 6)"))
        return raisons
    except (KeyError, TypeError, AttributeError):
        return raisons + illisible



# reduire-gestes-auteur, D2 (R-20261205-41 Q1) : les trois gardes dont le changement exige une revue Opus complète au sommet exact (garde de session, garde npm, gardes de noms), étendues par leurs imports
# au chargement (`imports_des_gardes_revue`). Un tuple littéral : un élément retiré est un desserrement (`listes_desserrees`) et un symbole de GARDE_ROUTES. Remplace : la revue pour tout le périmètre (A). Retrait : sur la décision de l'auteur seule.
GARDES_REVUE_OPUS = ("tools/garde_session.py", "tools/npm_guard.py", "tools/sensitive_names.py", "tools/commit_names_scan.py")

# Change routes-gardes-sensibles (D2 ; R-20261201-11 (5), R-20261201-12 (2), R-20261201-14). La garde d'écriture du client Jira : les symboles de tête de tools/history_jira.py qui portent le refus d'écriture (la liste des
# lectures permises et ses contrôles) et le filtre du projet interdit (la garde du périmètre, le filtrage des réponses, le remplacement des références, la lecture des réglages de la garde, la classe cliente qui les appelle),
# plus, ajoutés par l'auteur, ce qui protège le jeton et l'adresse de Jira. 42 symboles, validés par l'auteur le 2026-12-01 (R-20261201-14), dans cet ordre. Un tuple littéral : `garde_jira_touchee` le lit par `ast` ;
# tout changement de cette liste ou d'un de ces symboles est un train de l'auteur. Remplace : « tout outil `sensible` est un train de l'auteur » pour ce seul garde. Retrait : sur la décision de l'auteur seule.
GARDE_JIRA = (
    "tools/history_jira.py::CLE_TICKET",
    "tools/history_jira.py::LECTURES",
    "tools/history_jira.py::NATURES",
    "tools/history_jira.py::_LECTURES",
    "tools/history_jira.py::_CLE_TICKET",
    "tools/history_jira.py::OPTIONS_PERMISES",
    "tools/history_jira.py::VERBES_HTTP",
    "tools/history_jira.py::CODE_REFUS",
    "tools/history_jira.py::CODE_PERIMETRE",
    "tools/history_jira.py::RequeteRefusee",
    "tools/history_jira.py::RequeteHorsPerimetre",
    "tools/history_jira.py::lectures_autorisees",
    "tools/history_jira.py::_chemin_sain",
    "tools/history_jira.py::verifier_requete",
    "tools/history_jira.py::_NOM_PROJET",
    "tools/history_jira.py::_NOM_CLE",
    "tools/history_jira.py::_TETE",
    "tools/history_jira.py::_ET_GROUPE",
    "tools/history_jira.py::_ORDRE",
    "tools/history_jira.py::_MOTS",
    "tools/history_jira.py::_projet_de",
    "tools/history_jira.py::_bas",
    "tools/history_jira.py::_verifier_cle",
    "tools/history_jira.py::_fin_du_groupe",
    "tools/history_jira.py::verifier_perimetre",
    "tools/history_jira.py::_interdit",
    "tools/history_jira.py::_reduit",
    "tools/history_jira.py::filtrer_recherche",
    "tools/history_jira.py::MARQUEUR_REFUSE",
    "tools/history_jira.py::remplacer_references",
    "tools/history_jira.py::ReponseFiltree",
    "tools/history_jira.py::_liste_de_cles",
    "tools/history_jira.py::reglages_garde",
    "tools/history_jira.py::Client",
    "tools/history_jira.py::construire_client",
    "tools/history_jira.py::recherche_versions",
    "tools/history_jira.py::reference_des_versions",
    "tools/history_jira.py::verifier_url",
    "tools/history_jira.py::API_ATLASSIAN",
    "tools/history_jira.py::identifiant_cloud",
    "tools/history_jira.py::lire_jeton",
    "tools/history_jira.py::sonder",
)
# Les trois fichiers de test qui jugent cette garde (lecture seule, projets refusés, filtrage, accès unique) : une assertion retirée ou changée, ou un fichier supprimé ou renommé, est un train de l'auteur.
# Un élément retiré est un desserrement (D5), un élément ajouté est plus strict. Remplace : rien. Retrait : sur la décision de l'auteur seule.
TESTS_GARDE_JIRA = ("tests/history_jira/test_lecture_seule.py", "tests/export_jira_api/test_lecture_seule.py", "tests/story_quality/test_lecture_seule.py")
# La définition d'un « module réseau » posée par la session (D2) : les modules par lesquels un outil pourrait joindre Jira sans le client. Un élément retiré est un desserrement, un élément ajouté est plus strict ;
# la revue Opus complète donne la raison de chaque changement (D6, point 4). Remplace : rien. Retrait : sur la décision de l'auteur seule.
MODULES_HTTP = ("requests", "urllib.request", "urllib3", "http.client", "httpx", "aiohttp", "socket")


def _portees_de_tete(texte: str):
    """{symbole : (première ligne, dernière ligne)} des symboles de tête du texte (décorateurs compris : fonctions, classes, affectations simples ou annotées, cibles de tuple), lus par `ast` ; None quand le
    texte ne s'analyse pas. Pure."""
    import ast
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    portees = {}
    for noeud in arbre.body:
        noms = []
        debut = noeud.lineno
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            noms = [noeud.name]
            debut = min([noeud.lineno] + [d.lineno for d in noeud.decorator_list])
        elif isinstance(noeud, ast.Assign):
            cibles = list(noeud.targets)
            while cibles:
                c = cibles.pop()
                if isinstance(c, ast.Name):
                    noms.append(c.id)
                elif isinstance(c, (ast.Tuple, ast.List)):
                    cibles.extend(c.elts)
        elif isinstance(noeud, ast.AnnAssign) and isinstance(noeud.target, ast.Name):
            noms = [noeud.target.id]
        for nom in noms:
            portees[nom] = (debut, noeud.end_lineno or noeud.lineno)
    return portees


_BLOC_DIFF = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)


def _blocs_du_diff(repo, base: str, tip: str, chemin: str) -> tuple[list[tuple[int, int, int, int]], str]:
    """(blocs, texte) de `git diff -U0 --no-renames` d'un chemin entre une base et le sommet : chaque bloc est (début ancien, longueur ancienne, début nouveau, longueur nouvelle) ; le texte brut sert à lire les
    suppressions de fichier. Jamais la configuration de l'utilisateur (couleur, diff externe, textconv). Git en échec : Impossible."""
    fait = _git(repo, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", base, tip, "--", chemin)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    texte = fait.stdout.decode("utf-8", errors="replace")
    blocs = [(int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1), int(m.group(3)), int(m.group(4) if m.group(4) is not None else 1)) for m in _BLOC_DIFF.finditer(texte)]
    return blocs, texte


def _se_touchent(debut: int, longueur: int, portee: tuple[int, int]) -> bool:
    """Un bloc de `longueur` lignes à partir de `debut` rencontre la portée (première, dernière) ; une longueur nulle (suppression ou insertion pure) se lit comme l'espace après la ligne `debut` : elle rencontre la
    portée quand elle tombe strictement à l'intérieur."""
    premiere, derniere = portee
    if longueur == 0:
        return premiere <= debut < derniere
    return debut <= derniere and debut + longueur - 1 >= premiere


def _tuple_litteral(texte: str | None, nom: str):
    """La liste ordonnée des chaînes du tuple littéral `nom` affecté en tête du texte, lue par `ast` ; None quand le texte est absent, ne s'analyse pas ou n'affecte pas le nom par un tuple littéral de chaînes."""
    import ast
    if texte is None:
        return None
    try:
        arbre = ast.parse(texte)
        for noeud in arbre.body:
            if isinstance(noeud, ast.Assign) and len(noeud.targets) == 1 and isinstance(noeud.targets[0], ast.Name) and noeud.targets[0].id == nom:
                valeur = ast.literal_eval(noeud.value)
                if isinstance(valeur, tuple) and all(isinstance(e, str) for e in valeur):
                    return list(valeur)
                return None
    except (SyntaxError, ValueError, TypeError, MemoryError, RecursionError):
        return None
    return None


def _imports_reseau_ajoutes(texte: str, lignes_ajoutees: set[int]) -> list[str] | None:
    """Les éléments de MODULES_HTTP qu'une ligne ajoutée importe dans le texte (`import m`, `import m.x`, `from m import …`, `from m.x import …`, `from urllib import request`, `importlib.import_module("m")`, `__import__("m")`),
    triés ; None quand le texte ne s'analyse pas (le doute refuse). Un import dynamique à nom non littéral n'est pas un module nommé : il n'est pas compté ici (la revue Opus complète le porte)."""
    import ast
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    modules_importlib, fonctions = _noms_importlib(arbre)
    trouves = set()

    def retenir(nom: str):
        for m in MODULES_HTTP:
            if nom == m or nom.startswith(m + "."):
                trouves.add(m)

    for noeud in ast.walk(arbre):
        debut = getattr(noeud, "lineno", None)
        if debut is None:
            continue
        fin = getattr(noeud, "end_lineno", None) or debut
        if not any(debut <= n <= fin for n in lignes_ajoutees):
            continue
        if isinstance(noeud, ast.Import):
            for a in noeud.names:
                retenir(a.name)
        elif isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module:
            retenir(noeud.module)
            for a in noeud.names:
                retenir(noeud.module + "." + a.name)
        else:
            appel = _appel_dynamique(noeud, modules_importlib, fonctions)
            if appel is not None and appel[0] == "litteral":
                retenir(appel[1])
    return sorted(trouves)


def garde_jira_touchee(repo, bases: list[str], tip: str) -> list[str]:
    """Le champ `jira_guard_touched` de `branch --json` (routes-gardes-sensibles, D2 ; R-20261201-12 (3)) : la liste triée de chaînes `<chemin>::<symbole>` (un symbole de GARDE_JIRA dont une ligne change entre une base et
    le sommet, à l'ancien comme au nouvel emplacement ; un symbole absent à l'une des deux révisions, un fichier supprimé ou qui ne s'analyse pas les donnent tous : le doute refuse), `<chemin>::import:<module>`
    (une ligne ajoutée qui importe un module de MODULES_HTTP dans un fichier Python suivi hors de tests/, `.claude/skills/*.py` compris ; `::import:?` quand le fichier ne s'analyse pas au sommet), `<chemin>` (un fichier de
    TESTS_GARDE_JIRA dont une ligne est retirée ou changée, ou qui est supprimé ou renommé ; une ligne ajoutée seule ne donne rien) et `tools/finish_checks.py::GARDE_JIRA` (le contenu de GARDE_JIRA change entre une base
    et le sommet). Union sur les bases. Limite déclarée (D2) : une écriture vers Jira par un chemin que ni les symboles ni un import ajouté ne révèlent (un sous-processus, un module déjà importé ailleurs) n'est pas vue ;
    la barrière est la revue Opus complète au sommet exact. Remplace : « tout outil `sensible` est un train de l'auteur » pour ce seul garde. Retrait : sur la décision de l'auteur seule."""
    elements = set()
    fichiers_garde = sorted({e.split("::", 1)[0] for e in GARDE_JIRA})
    for base in bases:
        changes = _chemins_changes(repo, base, tip)
        for fichier in fichiers_garde:
            if fichier not in changes:
                continue
            symboles = [e.split("::", 1)[1] for e in GARDE_JIRA if e.split("::", 1)[0] == fichier]
            avant, apres = _afficher(repo, base, fichier), _afficher(repo, tip, fichier)
            portees_avant = _portees_de_tete(avant) if avant is not None else None
            portees_apres = _portees_de_tete(apres) if apres is not None else None
            blocs, _ = _blocs_du_diff(repo, base, tip, fichier)
            for symbole in symboles:
                element = f"{fichier}::{symbole}"
                if portees_avant is None or portees_apres is None or symbole not in portees_avant or symbole not in portees_apres:
                    elements.add(element)   # absent, supprimé ou illisible : le doute refuse
                    continue
                if any(_se_touchent(da, la, portees_avant[symbole]) or _se_touchent(dn, ln, portees_apres[symbole]) for da, la, dn, ln in blocs):
                    elements.add(element)
        for chemin in changes:
            if chemin.endswith(".py") and not chemin.startswith("tests/"):
                apres = _afficher(repo, tip, chemin)
                if apres is None:
                    continue   # supprimé : aucun import ajouté
                blocs, _ = _blocs_du_diff(repo, base, tip, chemin)
                ajoutees = {n for _, _, dn, ln in blocs for n in range(dn, dn + ln)}
                if not ajoutees:
                    continue
                modules = _imports_reseau_ajoutes(apres, ajoutees)
                if modules is None:
                    elements.add(f"{chemin}::import:?")
                else:
                    elements.update(f"{chemin}::import:{m}" for m in modules)
        for chemin in TESTS_GARDE_JIRA:
            if chemin in changes:
                blocs, texte = _blocs_du_diff(repo, base, tip, chemin)
                lignes = texte.splitlines()
                debut = next((i for i, ligne in enumerate(lignes) if ligne.startswith("@@")), len(lignes))
                if any(ligne.startswith("-") for ligne in lignes[debut:]) or "\ndeleted file mode" in texte or "\nBinary files" in texte:
                    elements.add(chemin)
        if FICHIER_DES_ENSEMBLES in changes:
            if _tuple_litteral(_afficher(repo, base, FICHIER_DES_ENSEMBLES), "GARDE_JIRA") != _tuple_litteral(_afficher(repo, tip, FICHIER_DES_ENSEMBLES), "GARDE_JIRA"):
                elements.add(f"{FICHIER_DES_ENSEMBLES}::GARDE_JIRA")
    return sorted(elements)


def routes_garde_touchee(repo, bases: list[str], tip: str) -> list[str]:
    """Le champ `routes_guard_touched` de `branch --json` (reduire-gestes-auteur, D10) : la liste triée de chaînes `<chemin>::<symbole>` des symboles de GARDE_ROUTES dont une ligne change entre une base et le sommet
    (à l'ancien comme au nouvel emplacement ; un symbole absent à l'une des deux révisions, ou un fichier qui ne s'analyse pas, les donnent tous : le doute refuse) et `tools/causes_r2.py::GARDE_ROUTES`
    quand le contenu du tuple change. Union sur les bases. Lue par `ast`, le module de la branche n'est jamais importé. Remplace : rien. Retrait : sur la décision de l'auteur seule."""
    elements = set()
    fichiers_garde = sorted({e.split("::", 1)[0] for e in GARDE_ROUTES})
    for base in bases:
        changes = _chemins_changes(repo, base, tip)
        for fichier in fichiers_garde:
            if fichier not in changes:
                continue
            symboles = [e.split("::", 1)[1] for e in GARDE_ROUTES if e.split("::", 1)[0] == fichier]
            avant, apres = _afficher(repo, base, fichier), _afficher(repo, tip, fichier)
            portees_avant = _portees_de_tete(avant) if avant is not None else None
            portees_apres = _portees_de_tete(apres) if apres is not None else None
            blocs, _ = _blocs_du_diff(repo, base, tip, fichier)
            for symbole in symboles:
                element = f"{fichier}::{symbole}"
                if portees_avant is None or portees_apres is None or symbole not in portees_avant or symbole not in portees_apres:
                    elements.add(element)   # absent, supprimé ou illisible : le doute refuse
                    continue
                if any(_se_touchent(da, la, portees_avant[symbole]) or _se_touchent(dn, ln, portees_apres[symbole]) for da, la, dn, ln in blocs):
                    elements.add(element)
        if FICHIER_DES_ENSEMBLES in changes:   # G2 : une liaison, dans ce module, d'un nom que tools/causes_r2.py porte affaiblit la route R2 sans toucher un symbole listé
            for nom in sorted(_liaisons_nouvelles(repo, base, tip)):
                elements.add(f"{FICHIER_DES_ENSEMBLES}::{nom}")
        if FICHIER_DES_ROUTES in changes:
            if _tuple_litteral(_afficher(repo, base, FICHIER_DES_ROUTES), "GARDE_ROUTES") != _tuple_litteral(_afficher(repo, tip, FICHIER_DES_ROUTES), "GARDE_ROUTES"):
                elements.add(f"{FICHIER_DES_ROUTES}::GARDE_ROUTES")
    return sorted(elements)


def _imports_au_chargement(texte: str) -> set[str] | None:
    """Les premiers noms des modules qu'un texte Python importe au chargement : les instructions de tête, y compris sous un `if`, un `try` ou un `with` de tête, mais ni le corps d'une fonction ni celui d'une
    classe. None quand le texte ne s'analyse pas. Pure."""
    import ast
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    noms: set[str] = set()
    a_voir = list(arbre.body)
    while a_voir:
        noeud = a_voir.pop()
        if isinstance(noeud, ast.Import):
            noms.update(a.name.split(".")[0] for a in noeud.names)
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
            noms.add(noeud.module.split(".")[0])
        elif isinstance(noeud, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
            for champ in ("body", "orelse", "finalbody"):
                a_voir.extend(getattr(noeud, champ, []))
            for gestionnaire in getattr(noeud, "handlers", []):
                a_voir.extend(gestionnaire.body)
    return noms


def imports_des_gardes_revue(repo, revs: list[str]) -> list[str]:
    """Les fichiers `tools/<module>.py` que les trois gardes de GARDES_REVUE_OPUS importent au chargement, de proche en proche, à chacune des révisions (union), hors les gardes elles-mêmes ; triés. Un fichier qui ne
    s'analyse pas n'ajoute rien. Les imports faits dans le corps d'une fonction (le journal des refus, importé après le verdict) n'en font pas partie. Remplace : rien. Retrait : avec GARDES_REVUE_OPUS."""
    trouves: set[str] = set()
    for rev in revs:
        fait = _git(repo, "ls-tree", "-r", "--name-only", rev)
        if fait.returncode != 0:
            raise Impossible("git en échec")
        suivis = set(fait.stdout.decode("utf-8", errors="replace").splitlines())
        a_voir = [c for c in GARDES_REVUE_OPUS if c in suivis]
        vus = set(a_voir)
        while a_voir:
            chemin = a_voir.pop()
            noms = _imports_au_chargement(_afficher(repo, rev, chemin) or "")
            for nom in sorted(noms or ()):
                voisin = f"tools/{nom}.py"
                if voisin in suivis and voisin not in vus:
                    vus.add(voisin)
                    a_voir.append(voisin)
        trouves |= vus - set(GARDES_REVUE_OPUS)
    return sorted(trouves)


def revue_complete_requise(rec) -> list[str]:
    """Les causes pour lesquelles une revue Opus complète au sommet exact est exigée (reduire-gestes-auteur, D2 ; R-20261205-41 Q1), triées : `a` (un chemin de `a_perimeter_touched` est une des trois gardes de
    GARDES_REVUE_OPUS ou un de leurs imports au chargement, champ `review_guard_imports`), `sensible` (un chemin de `protected_sensitive` que la liste de masquage ne couvre pas, que la porte du masquage juge),
    `tests-modifies` (`modified_tests` non vide : un test de code produit). Aucune cause pour une liste d'outillage desserrée ni pour un autre chemin du périmètre (A). Pure ; un champ absent ou mal formé donne
    les trois causes (le doute exige la revue), sauf `review_guard_imports` absent, lu vide (l'enregistrement réduit des appelants). Lue par `branch --json` (champ `complete_review_required`) et par la politique.
    Remplace : la cause `a` pour tout le périmètre (A) (routes-gardes-sensibles, D4). Retrait : avec la revue complète, sur la décision de l'auteur."""
    toutes = ["a", "sensible", "tests-modifies"]
    try:
        perimetre, sensibles, masquage, tests = rec["a_perimeter_touched"], rec["protected_sensitive"], rec["masking_touched"], rec["modified_tests"]
        imports = rec.get("review_guard_imports", [])
        if not all(isinstance(v, list) for v in (perimetre, sensibles, masquage, tests, imports)):
            return toutes
        gardes = set(GARDES_REVUE_OPUS) | set(imports)
        causes = []
        if any(c in gardes for c in perimetre):
            causes.append("a")
        if any(c not in masquage for c in sensibles):
            causes.append("sensible")
        if tests:
            causes.append("tests-modifies")
        return causes
    except (KeyError, TypeError):
        return toutes


def voie_mecanique(rec) -> list[str]:
    """La voie mécanique d'une branche (reduire-gestes-auteur, D1) : tout chemin `juge` de `protected_judges` qui n'est ni de la route R2 ni de l'atelier délégué, les chemins du runner et de la preuve
    ceux du périmètre (A) calculé (`a_perimeter_touched`), triés, jugés par la preuve seule ; une liste non vide fait de la branche une branche de la voie. Pure ; un enregistrement
    mal formé donne une voie vide (le doute n'ouvre jamais la voie ). Aucune liste fermée : `JUGES_B` est retirée. Remplace : « un chemin `juge` couvert par JUGES_B
    ou l'ensemble admissible ». Retrait : voir `train_de_l_auteur`."""
    try:
        juges = rec["protected_judges"]
        perimetre = rec["a_perimeter_touched"]
        if not isinstance(perimetre, list) or not all(isinstance(c, str) for c in perimetre) or not isinstance(juges, list):
            return []
        return sorted({c for c in juges if not chemin_r2(c) and not chemin_atelier(c)} | set(perimetre))
    except (KeyError, TypeError):
        return []


def copies_figees_a_jour(repo, tip: str, dossier) -> tuple[bool, str]:
    """(à jour, motif) : vrai quand le SHA-256 de chaque fichier de tools/outils_figes/liste.txt au sommet égale sa ligne de `empreintes.sha256` du dossier des outils figés (reduire-gestes-auteur, D15 ;
    R-20261205-45 G2) ; faux, avec le motif, pour une empreinte qui diffère, un relevé absent, illisible ou incomplet, ou une liste illisible (le doute garde la question). Lecture seule."""
    import hashlib
    liste = _afficher(repo, tip, "tools/outils_figes/liste.txt")
    if liste is None:
        return False, "liste des fichiers figés illisible"
    try:
        texte = (Path(dossier) / "empreintes.sha256").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False, "relevé des empreintes absent ou illisible"
    releve = {}
    for ligne in texte.splitlines():
        champs = ligne.split(None, 1)
        if len(champs) == 2 and re.fullmatch(r"[0-9a-f]{64}", champs[0]):
            releve[champs[1].strip()] = champs[0]
    for ligne in liste.splitlines():
        if not ligne.strip() or ligne.startswith("#"):
            continue
        genre, _, chemin = ligne.partition(" ")
        if genre not in ("E", "C") or not chemin or chemin.startswith("/") or ".." in chemin or " " in chemin:
            return False, "ligne refusée dans la liste"
        source, relatif = (f"tools/outils_figes/{chemin}", chemin) if genre == "E" else (chemin, f"copie/{chemin}")
        fait = _git(repo, "show", f"{tip}:{source}")
        if fait.returncode != 0:
            return False, f"fichier absent du sommet : {source}"
        if releve.get(relatif) != hashlib.sha256(fait.stdout).hexdigest():
            return False, f"empreinte différente : {relatif}"
    return True, ""


_HEX40 = re.compile(r"[0-9a-f]{40}")


# Le périmètre (A) (R-20261129-28 (a), D15) : la liste fixe `RACINES_GARDES_A`, plus les fichiers du dépôt qu'un fichier Python de la liste importe, transitivement. Aucune lecture n'est calculée : une lecture dont le
# chemin n'est pas suivi ne ferme rien et n'ajoute rien. Limite déclarée (D15) : un fichier de règles que la garde lit par un chemin que le calcul ne suit pas (paramètre, variable, variable d'environnement) et qu'aucun littéral du
# périmètre ne nomme est hors du périmètre ; la barrière est le train, qui reprouve l'arbre fusionné, et la revue Opus au sommet exact (R-20261129-26). Un élément retiré est un desserrement (D5), un élément ajouté est plus strict.
# Un test de tests/finish_checks/ vérifie que chaque fichier de données nommé par un littéral d'un fichier du périmètre est couvert (erreur visée : une garde nomme un nouveau fichier de règles sans que la liste suive).
# Remplace : la fermeture sur une lecture de racine inconnue ou indécidable (R-20261128-40 et -41 (1), pour cette part) et le calcul des lectures. Retrait : permanent, comme la définition des fichiers (A) des gardes ;
# seul l'auteur retire un élément (D15).
RACINES_GARDES_A = (
    "tools/garde_session.py",          # la garde de session : refuse les commandes qui touchent aux chemins fermés
    "tools/npm_guard.py",              # la garde de npm : refuse les installations hors des conditions
    "tools/hooks/",                    # les crochets Git : ils décident du commit, du push et du merge
    "tools/journal_refus.py",          # R-20261128-41 (1) : le journal des refus des gardes, que les gardes importent
    "tools/finish_lock.py",            # R-20261128-41 (1) : le verrou de fin, qui décide du gel
    "tools/npm_ci_conditions.py",      # R-20261128-41 (1) : les conditions de npm ci, que la garde de npm importe
    "tools/secret_scan.py",            # R-20261128-41 (1) : l'analyse des secrets, qui décide du refus d'une trouvaille
    "tools/sensitive_names.py",        # R-20261128-41 (1) : l'analyse des noms sensibles, qui décide du refus d'un nom
    "tools/secret_scan_exemples.txt",  # fichier de règles : les exemples déclarés que secret_scan accepte (`load_declared`) ; nul fichier ne l'importe
    "docker-compose.yml",              # fichier de règles : son `name:` est lu par la garde de session (`nom_du_projet`) ; nul fichier ne l'importe
    "tests/suites_mac.txt",            # R-20261203-37 Q2 (light-gate-doc-branches, D10) : la liste du Mac que tools/preuve_arbre.py lit pour refuser une suite du Mac en porte légère ; plus strict, jamais plus lâche
    "tests/suites_protection.txt",     # la liste de protection des suites de tests ; plus strict, jamais plus lâche
    "tools/finish_protected.txt",      # train-proof-time-tooling-family D3 : la liste protégée que tools/preuve_arbre.py lit au sommet (LISTE_PROTEGEE) ; plus strict, jamais plus lâche
    "tools/finish_e2e_paths.txt",      # train-proof-time-tooling-family D3 : la liste E2E que tools/preuve_arbre.py lit au sommet (LISTE_E2E) ; plus strict, jamais plus lâche
    "tests/suites_outillage.txt",      # train-proof-time-tooling-family D1 : la liste de la famille que tools/famille_outillage.py lit au sommet (LISTE) ; plus strict, jamais plus lâche
)


def perimetre_garde_a(repo, revs: list[str]) -> dict:
    """Le périmètre des gardes (A) (R-20261129-28 (a), D15) : `RACINES_GARDES_A` et, transitivement, chaque fichier `tools/<module>.py` qu'un fichier du périmètre importe (lu par `ast`, tous les `import` et
    `from … import` du fichier, ceux des fonctions compris, et `importlib.import_module` ou `__import__` à nom littéral, y compris `from importlib import import_module` et un alias du module `importlib`), à chacune des
    révisions données (union : retirer un import au sommet n'en sort pas le fichier). Un fichier qui ne s'analyse pas (un script shell, un fichier de données) n'ajoute rien. Aucune lecture n'est calculée. Un changement d'un fichier du
    périmètre est le train de l'auteur, que le fichier soit une garde ou non. Seul un import dont le nom n'est pas littéral (absent, variable, mot-clé non littéral) FERME la règle : la fonction ne devine jamais un périmètre.
    Rend `{"format": 1, "chemins": [triés], "ferme": bool, "sites": [formes `<fichier> :: <fonction> :: <appel> :: <rang>` des imports qui ferment, triées]}`.
    Remplace : le calcul des lectures et l'argument `lectures` de la tranche 1b (R-20261129-28 (b)). Retrait : permanent, comme la définition des fichiers (A) des gardes ; seul l'auteur le change (D15)."""
    import ast
    perimetre: set[str] = set()
    sites_fermes: set[str] = set()
    ferme = False
    for rev in revs:
        fait = _git(repo, "ls-tree", "-r", "--name-only", rev)
        if fait.returncode != 0:
            raise Impossible("git en échec")
        suivis = fait.stdout.decode("utf-8", errors="replace").splitlines()
        ensemble = set(suivis)
        vus = {c for c in suivis if couvert(c, list(RACINES_GARDES_A))}
        a_voir = list(vus)
        while a_voir:
            chemin = a_voir.pop()
            try:
                arbre = ast.parse(_afficher(repo, rev, chemin) or "")
            except (SyntaxError, ValueError):
                continue
            noms_importlib, noms_import_module = _noms_importlib(arbre)
            cles_des_imports = _cles_des_appels(chemin, arbre, lambda n: _appel_dynamique(n, noms_importlib, noms_import_module) is not None)
            for noeud in ast.walk(arbre):
                if isinstance(noeud, ast.Import):
                    modules = [a.name.split(".")[0] for a in noeud.names]
                elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
                    modules = [noeud.module.split(".")[0]] + [a.name for a in noeud.names if a.name != "*"]
                else:
                    modules = []
                    dynamique = _appel_dynamique(noeud, noms_importlib, noms_import_module)
                    if dynamique is not None:   # D15 : un nom littéral suit le module (comme `import a.b`), tout autre nom FERME la règle et le site est nommé
                        if dynamique[0] == "litteral":
                            modules = [dynamique[1].split(".")[0]]
                        else:
                            ferme = True
                            sites_fermes.add(cles_des_imports.get(id(noeud), ""))
                for module in modules:
                    cible = f"tools/{module}.py"
                    if cible in ensemble and cible not in vus:
                        vus.add(cible)
                        a_voir.append(cible)
        perimetre |= vus
    return {"format": FORMAT, "chemins": sorted(perimetre), "ferme": ferme, "sites": sorted(sites_fermes)}


def _cles_des_appels(chemin: str, arbre, retient) -> dict:
    """{id(nœud d'appel) : forme stable `fichier :: fonction englobante :: ast.unparse de l'appel :: rang`} de chaque appel du fichier `chemin` que `retient(nœud)` accepte (D16). La fonction englobante est
    son nom qualifié (`Classe.methode`, `externe.interne`), `<module>` au niveau du module ; le rang compte, dans l'ordre du fichier, les appels de même texte dans la même fonction, en commençant à 1. Pure."""
    import ast
    trouvees = []

    def parcourir(noeud, pile):
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            pile = pile + [noeud.name]
        if isinstance(noeud, ast.Call) and retient(noeud):
            trouvees.append((".".join(pile) or "<module>", noeud))
        for enfant in ast.iter_child_nodes(noeud):
            parcourir(enfant, pile)

    parcourir(arbre, [])
    trouvees.sort(key=lambda t: (getattr(t[1], "lineno", 0), getattr(t[1], "col_offset", 0)))
    vus: dict = {}
    cles = {}
    for fonction, appel in trouvees:
        texte = ast.unparse(appel)
        rang = vus[(fonction, texte)] = vus.get((fonction, texte), 0) + 1
        cles[id(appel)] = f"{chemin} :: {fonction} :: {texte} :: {rang}"
    return cles


def _noms_importlib(arbre) -> tuple[set, set]:
    """(noms qui désignent le module `importlib`, noms qui désignent sa fonction `import_module`) dans le fichier : `import importlib [as il]`, `from importlib import import_module [as im]`. Pure."""
    import ast
    modules, fonctions = {"importlib"}, set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            modules |= {a.asname or a.name.split(".")[0] for a in noeud.names if a.name.split(".")[0] == "importlib"}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module == "importlib" and noeud.level == 0:
            fonctions |= {a.asname or a.name for a in noeud.names if a.name == "import_module"}
    return modules, fonctions


def _appel_dynamique(noeud, noms_importlib, noms_import_module):
    """Un import dynamique (D15) : `("litteral", nom)` pour `importlib.import_module` ou `__import__` (aussi `from importlib import import_module`, un alias du module) dont le nom, en premier argument ou par le mot-clé
    `name`, est un littéral de chaîne ; `("ferme", None)` pour tout autre nom (variable, f-chaîne, concaténation, argument étoilé, absent) ; None quand le nœud n'en est pas un. Pure."""
    import ast
    if not isinstance(noeud, ast.Call):
        return None
    f = noeud.func
    if isinstance(f, ast.Name):
        est = f.id == "__import__" or f.id in noms_import_module
    elif isinstance(f, ast.Attribute):
        est = f.attr == "__import__" or (f.attr == "import_module" and isinstance(f.value, ast.Name) and f.value.id in noms_importlib)
    else:
        est = False
    if not est:
        return None
    nom = noeud.args[0] if noeud.args else next((k.value for k in noeud.keywords if k.arg == "name"), None)
    if isinstance(nom, ast.Constant) and isinstance(nom.value, str):
        return ("litteral", nom.value)
    return ("ferme", None)


def _chemins_claude(repo, rec) -> list[str]:
    """Les chemins de .claude/, les fichiers CLAUDE.md, les fichiers de l'ensemble réservé (CHEMINS_RESERVES, vide depuis E3) et les chemins de la garantie du masquage (GARANTIE_MASQUAGE : les migrations
    ne sont pas des fichiers protégés, trains-sans-auteur D7) de la différence de la branche (mêmes bases que `check_branch`), pour `train_de_l_auteur`."""
    bases = _union([rec["base"]], [rec["base_local"]] if rec.get("base_local") else [])
    return [c for c in _chemins_union(repo, bases, rec["tip"]) if chemin_r2(c) or couvert(c, list(GARANTIE_MASQUAGE))]


def attestation_etat(arbre: str, sommet: str) -> str | None:
    """L'état (`tenue`, `tests-retires` ou `auteur` ; `tests-retires` : routes-gardes-sensibles D9) de la dernière ligne `<arbre du train><TAB><sommet de la branche><TAB><état><TAB><date UTC>` du fichier `ci/preuves-mecaniques` du dossier de
    données pour cet arbre ET ce sommet, ou None (fichier absent ou illisible, aucune ligne, autre arbre, autre sommet). Lecture seule : ce module n'écrit jamais l'attestation
    (tools/preuve_mecanique.py seul) et ne la lit ni dans un argument ni dans une variable (D6). Le doute est une absence."""
    try:
        texte = (lab_paths.data_folder(os.environ) / "ci" / ATTESTATIONS).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, lab_paths.LabPathsError):
        return None
    etat = None
    for ligne in texte.splitlines():
        champs = ligne.split("\t")
        if len(champs) >= 3 and champs[0] == arbre and champs[1] == sommet and champs[2] in ("tenue", "tests-retires", "auteur"):
            etat = champs[2]
    return etat


def train_de_l_auteur_de_la_branche(repo, rec) -> bool:
    """`train_de_l_auteur` sur l'enregistrement de `check_branch` (ou son JSON), complété des chemins de .claude/, de CLAUDE.md et de l'ensemble réservé (vide depuis E3) de la différence : le point d'entrée
    des exclusions du passage et des exclusions de la file (D16). Le moindre doute (chemins illisibles) est un train de l'auteur. Remplace : rien. Retrait : permanent, avec `train_de_l_auteur`."""
    try:
        return train_de_l_auteur(dict(rec, claude_paths=_chemins_claude(repo, rec)))
    except Exception:   # le doute refuse
        return True


# Délégation des trains, morceau 4 (R-20261207-232, -233 ; Q68) : la politique `--auto` admet les deux familles sensibles que le train de l'auteur gardait hors route R2 (garde d'écriture Jira, garde des routes), à trois
# conditions réunies : une revue Opus complète au sommet exact, les tests de masquage verts, un diff qui ne relâche aucune protection. Ne sont pas délégués : la route R2, la garantie et la prédiction du masquage, les
# migrations, une branche de masquage (R3), tout doute. Aucun code ni libellé neuf. Remplace : le train de l'auteur pour ces deux raisons seules. Retrait : sur la décision de l'auteur seule.
# Resserrement (audit du R2, B4 ; R-20261208-31) : la liste est VIDE. Ces deux raisons ne sont plus admissibles faute de détecter un desserrement de la garde ; elles restent au train de l'auteur.
RAISONS_ADMISSIBLES: tuple = ()


def _raisons_admissibles(raisons) -> bool:
    return isinstance(raisons, list) and bool(raisons) and all(isinstance(r, tuple) and r in RAISONS_ADMISSIBLES for r in raisons)


def admission_familles_sensibles(raisons, revue_complete, masquage_vert, relache) -> list[str]:
    """Les codes de la politique qui restent pour une branche dont `raisons` (sortie de `raisons_train_de_l_auteur`) est donnée ; [] : la branche n'est plus un train de l'auteur. Pure. Aucune raison
    n'est admissible depuis B4 de l'audit du R2 (RAISONS_ADMISSIBLES vide) ; toute raison, tout texte inconnu, toute entrée mal formée : `train-de-l-auteur`. Admissibles sans revue complète :
    `revue-complete-absente` ; avec revue complète mais `masquage_vert` ou `relache` autre que `True` / `False` attendus : `train-de-l-auteur`."""
    if isinstance(raisons, list) and not raisons:
        return []
    if not _raisons_admissibles(raisons):
        return ["train-de-l-auteur"]
    if revue_complete is not True:
        return ["revue-complete-absente"]
    if masquage_vert is not True or relache is not False:
        return ["train-de-l-auteur"]
    return []


def masquage_vert_au_sommet(repo, sommet: str) -> bool:
    """Les tests de masquage verts au sommet exact : l'arbre du sommet est exporté dans un dossier jetable (retiré à toute sortie) et chaque fichier de test Python de l'ensemble de masquage (`masking_test_files`) y est
    lancé sous `python -I`. Faux au moindre doute (aucun test, Git ou export en échec, test rouge, délai dépassé). Jamais une exemption par l'environnement. Limite déclarée : les tests TypeScript de l'ensemble
    ne sont pas lancés ici (ils restent jugés par la preuve du train). Lecture seule sur le dépôt."""
    try:
        import tempfile
        import time
        import porte_masquage
        tests = [c for c in masking_test_files(repo, sommet) if c.endswith(".py")]
        if not tests:
            return False
        fin = time.monotonic() + 900
        with tempfile.TemporaryDirectory(prefix="masquage-vert-") as racine:
            porte_masquage._exporter(repo, sommet, Path(racine))
            # Environnement fermé (C5 de l'audit du R2) : ce code est celui de la branche, il ne reçoit rien de l'appelant (variables de session, jetons, HOME), seulement un PATH minimal et le dossier jetable.
            environnement = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": racine, "LC_ALL": "C", "PMZILLA_RACINE": racine}
            for test in tests:
                reste = fin - time.monotonic()
                if reste <= 0:
                    return False
                fait = subprocess.run([sys.executable, "-I", test], cwd=racine, env=environnement, capture_output=True, stdin=subprocess.DEVNULL, timeout=reste)
                if fait.returncode != 0:
                    return False
        return True
    except Exception:
        return False


# --- fermeture de l'outillage protégé (design D16) -------------------------------------------------------------------------------------

_LANCEUR = re.compile(r"""(?:^|[\s;&|(`"'])(?:\.|source|bash|sh|zsh|python3?|uv\s+run)(?=\s)""")
_NOM_OUTIL = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:sh|py)\b")
_IMPORT = re.compile(r"^\s*(?:import\s+([A-Za-z_][\w, ]*)|from\s+([A-Za-z_]\w*)\s+import\b)", re.M)
_CHEMIN = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_./+@-]*")
# Un jeton « /<nom>.sh|py » dont le nom est un fichier suivi de tools/ est une référence, quel que soit le mot qui le précède (fail-closed) :
# il voit « ${VAR:-python3 -I "$SCRIPT_DIR/outil.py"} », que le mot de lancement collé à « - » cache à la règle du lanceur.
_JETON_OUTIL = re.compile(r"/([A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:sh|py))\b")


def _lignes_de_code(texte: str) -> list[str]:
    return [ligne for ligne in texte.splitlines() if not ligne.lstrip().startswith("#")]


def racines_manquantes(suivis: list[str], racines=RACINES_FERMETURE) -> list[str]:
    suivis_ensemble = set(suivis)
    return [r for r in racines if (not any(s.startswith(r) for s in suivis_ensemble) if r.endswith("/") else r not in suivis_ensemble)]


def _fichiers_de_racine(suivis: list[str], racine: str) -> list[str]:
    return sorted(s for s in suivis if s.startswith(racine)) if racine.endswith("/") else ([racine] if racine in suivis else [])


def references(texte: str, suivis_ensemble: set[str]) -> tuple[set[str], set[str]]:
    """Les références d'un fichier, lues sur son texte sans rien lancer, commentaires ignorés : (suivies, lues).
    Suivies (a) : un fichier de tools/ qu'il source, lance (bash, sh, python3, uv run) ou importe. Lues (b) : tout fichier suivi dont le
    chemin figure dans son code."""
    suivies, lues = set(), set()
    lignes = _lignes_de_code(texte)
    for ligne in lignes:
        if _LANCEUR.search(ligne):
            for nom in _NOM_OUTIL.findall(ligne):
                if f"tools/{nom}" in suivis_ensemble:
                    suivies.add(f"tools/{nom}")
        for nom in _JETON_OUTIL.findall(ligne):
            if f"tools/{nom}" in suivis_ensemble:
                suivies.add(f"tools/{nom}")
        for jeton in _CHEMIN.findall(ligne):
            morceaux = re.sub(r"^(?:\.{1,2}/)+", "", posixpath.normpath(jeton)).rstrip(".").split("/")
            for i in range(len(morceaux)):   # « $RACINE/tools/x.py » : le plus long suffixe qui est un fichier suivi
                if i > 0 and len(morceaux) - i < 2:
                    break   # un nom seul n'est jamais lu comme un chemin, sauf le jeton entier
                if "/".join(morceaux[i:]) in suivis_ensemble:
                    lues.add("/".join(morceaux[i:]))
                    break
    corps = "\n".join(lignes)
    for m in _IMPORT.finditer(corps):
        noms = [n.strip() for n in (m.group(1) or "").split(",")] + [m.group(2) or ""]
        for nom in noms:
            nom = nom.split(" ")[0]
            if nom and f"tools/{nom}.py" in suivis_ensemble:
                suivies.add(f"tools/{nom}.py")
    return suivies, lues


def parcours(lecteur, suivis: list[str], racines=RACINES_FERMETURE, graines=GRAINES_FERMETURE,
             exemptions=()) -> tuple[dict[str, str], dict[tuple[str, str], str]]:
    """Le parcours de la fermeture : ({chemin : origine}, {(source, cible) : « suivi » ou « lu »}).
    L'origine est « racine », « graine » (un .py ou .sh de tools/ couvert par une graine déclarée, racine de la récursion), « suivi » (source,
    lancé ou importé, récursif) ou « lu » (nommé dans le code d'un fichier de la fermeture, jamais suivi plus loin). `lecteur(chemin)` rend le
    texte du fichier ou None. `exemptions` : des références (source, cible) coupées, chacune avec sa raison ailleurs ; une exemption coupe la
    récursion sur cette arête seulement. Les arêtes rendues comprennent les arêtes coupées, vues depuis un fichier atteint."""
    suivis_ensemble = set(suivis)
    exemptions = set(exemptions)
    resultat: dict[str, str] = {}
    aretes: dict[tuple[str, str], str] = {}
    a_voir: list[str] = []
    for racine in racines:
        for chemin in _fichiers_de_racine(suivis, racine):
            resultat[chemin] = "racine"
            a_voir.append(chemin)
    for chemin in sorted(suivis_ensemble):
        if chemin.startswith("tools/") and chemin.endswith((".py", ".sh")) and couvert(chemin, list(graines)) and chemin not in resultat:
            resultat[chemin] = "graine"
            a_voir.append(chemin)
    traites: set[str] = set()
    while a_voir:
        chemin = a_voir.pop()
        if chemin in traites:
            continue
        traites.add(chemin)
        texte = lecteur(chemin)
        if texte is None:
            continue
        suivies, lues = references(texte, suivis_ensemble)
        suivies.discard(chemin)
        lues.discard(chemin)
        for cible in sorted(suivies):
            aretes[(chemin, cible)] = "suivi"
            if (chemin, cible) in exemptions:
                continue
            if resultat.get(cible) in (None, "lu"):
                resultat[cible] = "suivi"
            a_voir.append(cible)
        for cible in sorted(lues - suivies):
            aretes[(chemin, cible)] = "lu"
            if (chemin, cible) in exemptions:
                continue
            resultat.setdefault(cible, "lu")
    return resultat, aretes


def fermeture(lecteur, suivis: list[str], racines=RACINES_FERMETURE, graines=GRAINES_FERMETURE, exemptions=()) -> dict[str, str]:
    """La fermeture des racines et des graines : {chemin : origine} (voir `parcours`)."""
    return parcours(lecteur, suivis, racines, graines, exemptions)[0]


# --- sorties --------------------------------------------------------------------------------------------------------------------------------

def _lignes_controles(controles: list[dict]) -> list[str]:
    lignes = []
    for c in controles:
        lignes.append(PREFIXE + c["phrase"])
        marque = "  - " if c["id"] == "5" else "  "
        lignes += [marque + d for d in c["details"]]
    return lignes


def formater_branche(r: dict) -> tuple[list[str], list[str]]:
    """(sortie standard, sortie d'erreur) du texte de « branch », construit seulement depuis l'enregistrement."""
    if r["exit"] in (3, 4):
        return [], [PREFIXE + r["error"]]
    sortie = _lignes_controles(r["controls"])
    if r["protected_judges"]:
        sortie.append(PREFIXE + f"outillage de fin touché : {len(r['protected_judges'])} fichier(s)")
        sortie += [f"  - {chemin}" for chemin in r["protected_judges"]]
    if r["protected_sensitive"]:
        sortie.append(PREFIXE + f"outil sensible touché : {len(r['protected_sensitive'])} fichier(s)")
        sortie += [f"  - {chemin}" for chemin in r["protected_sensitive"]]
    if isinstance(r.get("masking_content"), dict) and r["masking_content"].get("format") == 1:
        sortie.append(PREFIXE + ligne_masquage(r["masking_content"]))
    if r.get("masking_touched"):
        sortie.append(PREFIXE + f"chemin de masquage touché : {len(r['masking_touched'])} fichier(s)")
        sortie += [f"  - {chemin}" for chemin in r["masking_touched"]]
    sortie += [PREFIXE + f"périmètre (A) touché : {chemin}" for chemin in r.get("a_perimeter_touched", [])]   # D14 : texte seulement
    if r.get("a_perimeter_closed"):
        sites = r.get("_a_perimeter_sites", [])
        sortie.append(PREFIXE + f"périmètre (A) non calculable : voie mécanique fermée ({len(sites)} site(s))")
        sortie += [PREFIXE + f"import non littéral : {site}" for site in sites]   # D14 : remplace « site de lecture non classé » (D16 retirée)
    sortie += [PREFIXE + f"garde Jira touchée : {element}" for element in r.get("jira_guard_touched", [])]   # routes-gardes-sensibles, D8 : texte seulement, le champ JSON est le contrat
    for cause in r.get("complete_review_required", []):
        if cause == "tests-modifies":
            sortie += [PREFIXE + f"revue complète exigée : test modifié : {chemin}" for chemin in r.get("modified_tests", [])] or [PREFIXE + "revue complète exigée : test modifié"]
        else:
            sortie.append(PREFIXE + "revue complète exigée : " + {"a": "(A)", "sensible": "outil sensible"}.get(cause, str(cause)))
    if not r["protected_touched"]:
        sortie.append(PREFIXE + "outillage protégé non touché")
    refuses = sum(1 for c in r["controls"] if c["verdict"] == "refused")
    sortie.append(PREFIXE + (f"{r['branch']} : {refuses} contrôle(s) refusé(s) sur {len(ID_CONTROLES)}" if refuses
                             else f"{r['branch']} : les {len(ID_CONTROLES)} contrôles passent"))
    return sortie, []


def formater_arbre(r: dict) -> tuple[list[str], list[str]]:
    if r["exit"] in (3, 4):
        return [], [PREFIXE + r["error"]]
    sortie = _lignes_controles(r["controls"])
    refuses = sum(1 for c in r["controls"] if c["verdict"] == "refused")
    sortie.append(PREFIXE + (f"arbre {r['tree'][:12]} : {refuses} contrôle(s) refusé(s) sur {len(r['controls'])}" if refuses
                             else f"arbre {r['tree'][:12]} : les contrôles 14, 16 et 6 passent"))
    return sortie, []


def formater_protege(r: dict) -> tuple[list[str], list[str]]:
    if r["exit"] in (3, 4):
        return [], [PREFIXE + r["error"]]
    sortie = [PREFIXE + f"outillage protégé : {len(r['patterns'])} motif(s)"] + [f"  - {motif}" for motif in r["patterns"]]
    if r["touched"]:
        sortie.append(PREFIXE + f"outillage protégé touché : {len(r['touched'])} fichier(s)")
        sortie += [f"  - {chemin}" for chemin in r["touched"]]
    else:
        sortie.append(PREFIXE + "outillage protégé non touché")
    return sortie, []


REGISTRE_DECISIONS = ("etapes", "decisions", "registre.md")   # sous le dossier du lab (le parent de la racine de contenu), hors du dépôt (change finish-train-bounded-wait, D9) ; en morceaux : un fichier publié ne nomme pas le dossier privé


def masking_test_files(repo, sommet: str) -> list[str]:
    """Les fichiers de test de l'ensemble de masquage au sommet (reduire-gestes-auteur-preuve-courte, D2) : les fichiers suivis `.py` ou `.ts` sous `tests/` ou dans un dossier `test/` que couvre la liste de masquage
    (union des lectures à origin/main, à main local et au sommet : un fichier retiré de la liste au sommet reste couvert), triés. Un arbre illisible : Impossible."""
    motifs = masking_paths(repo, sommet)
    fait = _git(repo, "ls-tree", "-r", "--name-only", "-z", sommet)
    if fait.returncode != 0:
        raise Impossible("arbre illisible")
    suivis = fait.stdout.decode("utf-8", errors="replace").split("\0")
    return sorted(c for c in suivis if c and c.endswith((".py", ".ts")) and (c.startswith("tests/") or "/test/" in c) and couvert(c, motifs))


def masking_range(repo, plage: str, en_json: bool, avec_tests: bool = False) -> int:
    """« masking-range <base>...<sommet> » (porte légère, D1) : les chemins de la plage que la liste de masquage couvre (`masking_touched`, union des lectures), depuis la base commune ; lecture seule.
    0 aucun, 1 au moins un, 2 plage mal formée, 4 liste de masquage ou Git illisible. Rien n'est imprimé sur la sortie standard hors code 0 ou 1."""
    base, trois_points, sommet = plage.partition("...")
    if not trois_points or not base or not sommet or "..." in sommet or base.startswith("-") or sommet.startswith("-") or any(c.isspace() for c in plage):
        print(PREFIXE + "usage : masking-range <base>...<sommet>", file=sys.stderr)
        return 2
    try:
        _depot_lisible(repo)
        if _commit(repo, base) is None or _commit(repo, sommet) is None:
            raise Impossible("révision introuvable")
        chemins = masking_touched(repo, _base_commune(repo, base, sommet), sommet)
        tests = masking_test_files(repo, sommet) if avec_tests else None
    except Impossible as e:
        print(PREFIXE + f"calcul impossible ({e})", file=sys.stderr)
        return 4
    except Exception as e:   # jamais de trace de pile : le type seulement
        print(PREFIXE + f"calcul impossible (erreur inattendue ({type(e).__name__}))", file=sys.stderr)
        return 4
    if en_json:
        print(json.dumps({"format": FORMAT, "paths": chemins, **({"tests": tests} if avec_tests else {})}, ensure_ascii=False))
    else:
        for chemin in chemins:
            print(chemin)
    return 1 if chemins else 0


def registre_decisions(env=None) -> Path:
    return lab_paths.lab_folder(lab_paths.content_root(env)).joinpath(*REGISTRE_DECISIONS)


def lignes_du_registre(env=None) -> list[list[str]]:
    """Les lignes du registre des décisions, dans ses deux fichiers (registre.md puis registre-archive.md, absente : vide), par l'unique lecteur `registre.lignes_registre` (change
    reduire-gestes-auteur-registre, D1) ; jamais un fichier seul. Registre.md absent ou illisible : OSError ou UnicodeError."""
    import registre
    return registre.lignes_registre(env)


# --- la décision du train sans question (change workflow-pruning, design N-D2 à N-D5 ; R-20261204-01, -02) ------------------------------------------------------------------------------
CAUSES_REVUE_ORDRE = ("périmètre (A)", "outil sensible", "tests modifiés", "baisse de tests", "train de l'auteur hors R2", CAUSE_ATELIER)
def code_de_decision(causes: list[str], revue_au_sommet: bool, r2: bool) -> int:
    """Le code d'une branche : 0 (lue), 85 (une cause sans revue Opus complète au sommet exact). En route R2 aucune cause ne refuse : la question de l'auteur lit. Pure."""
    if r2 or not causes or revue_au_sommet:
        return 0
    return 85


def _revue_au_sommet(rec: dict, branche: str, sommet: str, env) -> bool:
    """Une revue Opus complète est enregistrée au sommet exact, là où la route de la branche la lit (N-D5) : l'en-tête de revue (revues_entetes.revue_complete_au_sommet) ; pour une branche de masquage, la ligne de revue
    du registre que lit masking_clearance (la même fonction que « clearance », jamais un second lecteur du registre). Un doute est une absence."""
    try:
        if rec.get("masking_touched"):
            return bool(masking_clearance(lignes_du_registre(env), branche, sommet)["cleared"])
        import revues_entetes
        return bool(revues_entetes.revue_complete_au_sommet(sommet))
    except Exception:
        return False


def decision(repo, train_tip: str, controle6: str, branches: list[tuple[str, str]], env=None) -> dict:
    """La décision du train (N-D2 à N-D5), seule : {"format": 1, "r2": bool, "paths": [...], "branches": [{"branche", "sommet", "causes": [...], "revue_au_sommet": bool, "code": 0|85}]}.
    r2 : la différence du train change un chemin de la route R2 ou le contrôle 6 (donné, jamais recalculé) n'est pas « exempt », ou une branche a une cause de retour (E-D11). Les causes d'une branche : celles de revue_complete_requise,
    la baisse de tests (attestation tests-retires), le train de l'auteur pour une raison autre que la route R2, l'atelier délégué de .claude/. Lecture seule. Un calcul impossible : Impossible."""
    env = os.environ if env is None else env
    _depot_lisible(repo)
    origine = _base_origine(repo)
    arbre = _arbre(repo, train_tip)
    if _commit(repo, train_tip) is None or arbre is None:
        raise Impossible("sommet du train introuvable")
    chemins_train = _chemins_changes(repo, origine, train_tip)
    enregistrements = []
    for nom, sommet in branches:
        rec = check_branch(repo, nom, env)
        if rec.get("exit") not in (0, 1) or rec.get("tip") != sommet:
            raise Impossible(f"branche {nom} non contrôlable")
        enregistrements.append(rec)
    retours = any(rec["r2_causes"] for rec in enregistrements)
    chemins_route = chemins_r2(repo, [origine], train_tip, chemins_train)
    r2 = route_r2(chemins_train, controle6) or retours
    sortie = {"format": FORMAT, "r2": r2, "paths": chemins_route, "branches": []}
    for (nom, sommet), rec in zip(branches, enregistrements):
        causes = []
        requises = revue_complete_requise(rec)
        if "a" in requises:
            causes.append("périmètre (A)")
        if "sensible" in requises:
            causes.append("outil sensible")
        if "tests-modifies" in requises:
            causes.append("tests modifiés")
        if attestation_etat(arbre, sommet) == "tests-retires":
            causes.append("baisse de tests")
        claude = _chemins_claude(repo, rec)
        for genre, raison in raisons_train_de_l_auteur(dict(rec, claude_paths=claude)):
            if genre == "autre":
                causes.append(f"train de l'auteur hors R2 : {raison}")
        bases = _union([rec["base"]], [rec["base_local"]] if rec.get("base_local") else [])
        if chemins_atelier(repo, bases, sommet, _chemins_union(repo, bases, sommet)):
            causes.append(CAUSE_ATELIER)
        revue = _revue_au_sommet(rec, nom, sommet, env)
        sortie["branches"].append({"branche": nom, "sommet": sommet, "causes": causes + list(rec["r2_causes"]), "revue_au_sommet": revue,
                                   "code": code_de_decision(causes, revue, r2)})
    return sortie


def decision_lines(texte: str) -> tuple[int, list[str], str]:
    """(code, lignes, raison) : la sortie JSON de « decision » lue par le train, une ligne par fait, champs séparés par une tabulation : `r2<TAB>true|false`, `path<TAB><chemin>`, `branch<TAB><nom><TAB><sommet><TAB>1|0 (revue au sommet)<TAB><code>`,
    `cause<TAB><nom><TAB><cause>`. Code 4 quand la sortie n'est pas du JSON de format 1 ou qu'un champ manque : le train ne recalcule rien, il met en forme (design N-D2)."""
    try:
        r = json.loads(texte)
        if not isinstance(r, dict) or r.get("format") != FORMAT or not isinstance(r.get("r2"), bool) or not isinstance(r.get("paths"), list) or not isinstance(r.get("branches"), list):
            return 4, [], "sortie illisible (décision de format 1 attendue)"
        lignes = [f"r2\t{'true' if r['r2'] else 'false'}"] + [f"path\t{c}" for c in r["paths"]]
        for b in r["branches"]:
            if not isinstance(b, dict) or not isinstance(b.get("causes"), list) or b.get("code") not in (0, 85) or not isinstance(b.get("revue_au_sommet"), bool):
                return 4, [], "branche illisible dans la décision"
            lignes.append(f"branch\t{b['branche']}\t{b['sommet']}\t{'1' if b['revue_au_sommet'] else '0'}\t{b['code']}")
            lignes += [f"cause\t{b['branche']}\t{' '.join(str(c).split())}" for c in b["causes"]]
        return 0, lignes, ""
    except (ValueError, KeyError, TypeError):
        return 4, [], "sortie illisible (décision de format 1 attendue)"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="finish_checks.py", description="Contrôles de fin de branche en lecture seule.")
    sous = parser.add_subparsers(dest="commande", required=True)
    p_clearance = sous.add_parser("clearance", help="lignes du registre des décisions d'une branche de masquage : 0 admise, 1 non, 2 usage, 4 registre illisible")
    p_clearance.add_argument("--branch", required=True, help="nom de la branche")
    p_clearance.add_argument("--tip", required=True, help="sommet exact de la branche")
    p_clearance.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    p_branche = sous.add_parser("branch", help="contrôles 19, 5, 6, 14, 16 et 20 d'une branche locale")
    p_branche.add_argument("branche", help="nom de la branche locale")
    p_arbre = sous.add_parser("tree", help="contrôles 14, 16 et 6 d'un arbre")
    p_arbre.add_argument("arbre", help="arbre, ou révision dont on prend l'arbre")
    p_protege = sous.add_parser("protected", help="motifs de l'outillage protégé et fichiers touchés")
    for p in (p_branche, p_arbre, p_protege):
        p.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
        p.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    p_masquage = sous.add_parser("masking-range", help="chemins de masquage d'une plage <base>...<sommet> : 0 aucun, 1 il y en a, 2 usage, 4 liste illisible")
    p_masquage.add_argument("plage", help="<base>...<sommet>")
    p_masquage.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p_masquage.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    p_masquage.add_argument("--tests", action="store_true", help="avec --json : ajoute le champ `tests`, les fichiers de test de l'ensemble de masquage au sommet")
    p_gardes = sous.add_parser("gardes", help="tri des gardes d'une branche (plus-strict, neutre, plus-permissif) : 0 lu, 2 usage (fusion protégée, change test-strategy-protected-merge)")
    p_gardes.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p_gardes.add_argument("--base", required=True, help="base de la comparaison")
    p_gardes.add_argument("--tip", required=True, help="sommet exact de la branche (40 hexadécimaux minuscules)")
    p_gardes.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    p_decision = sous.add_parser("decision", help="décision du train sans question : route R2 et causes par branche : 0 lue, 2 usage, 4 calcul impossible")
    p_decision.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p_decision.add_argument("--tip", required=True, help="sommet du train")
    p_decision.add_argument("--controle6", required=True, help="verdict du contrôle 6 de l'arbre du train déjà lu (pass ou exempt)")
    p_decision.add_argument("--branche", action="append", required=True, help="<nom>=<sommet>, dans l'ordre du train (à répéter)")
    p_decision.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    p_figees = sous.add_parser("frozen-copies", help="copies figées : 0 toutes les empreintes égales, 1 une diffère ou le relevé est illisible, 2 usage")
    p_figees.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p_figees.add_argument("--tip", required=True, help="sommet du train")
    p_figees.add_argument("--dest", required=True, help="dossier des outils figés")
    sous.add_parser("decision-lines", help="la sortie JSON de « decision » lue sur l'entrée standard, un fait par ligne (champs séparés par une tabulation)")
    p_node = sous.add_parser("node-match", help="règle de Node unique : 0 correspond, 1 diffère, 2 usage")
    p_node.add_argument("trouve", help="version de Node trouvée")
    p_node.add_argument("attendu", help="version de Node attendue")
    p_extrait = sous.add_parser("extract", help="un champ de la sortie JSON de « branch » lue sur l'entrée standard")
    p_extrait.add_argument("champ", choices=("verdicts", "phrase", "details", "error"))
    p_extrait.add_argument("id", nargs="?", default="", help="contrôle (phrase, details)")
    return parser


def extraire(texte: str, champ: str, identifiant: str = "") -> tuple[int, list[str], str]:
    """(code, lignes, raison) : un champ de la sortie JSON de « branch » pour le script de fin. Code 4 quand la sortie n'est pas du JSON de format 1,
    quand un contrôle de ID_CONTROLES manque (verdicts, phrase, details) ou quand le champ demandé est absent. Les sauts de ligne d'une valeur sont
    remplacés par une espace : une ligne par valeur."""
    try:
        r = json.loads(texte)
    except ValueError:
        return 4, [], "sortie illisible (JSON attendu)"
    if not isinstance(r, dict) or r.get("format") != FORMAT:
        return 4, [], "format de sortie inconnu"
    if champ == "error":
        if not isinstance(r.get("error"), str):
            return 4, [], "aucune raison dans la sortie"
        return 0, [" ".join(r["error"].split("\n"))], ""
    controles = r.get("controls")
    if not isinstance(controles, list):
        return 4, [], "contrôles absents de la sortie"
    par_id = {c.get("id"): c for c in controles if isinstance(c, dict)}
    for identifiant_attendu in ID_CONTROLES:
        c = par_id.get(identifiant_attendu)
        if not isinstance(c, dict) or c.get("verdict") not in ("pass", "refused", "exempt") or not isinstance(c.get("phrase"), str) \
                or not isinstance(c.get("details"), list):
            return 4, [], f"contrôle {identifiant_attendu} absent ou illisible dans la sortie"
    if champ == "verdicts":
        return 0, [f"{i} {par_id[i]['verdict']}" for i in ID_CONTROLES], ""
    if identifiant not in par_id:
        return 4, [], f"contrôle {identifiant or '?'} inconnu"
    c = par_id[identifiant]
    if champ == "phrase":
        return 0, [" ".join(c["phrase"].split("\n"))], ""
    return 0, [" ".join(str(d).split("\n")) for d in c["details"]], ""


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)   # une erreur d'usage sort avec le code 2
    if args.commande == "clearance":
        if re.fullmatch(r"[0-9a-f]{12,40}", args.tip) is None:   # revue Opus 35c8f321447e, N2 : un sommet vide ou court ferait compter toute ligne qui nomme la branche
            print(PREFIXE + "usage : --tip doit être un sommet exact (12 à 40 hexadécimaux minuscules)", file=sys.stderr)
            return 2
        try:
            lignes = lignes_du_registre()
        except (OSError, UnicodeError, lab_paths.LabPathsError):
            print(PREFIXE + "calcul impossible (registre des décisions absent ou illisible)", file=sys.stderr)
            return 4
        resultat = masking_clearance(lignes, args.branch, args.tip)
        if args.json:
            print(json.dumps(resultat, ensure_ascii=False))
        elif resultat["cleared"]:
            print(PREFIXE + f"masquage admis : revue {resultat['review']}, mesure {resultat['measure']['row']}")
        else:
            for raison in resultat["reasons"]:
                print(PREFIXE + f"masquage sans lignes au registre : {raison}")
        return 0 if resultat["cleared"] else 1
    if args.commande == "masking-range":
        if args.tests and not args.json:
            print(PREFIXE + "usage : masking-range <base>...<sommet> [--json [--tests]]", file=sys.stderr)
            return 2
        return masking_range(args.repo, args.plage, args.json, args.tests)
    if args.commande == "gardes":
        if _HEX40.fullmatch(args.tip) is None:
            print(PREFIXE + "usage : --tip doit être un sommet exact (40 hexadécimaux minuscules)", file=sys.stderr)
            return 2
        tri = trier_branche_gardes(args.repo, [args.base], args.tip)   # un calcul impossible est déjà `plus-permissif`, avec sa cause : l'appelant ne desserre jamais sur un doute
        if args.json:
            print(json.dumps({"format": FORMAT, "classe": tri["classe"], "causes": tri["causes"]}, ensure_ascii=False))
        else:
            print(PREFIXE + f"gardes : {tri['classe']}")
            for cause in tri["causes"]:
                print(PREFIXE + f"cause : {cause}")
        return 0
    if args.commande == "decision":
        couples = []
        for texte in args.branche:
            nom, egal, sommet = texte.rpartition("=")
            if not egal or not nom or not _HEX40.fullmatch(sommet) or args.controle6 not in ("pass", "exempt"):
                print(PREFIXE + "usage : decision --tip <sha> --controle6 pass|exempt --branche <nom>=<sommet> [...] --json", file=sys.stderr)
                return 2
            couples.append((nom, sommet))
        try:
            resultat = decision(args.repo, args.tip, args.controle6, couples)
        except Impossible as e:
            print(PREFIXE + f"calcul impossible ({e})", file=sys.stderr)
            return 4
        except Exception as e:   # jamais de trace de pile : le type seulement
            print(PREFIXE + f"calcul impossible (erreur inattendue ({type(e).__name__}))", file=sys.stderr)
            return 4
        print(json.dumps(resultat, ensure_ascii=False))
        return 0
    if args.commande == "frozen-copies":
        if re.fullmatch(r"[0-9a-f]{40}", args.tip) is None:
            print(PREFIXE + "usage : --tip doit être un sommet exact", file=sys.stderr)
            return 2
        try:
            a_jour, motif = copies_figees_a_jour(args.repo, args.tip, args.dest)
        except Exception:   # le doute garde la question
            a_jour, motif = False, "calcul impossible"
        if not a_jour:
            print(PREFIXE + "copies figées : " + motif)
        return 0 if a_jour else 1
    if args.commande == "node-match":
        return 0 if node_matches(args.trouve, args.attendu) else 1
    if args.commande == "extract":
        code, lignes, raison = extraire(sys.stdin.read(), args.champ, args.id)
        for ligne in lignes:
            print(ligne)
        if code != 0:
            print(PREFIXE + raison, file=sys.stderr)
        return code
    if args.commande == "decision-lines":
        code, lignes, raison = decision_lines(sys.stdin.read())
        for ligne in lignes:
            print(ligne)
        if code != 0:
            print(PREFIXE + raison, file=sys.stderr)
        return code
    try:
        if args.commande == "branch":
            resultat, formater = check_branch(args.repo, args.branche), formater_branche
        elif args.commande == "tree":
            resultat, formater = check_tree(args.repo, args.arbre), formater_arbre
        else:
            resultat, formater = protected_report(args.repo), formater_protege
    except Exception as e:   # jamais de trace de pile : le type seulement
        resultat = {"format": FORMAT, "exit": 4, "error": f"calcul impossible (erreur inattendue ({type(e).__name__}))"}
        formater = lambda r: ([], [PREFIXE + r["error"]])  # noqa: E731
    if args.json:
        print(json.dumps({k: v for k, v in resultat.items() if not k.startswith("_")}, ensure_ascii=False))
    else:
        sortie, erreur = formater(resultat)
        for ligne in sortie:
            print(ligne)
        for ligne in erreur:
            print(ligne, file=sys.stderr)
    return resultat["exit"]


if __name__ == "__main__":
    sys.exit(main())
