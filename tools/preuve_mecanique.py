"""
PMZilla Lab : la preuve mécanique des trains du lanceur de tests et de la preuve d'un arbre (change runner-mechanical-proof ; décisions R-20261118-04, -06, -07 et -08).

Tranches T1 : inventaire et fonctions pures, et T2 : orchestration.

    python3 -I tools/preuve_mecanique.py run --sommet-train <c> --sommet-branche <c> --base <c> [--depot <chemin>] [--etape temoins|compte|tout]
        [--sortie-gate <fichier> --code-gate <n>] [--sortie-gate-mac <fichier> --code-gate-mac <n>] [--essai]
    python3 -I tools/preuve_mecanique.py nettoyer --sommet-train <c> [--depot <chemin>]
    python3 -I tools/preuve_mecanique.py temoins
    python3 -I tools/preuve_mecanique.py juger --temoin W1|W2|W3|WM --code <n> --sortie <fichier> [--attendu <étiquette>]...
    python3 -I tools/preuve_mecanique.py juger --compte --sortie-m <fichier> --code-m <n> --sortie-b <fichier> --code-b <n>

Essai jetable (tâche 4.3, conception D5) : `juger` rend le verdict de la preuve sur une sortie déjà capturée (un témoin W1, W2, W3 ou WM avec son ensemble rouge attendu `--attendu`, répété) ou sur
deux (`--compte` : une sortie M et une sortie B, comparées), sans lancer aucun passage, sans créer aucun worktree, sans rien écrire et jamais l'attestation ; elle n'est pas refusée en session. Codes : 0 tenu, 85 refusé,
86 non concluant (un ensemble attendu absent y compris), 2 usage. Elle ne remplace rien ; retrait : avec l'outil. Elle sert l'outil de l'essai jetable, qui juge avec elle des sorties enregistrées
dans les deux outillages.

Tranche T3 (le branchement dans le train) : le passage M de la voie mécanique (D9, `passage_rouge` : M vert dans chaque phase, la sonde WP aussi avec l'outil de main ; passage
`double` de l'enregistrement du train, nom gardé) ; aucune ligne `tenue` pour une branche qui touche l'ensemble réservé de tools/finish_checks.py (R-20261118-24 Q7) ; `nettoyer`, que le piège de
sortie du train appelle pour retirer sans force les worktrees laissés par une sortie anormale (R16 de la revue de T2) ; `temoins` imprime les chemins des témoins (constantes de l'outil),
que la garde du témoin du train lit avant l'avance rapide. Remplace : rien. Retrait : avec l'outil.

Change trains-sans-auteur (tranche 1, D2 et D4 ; R-20261128-30 et -34) : la voie mécanique d'une branche donnait à chacun de ses chemins les témoins de `PASSAGES_PAR_CHEMIN` (`choisir_passages(chemins, voie)` ; R-20261204-28 : W1 seulement pour tests/run_all.sh, ci/passage.sh, tools/preuve_arbre.py et tools/ci_local.sh, un choix peut être vide)
et exigeait toujours le compte. Retrait de l'ancien (test-strategy-old-removal, D3c) : l'option `--voie` et le champ `Demande.voie` sont retirés avec le train, seul appelant ; `--voie` donne le code 2 (usage). Les chemins touchés (`chemins_touches`) restent la seule entrée.
La ligne `tenue` est écrite par le compte ; l'ensemble réservé de tools/finish_checks.py (CHEMINS_RESERVES, vide depuis E3, et CHEMINS_SANS_ATTESTATION) la retient quand il est touché ou illisible, mais jamais `tests-retires` (D2 du retrait de l'ancien). R-20261204-26 : le compte ne garde que le passage M (les juges de main, avec les tests de main) ; le passage de base reste (R-20261204-27 : la sortie de la porte de main n'est pas enregistrée par ci_local.sh).
Remplace : rien. Retrait : avec l'outil. R-20261204-26 : le passage croisé et le passage B sont retirés ;
R-20261204-28 : W1 ne vient plus d'un repli sur la voie, seulement de la table `PASSAGES_PAR_CHEMIN`.

Exemple (les trois sommets sont des hachages Git de 40 caractères ; le train le lance, jamais une session Claude Code) :

    python3 tools/preuve_mecanique.py run --sommet-train 0123456789abcdef0123456789abcdef01234567 --sommet-branche 0123456789abcdef0123456789abcdef01234567 --base 0123456789abcdef0123456789abcdef01234567 --etape temoins

Les fonctions de lecture, de comparaison et de verdict (T1) sont pures : aucune commande lancée, aucun fichier lu ni écrit. L'orchestration (T2) est séparée : les
worktrees témoin et de compte (`creer_worktree`, `ecrire_temoins`, `retablir`, `substituer_fichier`, `retirer_worktree`), la sonde de la preuve d'un arbre
(`sonder_preuve`), les passages (`passage_conteneur`, `passage_mac`, au plus deux à la fois), l'attestation (`ecrire_attestation`) et la sous-commande `run`,
qui lit l'environnement et le dossier de données du lab (tools/lab_paths.py), jamais l'arbre jugé. Ce que l'outil lit et écrit : le dépôt du train (objets seuls,
aucune référence écrite), ses worktrees jetables retirés sans force, `ci/preuves-mecaniques` et `ci/preuves-mecaniques-temoins` du dossier de données, et, pour la sonde WP,
un dépôt et un dossier de données jetables sous le dossier temporaire du système (TMPDIR, retirés à la fin ; R14 de la revue de T2).

`run` fait deux étapes, que le train sépare par son gate (conception D6) : `temoins` (W1, WM, WP, W2 et W3 d'après les chemins que la branche touche ; la note des
témoins vus, ou l'attestation quand aucun passage de compte n'est requis) et `compte` (passage M, passe Mac, passage de la base, lignes `Test-retire:` ;
l'attestation `tenue` ou `auteur`). `tout` (défaut) enchaîne les deux. Sorties : des lignes `preuve_mecanique : <phrase>` (témoin vu rouge, baisse déclarée acceptée,
baisse non déclarée, attestation, puis `refusée : <passage> : <détails>` ou `non concluante : <passage> : <cause>`) ; le passage est un mot de l'enregistrement du train.

Codes de sortie :
  0 preuve tenue (ou aucun passage requis par les chemins touchés)
  2 usage
  3 refusé dans une session Claude Code, avant tout worktree, tout passage et toute écriture, sans variable ni argument qui le lève (garde décidée par l'auteur, comme le passage automatique, retiré)
  85 refusé (un témoin que la branche ne voit pas rouge, un compte en baisse, un témoin trouvé dans l'arbre du train)
  86 non concluant (conteneur indisponible, sortie illisible, déclaration illisible, appel invalide, témoin impossible, erreur inattendue : le doute refuse, jamais un vert)

Décisions R-20261118-04, -06 et -07 M3 ; conception D8. Le code 3 ne remplace rien ; retrait : permanent tant que l'outil crée des worktrees et écrit
l'attestation. Les codes 0 et 2 ne remplacent rien non plus ; retrait : avec l'outil. Les codes 85 et 86 remplacent l'accord « o » de l'auteur pour les trains de
tests/run_all.sh, de ci/passage.sh et de tools/preuve_arbre.py ; retrait : si l'auteur reprend son accord pour ces trains.

Worktrees jetables (R6) : `<dossier des worktrees>/<rôle>-<12 premiers caractères du sommet du train>`, rôle parmi `temoin`, `compte`, `base` et `basemac` (`noms_des_worktrees`) :
le train les inscrit dans le verrou de fin avant leur création. Un nom déjà pris est un résidu : non concluant, jamais un retrait forcé.
Empreinte du Mac (B1) : les passes Mac de l'étape du compte tournent sur des têtes isolées (`isoler_la_tete`) ; aucune empreinte `pmzilla-run-mac-ok` n'est effacée ni écrite
par l'étape du compte. Les passes Mac de l'étape des témoins (WM), elles, effacent celle de l'arbre du train : le gate les suit et la réécrit (conception D6).
Variables lues : CLAUDECODE (la présence refuse), PMZILLA_LAB_DATA, PMZILLA_LAB_WORKTREES, PMZILLA_LAB_WORKSPACE (tools/lab_paths.py) ; FINISH_TRAIN_CI et
FINISH_TRAIN_RUNNER (posées, elles empêchent l'attestation : un gate substitué n'est jamais une preuve). Le ci_local.sh de main est celui qui est à côté de l'outil.

Lecture des sorties (conception D3) :
  - `lire_ligne_suite`, `lire_ligne_sautes`, `lire_ligne_total` : une ligne du lanceur (une ligne par suite, la ligne des tests sautés avec ou sans sa
    partie npm, la ligne du total) ; une suite se nomme `<nom>`, `<nom> (shell)` ou `<nom> (npm)`, son compte est un entier ou `?` ;
  - `decouper_phases` : le passage du conteneur imprime la ligne `ci_passage : phase <p> : <état>` APRÈS la sortie de sa phase ; la sortie d'une phase est
    donc ce qui précède sa ligne, et ce qui suit la dernière ligne de phase reste hors phase ;
  - `lire_sortie`, `lire_passage` : une suite de passages du lanceur (la phase de la base en lance un par suite) donne autant de séries, chacune close par
    sa ligne de total.

Verdicts (conception D2, D3 et D8) :
  - `comparer_comptes` : les juges de main (M) et de la branche (B) sur le même arbre, tolérance nulle : une suite disparue, un nombre de tests en baisse
    ou des tests sautés en hausse (phase par phase, puis partie par partie, et dans la phase base suite par suite) refusent ; un `?`, un total incohérent ou une sortie illisible rendent la preuve non concluante ;
  - `verdict_temoin` : un témoin rouge est tenu quand l'ensemble rouge est exactement l'ensemble attendu ; `verdict_preuve` : la sonde de la preuve d'un
    arbre ;
  - `choisir_passages` : les passages de témoin d'après les chemins touchés.

Un verdict est `(etat, passage, details)` : `tenu`, `refuse` (code 85 de la tranche suivante) ou `non_concluant` (code 86) ; `passage` est un mot de
l'enregistrement du train (`portable`, `base`, `e2e`, `mac`, `preuve` ou `compte`). Les contenus des témoins sont des constantes de cet outil, jamais lus
dans la branche jugée (D2, D7).

Remplace : rien (nouvelle preuve ; l'accord de l'auteur du train sur ces branches était la seule garde). Retrait : permanent tant qu'un train peut être pris
par le passage automatique pour une branche du lanceur ou de la preuve ; il tombe si l'auteur reprend son accord pour ces trains.
"""
from __future__ import annotations

import datetime
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

sys.dont_write_bytecode = True

# --- Formes lues ---------------------------------------------------------------------------------------------------------------------------------

LIGNE_SUITE = re.compile(r"^(?=\S)(?P<label>\S.*?) +(?P<n>[0-9]+|\?) tests · (?P<reste>.*)$")
LIGNE_SAUTES = re.compile(r"^Tests sautés : (\d+) \(suites Python (\d+), branches shell (\d+)(?:, suites npm (\d+))?\)$")
LIGNE_TOTAL = re.compile(r"^TOTAL : (\d+) tests dans (\d+) suites · (?P<reste>.*)$")
TOTAL_EN_ECHEC = re.compile(r"^(\d+) suite\(s\) en échec : (?P<noms>.*?) · durée totale")
LIGNE_E2E = re.compile(r"^ci_passage : phase e2e : \S+ · (\d+) tests? · ")
LIGNE_PHASE = re.compile(r"^ci_passage : phase (portable|base|e2e) : (verte|rouge|sautée|sans objet|non lancée)")

PHASES = ("portable", "base", "e2e")
SUFFIXES = (("(shell)", "shell"), ("(npm)", "npm"))
PARTIES_SAUTEES = ("python", "shell", "npm")


class Suite(NamedTuple):
    label: str       # l'étiquette telle qu'imprimée : `<nom>`, `<nom> (shell)` ou `<nom> (npm)`
    nom: str
    genre: str       # python, shell ou npm
    n: object        # entier, ou None pour la ligne `?`
    rouge: bool


class Sautes(NamedTuple):
    total: int
    python: int
    shell: int
    npm: object      # entier, ou None quand la partie npm est absente de la ligne


class Total(NamedTuple):
    tests: int
    suites: int
    echecs: bool
    noms: tuple


class Serie(NamedTuple):
    """Un passage du lanceur : ses lignes de suite, sa ligne des tests sautés, sa ligne de total (None si elle manque)."""
    suites: tuple
    sautes: object
    total: object


class Lecture(NamedTuple):
    etat: object     # l'état de la phase (verte, rouge, sautée, sans objet, non lancée), None hors passage découpé
    suites: tuple    # les lignes de suite de toutes les séries
    sautes: object   # les tests sautés sommés, None sans ligne
    total: object    # les totaux sommés, None sans ligne
    series: tuple
    e2e: object = None   # le nombre de tests de la ligne `ci_passage : phase e2e : <état> · N tests · …`, None sans cette ligne


class Phase(NamedTuple):
    nom: str
    etat: str
    lignes: list


class Verdict(NamedTuple):
    etat: str        # tenu, refuse ou non_concluant
    passage: str     # portable, base, e2e, mac, preuve, compte ou double
    details: tuple


# --- Lecture d'une ligne -------------------------------------------------------------------------------------------------------------------------

def lire_ligne_suite(ligne):
    """La suite d'une ligne du lanceur (« %-22s %5s tests · <verdict> »), ou None."""
    m = LIGNE_SUITE.match(ligne)
    if not m or ligne.startswith("ci_passage : "):   # « ci_passage : phase e2e : verte · 3 tests · 20 s » n'est pas une suite
        return None
    label = m.group("label")
    genre, nom = "python", label
    for suffixe, nom_du_genre in SUFFIXES:
        if label.endswith(" " + suffixe):
            genre, nom = nom_du_genre, label[: -len(suffixe) - 1].rstrip()
    n = m.group("n")
    return Suite(label, nom, genre, None if n == "?" else int(n), m.group("reste").startswith("ÉCHEC"))


def lire_ligne_sautes(ligne):
    """Les tests sautés d'une ligne « Tests sautés : <t> (suites Python <p>, branches shell <s>[, suites npm <c>]) », ou None."""
    m = LIGNE_SAUTES.match(ligne)
    if not m:
        return None
    return Sautes(int(m.group(1)), int(m.group(2)), int(m.group(3)), None if m.group(4) is None else int(m.group(4)))


def lire_ligne_total(ligne):
    """Le total d'une ligne « TOTAL : <t> tests dans <S> suites · … », ou None (ligne absente ou fin de ligne inconnue)."""
    m = LIGNE_TOTAL.match(ligne)
    if not m:
        return None
    reste = m.group("reste")
    if reste.startswith("tous réussis"):
        return Total(int(m.group(1)), int(m.group(2)), False, ())
    echec = TOTAL_EN_ECHEC.match(reste)
    if echec:
        return Total(int(m.group(1)), int(m.group(2)), True, tuple(echec.group("noms").split()))
    return None


# --- Lecture d'une sortie ------------------------------------------------------------------------------------------------------------------------

def _lignes(texte):
    return texte.splitlines() if isinstance(texte, str) else list(texte)


def _somme_sautes(liste):
    liste = [s for s in liste if s is not None]
    if not liste:
        return None
    npm = [s.npm for s in liste if s.npm is not None]
    return Sautes(sum(s.total for s in liste), sum(s.python for s in liste), sum(s.shell for s in liste), sum(npm) if npm else None)


def _somme_totaux(liste):
    liste = [t for t in liste if t is not None]
    if not liste:
        return None
    return Total(sum(t.tests for t in liste), sum(t.suites for t in liste), any(t.echecs for t in liste), tuple(n for t in liste for n in t.noms))


def lire_sortie(texte, etat=None):
    """La lecture d'une sortie du lanceur : une série par passage, close par sa ligne de total ; les lignes de suite et des tests sautés qui suivent la
    dernière ligne de total forment une dernière série sans total (preuve non concluante : l'arbre testé n'a pas fini ou parle une autre grammaire)."""
    series, suites, sautes, e2e = [], [], None, None
    for ligne in _lignes(texte):
        m_e2e = LIGNE_E2E.match(ligne)
        if m_e2e:
            e2e = int(m_e2e.group(1))
            continue
        suite = lire_ligne_suite(ligne)
        if suite is not None:
            suites.append(suite)
            continue
        saut = lire_ligne_sautes(ligne)
        if saut is not None:
            sautes = saut
            continue
        if ligne.startswith("TOTAL : "):
            series.append(Serie(tuple(suites), sautes, lire_ligne_total(ligne)))
            suites, sautes = [], None
    if suites or sautes is not None:
        series.append(Serie(tuple(suites), sautes, None))
    return Lecture(etat, tuple(s for serie in series for s in serie.suites), _somme_sautes([x.sautes for x in series]),
                   _somme_totaux([x.total for x in series]), tuple(series), e2e)


def decouper_phases(sortie):
    """(phases, reste) : la sortie d'un passage du conteneur coupée aux lignes `ci_passage : phase <p> : <état>`, chaque phase portant ses lignes
    (sa ligne de fin comprise) ; `reste` : les lignes après la dernière ligne de phase."""
    phases, courant = [], []
    for ligne in _lignes(sortie):
        courant.append(ligne)
        m = LIGNE_PHASE.match(ligne)
        if m:
            phases.append(Phase(m.group(1), m.group(2), courant))
            courant = []
    return phases, courant


def lire_passage(sortie):
    """{phase : Lecture} d'un passage du conteneur, dans l'ordre des lignes de phase."""
    phases, _ = decouper_phases(sortie)
    return {p.nom: lire_sortie(p.lignes, p.etat) for p in phases}


# --- Cohérence d'une phase -----------------------------------------------------------------------------------------------------------------------

def _cause(lecture, nom):
    """La cause de non-conclusion d'une phase (phrases de la conception D8), ou None. La phase de bout en bout n'imprime aucune ligne de suite : rien à lire."""
    if lecture.etat not in ("verte", "rouge") or nom == "e2e":
        return None
    if not lecture.series:
        return f"sortie illisible : {nom}"
    for serie in lecture.series:
        if serie.total is None:
            return f"sortie illisible : {nom}"
        if any(s.n is None for s in serie.suites):
            return f"ligne de suite sans compte : {nom}"
        if sum(s.n for s in serie.suites) != serie.total.tests or len(serie.suites) != serie.total.suites:
            return f"total incohérent : {nom}"
        if serie.suites and serie.sautes is None:
            return f"sortie illisible : {nom}"
        if serie.sautes is not None and serie.sautes.total != serie.sautes.python + serie.sautes.shell + (serie.sautes.npm or 0):
            return f"total incohérent : {nom}"
    return None


def _non_concluant(passage, cause):
    return Verdict("non_concluant", passage, (cause,))


def _comptes(lecture):
    """{étiquette : n} des suites d'une phase ; une étiquette qui revient (un passage par suite) est sommée."""
    comptes = {}
    for s in lecture.suites:
        comptes[s.label] = comptes.get(s.label, 0) + (s.n or 0)
    if lecture.e2e is not None:      # la ligne de la phase de bout en bout fournit une suite de nom `e2e` (R-20261118-10 (2))
        comptes["e2e"] = lecture.e2e
    return comptes


def _sautes_par_suite(lecture):
    """{étiquette de la suite : Sautes} d'une phase lancée une série par suite : la ligne des tests sautés d'une série est celle de ses suites (jointes par
    « + » s'il y en a plusieurs) ; une étiquette qui revient est sommée ; {} hors lecture ou sans ligne."""
    if lecture is None:
        return {}
    par_suite = {}
    for serie in lecture.series:
        if serie.sautes is None or not serie.suites:
            continue
        label = " + ".join(s.label for s in serie.suites)
        par_suite[label] = _somme_sautes([par_suite[label], serie.sautes]) if label in par_suite else serie.sautes
    return par_suite


# --- Compte comparé (D3) -------------------------------------------------------------------------------------------------------------------------

def _est_la_suite(label, nom):
    """Vrai quand l'étiquette `label` est celle de la suite `nom`, quel que soit son genre (« run_all », « run_all (shell) ») ; une série de plusieurs suites jointes par « + » compte si l'une l'est."""
    return any(_nom_de_la_suite(partie) == nom for partie in label.split(" + "))


def comparer_comptes(main, branche, sans_suite=None):
    """Compare les passages de main (`main`) et de la branche (`branche`) sur le même arbre, `{phase : Lecture}` de `lire_passage`, tolérance nulle :
    toute `(phase, suite)` de main est dans la branche avec au moins autant de tests, et les tests sautés de la branche ne dépassent pas ceux de main,
    phase par phase, puis partie par partie, jamais après somme ; dans la phase base (une série par suite), aussi suite par suite et partie par partie
    (`base tests sautés <partie> <suite> : <main> → <branche>`, toujours dit pour la suite qui monte, même quand la partie monte aussi dans la phase ; une suite
    nouvelle compte 0 sauté chez main, ses tests sautés sont donc une hausse, R-20261118-13). Une suite nouvelle ou une hausse ne sont pas une baisse ; une suite rouge ne fausse pas le compte (le train juge le rouge).
    `sans_suite` (change mechanical-proof-judge-tests, D2) : le nom d'une suite que le passage de main n'a pas lancée sur les mêmes tests que la branche (le dossier du lanceur substitué) :
    son nombre de tests, et ses tests sautés de la phase base suite par suite, ne sont pas comparés ; les tests sautés de chaque phase le restent tels quels, les autres suites aussi."""
    for passage in (main, branche):
        for nom, lecture in passage.items():
            cause = _cause(lecture, nom)
            if cause:
                return _non_concluant(nom, cause)
    details = []
    for nom, lecture in main.items():
        comptes_b = _comptes(branche[nom]) if nom in branche else {}
        for label, n_main in _comptes(lecture).items():
            if sans_suite and _est_la_suite(label, sans_suite):
                continue
            if label not in comptes_b:
                details.append(f"{nom} {label} : absente")
            elif comptes_b[label] < n_main:
                details.append(f"{nom} {label} : {n_main} → {comptes_b[label]}")

    def sautes(lecture, partie):
        return (getattr(lecture.sautes, partie) or 0) if lecture is not None and lecture.sautes is not None else 0
    for nom, lecture in main.items():      # phase par phase, jamais après somme : une hausse dans une phase n'est pas compensée par une baisse dans une autre
        for partie in PARTIES_SAUTEES:
            s_main, s_branche = sautes(lecture, partie), sautes(branche.get(nom), partie)
            if s_branche > s_main:
                details.append(f"{nom} tests sautés {partie} : {s_main} → {s_branche}")
        if nom == "base":      # R-20261118-13 : la phase base lance une série par suite, ses tests sautés sont aussi comparés suite par suite
            par_suite_main = _sautes_par_suite(lecture)
            par_suite_branche = _sautes_par_suite(branche.get("base"))
            for label in list(par_suite_main) + [x for x in par_suite_branche if x not in par_suite_main]:      # une suite nouvelle compte 0 sauté chez main
                if sans_suite and _est_la_suite(label, sans_suite):
                    continue
                for partie in PARTIES_SAUTEES:
                    s_main = getattr(par_suite_main.get(label), partie, 0) or 0
                    s_branche = getattr(par_suite_branche.get(label), partie, 0) or 0
                    if s_branche > s_main:
                        details.append(f"{nom} tests sautés {partie} {label} : {s_main} → {s_branche}")
    return Verdict("refuse" if details else "tenu", "compte", tuple(details))


# --- Témoins rouges (D2) -------------------------------------------------------------------------------------------------------------------------

PASSAGE_DU_TEMOIN = {"W1": "portable", "WM": "mac", "WP": "preuve", "W2": "base", "W3": "e2e"}

# Les étiquettes exactes que chaque témoin doit rendre rouges (D2, « Exact expectation »). Chaque témoin est dans le dossier d'une suite qui a déjà son outil
# homonyme : un dossier de suite neuf rendrait rouge la garde de correspondance entre les outils et les suites, et entrerait dans l'attente exacte.
ROUGES_ATTENDUS = {
    "W1": frozenset({"preuve_mecanique", "preuve_mecanique (shell)", "mothra (npm)"}),
    "WM": frozenset({"preuve_arbre (shell)"}),
    "W2": frozenset({"preuve_arbre"}),
}

_PYTHON_ROUGE = '''import unittest


class TemoinRouge(unittest.TestCase):
    def test_temoin_rouge(self):
        self.assertTrue(False, "témoin de la preuve mécanique : ce test doit être vu rouge")
'''

_SHELL_ROUGE = '''#!/bin/bash
# Témoin de la preuve mécanique : une suite shell volontairement rouge.
echo "témoin de la preuve mécanique : rouge voulu"
echo "0 réussis, 1 échec(s)"
exit 1
'''

_NPM_ROUGE = '''// Témoin de la preuve mécanique : un test volontairement faux, découvert par le test de la racine de Mothra.
import assert from "node:assert/strict";
import { test } from "node:test";

test("témoin rouge de la preuve mécanique", () => {
  assert.equal(1, 2);
});
'''

_PYTHON_BASE = '''import os
import unittest


class TemoinBase(unittest.TestCase):
    def test_temoin_base_rouge(self):
        # rouge seulement dans la phase de la base : le port de la base jetable n'est posé que par son lanceur
        self.assertEqual(os.environ.get("DBTEST_PORT", ""), "", "témoin de la preuve mécanique : rouge avec la base jetable")
'''

_E2E_ROUGE = '''// Témoin de la preuve mécanique : une attente volontairement fausse de la passe de bout en bout.
import { expect, test } from "../../mothra/node_modules/@playwright/test";

test("témoin rouge de la preuve mécanique", async () => {
  expect(1).toBe(2);
});
'''

TEMOINS = {
    "W1": {
        "tests/preuve_mecanique/test_temoin_rouge.py": _PYTHON_ROUGE,
        "tests/preuve_mecanique/test_temoin_rouge.sh": _SHELL_ROUGE,
        "mothra/test/temoin-preuve-mecanique.test.ts": _NPM_ROUGE,
    },
    "WM": {"tests/preuve_arbre/test_temoin_mac.sh": _SHELL_ROUGE},
    "W2": {"tests/preuve_arbre/test_temoin_base.py": _PYTHON_BASE},
    "W3": {"tests/e2e/temoin-rouge.spec.ts": _E2E_ROUGE},
}

# Les lignes que le témoin ajoute aux listes du lanceur, (liste, ligne) : `shell` la liste des suites shell, `mac` la liste des suites propres au Mac,
# `dbtest` les suites par défaut de la passe de la base.
# `attendu_shell` la liste figée SUITES_SHELL_D_AVANT de la garde du lanceur (tests/run_all) : sans elle, la garde « même liste qu'avant » rougirait (R-20261120-13).
LISTES_DES_TEMOINS = {
    "W1": (("shell", "tests/preuve_mecanique/test_temoin_rouge.sh preuve_mecanique bash"),
           # classé « portable après deux rejeux » : la suite témoin reste lancée, donc rouge, en phase portable (R-20261120-12) ; le commentaire n'est lu que par
           # le test du classement (tests/run_all), jamais par le lanceur
           ("mac", "# portable après deux rejeux : preuve_mecanique:shell # témoin de la preuve mécanique, rejeux sans objet"),
           ("attendu_shell", "tests/preuve_mecanique/test_temoin_rouge.sh preuve_mecanique bash")),
    "WM": (("shell", "tests/preuve_arbre/test_temoin_mac.sh preuve_arbre bash"),
           ("mac", "preuve_arbre:shell # témoin de la preuve mécanique, propre au Mac"),
           ("attendu_shell", "tests/preuve_arbre/test_temoin_mac.sh preuve_arbre bash")),
    "W2": (("dbtest", "preuve_arbre"),),
}


def _etats(lectures, noms):
    return all(nom in lectures for nom in noms)


def verdict_temoin(temoin, sortie, code, attendus=None):
    """Le verdict d'un témoin rouge (D2) : `temoin` parmi W1, W2, W3 (sortie d'un passage du conteneur) ou WM (sortie du lanceur sur le Mac) ; `code` : le code
    de la commande ; `attendus` : l'ensemble exact des étiquettes qui doivent être rouges (W1, W2, WM). Tenu : exactement le rouge attendu et, pour un
    passage du conteneur, les phases suivantes sautées. Un ensemble plus étroit ou plus large, un vert, des phases suivantes non sautées : refus.
    Une grammaire inconnue, un code autre que 0 et 1 : preuve non concluante."""
    passage = PASSAGE_DU_TEMOIN[temoin]
    attendus = frozenset(attendus or ())
    if temoin in ("W1", "W2", "WM") and not attendus:      # jamais de repli sur un ensemble vide : une phase rouge sans suite rouge serait tenue
        return _non_concluant(passage, f"appel invalide : ensemble attendu absent ({temoin})")
    if code not in (0, 1):
        return _non_concluant(passage, f"conteneur indisponible (code {code})" if temoin != "WM" else f"sortie illisible : {passage}")
    def refus_de(rouges, etats=(), voulus=()):
        """Le refus, avec d'abord chaque phase dont l'état n'est pas celui voulu, puis les étiquettes rouges en trop et celles qui manquent (R-20261120-12 et
        R-20261120-17, N2) : la raison du refus les nomme."""
        details = [f"phase {nom} : {lu} au lieu de {voulu}" for nom, lu, voulu in zip(PHASES, etats, voulus) if lu != voulu]
        if rouges - attendus:
            details.append("rouges en plus : " + ", ".join(sorted(rouges - attendus)))
        if attendus - rouges:
            details.append("rouges manquantes : " + ", ".join(sorted(attendus - rouges)))
        return Verdict("refuse", passage, tuple(details))
    refus = Verdict("refuse", passage, ())
    if temoin == "WM":
        lecture = lire_sortie(sortie, "rouge" if code == 1 else "verte")
        cause = _cause(lecture, passage)
        if cause:
            return _non_concluant(passage, cause)
        rouges = frozenset(s.label for s in lecture.suites if s.rouge)
        noms = frozenset(s.nom for s in lecture.suites if s.rouge)
        ok = code == 1 and rouges == attendus and lecture.total is not None and lecture.total.echecs \
            and frozenset(lecture.total.noms) == noms
        return Verdict("tenu", passage, ()) if ok else refus_de(rouges)
    lectures = lire_passage(sortie)
    if not _etats(lectures, PHASES):
        return _non_concluant(passage, f"sortie illisible : {passage}")
    for nom in PHASES:
        cause = _cause(lectures[nom], nom)
        if cause:
            return _non_concluant(nom, cause)
    etats = tuple(lectures[nom].etat for nom in PHASES)
    rouges = {nom: frozenset(s.label for s in lectures[nom].suites if s.rouge) for nom in PHASES}
    if temoin == "W1":
        voulus = ("rouge", "sautée", "sautée")
        ok = etats == voulus and rouges["portable"] == attendus
        refus = refus_de(rouges["portable"], etats, voulus)
    elif temoin == "W2":
        voulus = ("verte", "rouge", "sautée")
        ok = etats == voulus and rouges["base"] == attendus
        refus = refus_de(rouges["base"], etats, voulus)
    else:
        voulus = ("verte", "verte", "rouge")
        ok = etats == voulus
        refus = Verdict("refuse", passage, tuple(f"phase {nom} : {lu} au lieu de {v}" for nom, lu, v in zip(PHASES, etats, voulus) if lu != v))
    return Verdict("tenu", passage, ()) if ok and code == 1 else refus


def _reponse_de_la_preuve(reponse):
    """('aucune' | 'conteneur' | None) d'une réponse (code, sortie) de la preuve d'un arbre : aucune = code 1 et le mot `aucune`, conteneur = code 0 et le
    mot `conteneur` ; tout le reste est une grammaire inconnue."""
    code, sortie = reponse
    mot = sortie.strip()
    if (code, mot) == (1, "aucune"):
        return "aucune"
    if (code, mot) == (0, "conteneur"):
        return "conteneur"
    return None


def verdict_preuve(sans_preuve, avec_preuve):
    """Le verdict de la sonde de la preuve d'un arbre (WP, D2) : `sans_preuve` et `avec_preuve` sont les réponses (code, sortie) de l'outil de la branche sur un
    arbre qui n'a que la phase portable (aucune preuve attendue) et sur le même arbre avec les trois phases et la ligne du Mac (`conteneur` attendu, le
    contrôle positif qui refuse un « toujours aucune »)."""
    a, b = _reponse_de_la_preuve(sans_preuve), _reponse_de_la_preuve(avec_preuve)
    if a is None or b is None:
        return _non_concluant("preuve", "sortie illisible : preuve")
    return Verdict("tenu" if (a, b) == ("aucune", "conteneur") else "refuse", "preuve", ())


# --- Choix des passages (D1, D2) -----------------------------------------------------------------------------------------------------------------

PASSAGES_PAR_CHEMIN = {
    "tests/run_all.sh": ("W1", "WM"),
    "ci/passage.sh": ("W1", "W2", "W3"),
    "tools/preuve_arbre.py": ("WP",),
    "tools/ci_local.sh": ("W1",),    # R-20261204-28 : W1 ne se lance que pour ces quatre chemins
}
ORDRE_DES_PASSAGES = ("W1", "WM", "WP", "W2", "W3")


def choisir_passages(chemins):
    """Les passages de témoin à lancer d'après les chemins touchés, dans l'ordre de la conception (D6) : l'union des passages de chaque chemin. Pour chaque chemin de `chemins` l'union prend `PASSAGES_PAR_CHEMIN.get(c, ())`. R-20261204-28 : W1 ne vient que de tests/run_all.sh, ci/passage.sh,
    tools/preuve_arbre.py et tools/ci_local.sh ; un choix peut être vide (aucun repli sur W1 pour un autre chemin)."""
    # R-20261204-28 : plus de repli sur W1 pour un chemin sans témoin ; W1 ne vient que de tests/run_all.sh, ci/passage.sh, tools/preuve_arbre.py (WP, W1 par la liste) ou tools/ci_local.sh
    voulus = {p for chemin in chemins for p in PASSAGES_PAR_CHEMIN.get(chemin, ())}
    return tuple(p for p in ORDRE_DES_PASSAGES if p in voulus)


# --- Listes du lanceur que le témoin complète (D2) -----------------------------------------------------------------------------------------------

def inserer_ligne_shell(texte, ligne):
    """Insère `ligne` (« <chemin> <nom> <interprète> ») à sa place triée par chemin parmi les lignes de données de la liste des suites shell : avant la
    première ligne dont le chemin est plus grand, sinon après la dernière. Une liste sans ligne de données : ValueError (le témoin est impossible)."""
    lignes = texte.splitlines()
    donnees = [i for i, l in enumerate(lignes) if l.strip() and not l.lstrip().startswith("#")]
    if not donnees:
        raise ValueError("liste des suites shell sans ligne de données")
    chemin = ligne.split()[0]
    place = next((i for i in donnees if lignes[i].split()[0] > chemin), donnees[-1] + 1)
    lignes.insert(place, ligne)
    return "\n".join(lignes) + "\n"


def ajouter_ligne_mac(texte, ligne):
    """Ajoute `ligne` à la fin de la liste des suites propres au Mac."""
    return texte + ("" if texte == "" or texte.endswith("\n") else "\n") + ligne + "\n"


REPERE_ATTENDU_SHELL = "SUITES_SHELL_D_AVANT = {"


def ajouter_attendu_shell(texte, ligne):
    """Ajoute `ligne` (« <chemin> <nom> <interprète> ») à la liste figée SUITES_SHELL_D_AVANT du texte de la garde du lanceur, avant son accolade fermante. Le repère
    d'ouverture doit figurer exactement une fois et l'accolade fermante (une ligne `}` seule) doit suivre : sinon ValueError (le témoin est impossible), jamais
    un remplacement silencieux."""
    if texte.count(REPERE_ATTENDU_SHELL) != 1:
        raise ValueError(f"repère {REPERE_ATTENDU_SHELL} absent ou multiple ({texte.count(REPERE_ATTENDU_SHELL)})")
    lignes = texte.split("\n")
    debut = next(i for i, l in enumerate(lignes) if REPERE_ATTENDU_SHELL in l)
    # la première ligne non indentée après le repère doit être l'accolade fermante : jamais un `}` plus loin, d'une autre structure (R-20261120-17, N1)
    fin = next((i for i in range(debut + 1, len(lignes)) if lignes[i] and not lignes[i][0].isspace()), None)
    if fin is None or lignes[fin] != "}":
        raise ValueError("accolade fermante de SUITES_SHELL_D_AVANT absente : la première ligne non indentée après le repère n'est pas `}`")
    chemin, nom, interprete = ligne.split()
    lignes.insert(fin, f'    ("{chemin}", "{nom}", "{interprete}"),')
    return "\n".join(lignes)


def ajouter_suite_dbtest(texte, nom):
    """Ajoute `nom` à la ligne `SUITES_PAR_DEFAUT=(…)` du lanceur de la base. Ligne absente : ValueError (le témoin est impossible)."""
    ligne = re.compile(r"^(SUITES_PAR_DEFAUT=\()(.*?)(\)[ \t]*)$", re.MULTILINE)
    if not ligne.search(texte):
        raise ValueError("ligne SUITES_PAR_DEFAUT absente")
    return ligne.sub(lambda m: f"{m.group(1)}{m.group(2)} {nom}{m.group(3)}", texte, count=1)


# =================================================================================================================================================
# Orchestration (tranche T2) : worktrees témoin et de compte, passages, sonde de la preuve d'un arbre, attestation, sous-commande `run`.
# =================================================================================================================================================

GIT_DELAI = 300
_GIT_RETIRES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS",
                "GIT_ICASE_PATHSPECS")
GABARIT_DE_LA_LISTE_MAC = "edition/templates/tests/suites_mac.txt"
FICHIER_DE_LA_LISTE = {"shell": "tests/suites_shell.txt", "mac": "tests/suites_mac.txt", "dbtest": "tools/dbtest.sh",
                       "attendu_shell": "tests/run_all/test_run_all.py"}


class NonConcluant(Exception):
    """Une cause de non-conclusion (code 86) : `passage` est un mot de l'enregistrement du train, `cause` une phrase de la conception D8."""

    def __init__(self, passage, cause):
        super().__init__(cause)
        self.passage = passage
        self.cause = cause

    def verdict(self):
        return Verdict("non_concluant", self.passage, (self.cause,))


class Ecrits(NamedTuple):
    """Ce qu'une écriture de témoins a laissé dans un worktree : les chemins des témoins, les listes complétées, les dossiers créés."""
    chemins: tuple
    listes: tuple
    dossiers: tuple


def _env_git():
    env = {k: v for k, v in os.environ.items() if k not in _GIT_RETIRES}
    env["LC_ALL"] = "C"
    return env


def _git(depot, *args, octets=False):
    """(code, sortie) d'une commande Git sur `depot` ; 127 quand Git ne peut pas tourner. Jamais d'option de force."""
    try:
        r = subprocess.run(["git", "-C", str(depot), *args], capture_output=True, text=not octets, timeout=GIT_DELAI, env=_env_git(),
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return 127, (b"" if octets else "")
    return r.returncode, r.stdout


def creer_worktree(depot, chemin, sommet):
    """Un worktree jetable de `depot`, détaché sur `sommet` (D2) : le détachement n'écrit aucune référence. Sans worktree : non concluant."""
    code, _ = _git(depot, "worktree", "add", "--detach", "--quiet", str(chemin), sommet)
    if code != 0:
        raise NonConcluant("preuve", "worktree témoin non créé")


def retirer_worktree(depot, chemin):
    """Retire le worktree SANS force : un worktree qui garde des fichiers n'est pas retiré (le rapport dit False), jamais emporté de force."""
    code, _ = _git(depot, "worktree", "remove", str(chemin))
    return code == 0 and not Path(chemin).exists()


def _dossiers_manquants(racine, chemin):
    """Les dossiers que l'écriture de `chemin` sous `racine` créera, du plus haut au plus bas."""
    manquants, parent = [], (Path(racine) / chemin).parent
    while parent != Path(racine) and not parent.exists():
        manquants.append(parent)
        parent = parent.parent
    return list(reversed(manquants))


def ecrire_temoins(worktree, temoins):
    """Écrit les témoins `temoins` (parmi W1, WM, W2, W3 ; liste de mots) dans `worktree` depuis les constantes de l'outil, jamais depuis la branche, puis les ajoute
    à l'index de CE worktree (aucun commit, aucune référence). Le nom de chaque témoin est vérifié absent de l'arbre du train, et du disque, AVANT toute écriture :
    un nom présent est non concluant (`témoin impossible : <chemin> existe dans l'arbre du train`). Rend les `Ecrits`, pour `retablir`."""
    wt = Path(worktree)
    code, sortie = _git(wt, "ls-tree", "-r", "--name-only", "HEAD")
    if code != 0:
        raise NonConcluant("preuve", "sortie illisible : preuve")
    dans_l_arbre = set(sortie.splitlines())
    for temoin in temoins:
        for chemin in TEMOINS.get(temoin, {}):
            if chemin in dans_l_arbre or (wt / chemin).exists():
                raise NonConcluant(PASSAGE_DU_TEMOIN[temoin], f"témoin impossible : {chemin} existe dans l'arbre du train")
    listes = {}
    for temoin in temoins:
        for liste, ligne in LISTES_DES_TEMOINS.get(temoin, ()):
            fichier = FICHIER_DE_LA_LISTE[liste]
            try:
                texte = listes[fichier] if fichier in listes else (wt / fichier).read_text(encoding="utf-8")
                if liste == "shell":
                    texte = inserer_ligne_shell(texte, ligne)
                elif liste == "mac":
                    texte = ajouter_ligne_mac(texte, ligne)
                elif liste == "attendu_shell":
                    try:
                        texte = ajouter_attendu_shell(texte, ligne)
                    except ValueError as e:      # repère absent ou multiple : échec franc, avec la cause
                        raise NonConcluant(PASSAGE_DU_TEMOIN[temoin], f"témoin impossible : {fichier} : {e}") from None
                else:
                    texte = ajouter_suite_dbtest(texte, ligne)
            except (OSError, UnicodeDecodeError, ValueError):
                raise NonConcluant(PASSAGE_DU_TEMOIN[temoin], f"témoin impossible : {fichier} illisible") from None
            listes[fichier] = texte
    chemins = [c for temoin in temoins for c in TEMOINS.get(temoin, {})]
    dossiers = []
    for chemin in chemins:
        for dossier in _dossiers_manquants(wt, chemin):
            if dossier not in dossiers:
                dossiers.append(dossier)
    for temoin in temoins:
        for chemin, contenu in TEMOINS.get(temoin, {}).items():
            cible = wt / chemin
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_text(contenu, encoding="utf-8")
    gabarit = GABARIT_DE_LA_LISTE_MAC
    if FICHIER_DE_LA_LISTE["mac"] in listes and gabarit in dans_l_arbre and gabarit not in listes:
        try:    # le gabarit publié reçoit la ligne du témoin sur son propre texte : jamais la liste privée recopiée (elle porte des suites exclues de l'édition)
            texte = (wt / gabarit).read_text(encoding="utf-8")
            for temoin in temoins:
                for liste, ligne in LISTES_DES_TEMOINS.get(temoin, ()):
                    if liste == "mac":
                        texte = ajouter_ligne_mac(texte, ligne)
        except (OSError, UnicodeDecodeError, ValueError):
            raise NonConcluant("preuve", f"témoin impossible : {gabarit} illisible") from None
        listes[gabarit] = texte
    for fichier, texte in listes.items():
        (wt / fichier).write_text(texte, encoding="utf-8")
    code, _ = _git(wt, "add", "--", *chemins, *listes)
    if code != 0:
        raise NonConcluant("preuve", "sortie illisible : preuve")
    return Ecrits(tuple(chemins), tuple(listes), tuple(dossiers))


def retablir(worktree, ecrits, sommet):
    """Remet `worktree` au sommet du train : l'index est remis au sommet, les listes complétées sont restaurées depuis le sommet, les fichiers des témoins sont retirés
    par leurs chemins connus, les dossiers que l'écriture a créés aussi. Rend True quand le worktree est propre ensuite."""
    wt = Path(worktree)
    _git(wt, "read-tree", sommet)
    if ecrits.listes:
        _git(wt, "checkout", "-q", sommet, "--", *ecrits.listes)
    for chemin in ecrits.chemins:
        try:
            (wt / chemin).unlink()
        except FileNotFoundError:
            pass
    for dossier in reversed(ecrits.dossiers):
        try:
            dossier.rmdir()
        except OSError:
            pass
    code, sortie = _git(wt, "status", "--porcelain")
    return code == 0 and sortie == ""


ARBRE_VIDE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"      # l'arbre vide de Git : aucune ligne `pmzilla-run-mac-ok` ne le porte


def isoler_la_tete(worktree):
    """Isole la passe Mac d'un worktree de toute empreinte (R-20261118-07, B1) : `tests/run_all.sh --mac` retire de `pmzilla-run-mac-ok` (dossier Git commun à tous les
    worktrees) la ligne de l'arbre de HEAD et la réécrit quand le worktree est propre. La tête du worktree pointe donc, le temps de la passe, un commit d'arbre vide (un
    objet seul, aucune référence : la tête d'un worktree détaché n'est pas une référence) : aucune ligne n'existe pour cet arbre, et l'index, qui garde les fichiers du
    train, rend le worktree non propre, donc sans écriture. Rend la tête d'avant, pour `remettre_la_tete`. Impossible : non concluant, jamais une passe sans isolement."""
    code, tete = _git(worktree, "rev-parse", "--verify", "-q", "HEAD")
    if code != 0 or not tete.strip():
        raise NonConcluant("compte", "empreinte du Mac non isolée")
    code, commit = _git(worktree, "-c", "user.name=preuve-mecanique", "-c", "user.email=preuve-mecanique@example.invalid", "-c", "commit.gpgsign=false",
                        "commit-tree", ARBRE_VIDE, "-m", "preuve mécanique : tête vide le temps d'une passe Mac")
    if code != 0 or not commit.strip():
        raise NonConcluant("compte", "empreinte du Mac non isolée")
    code, _ = _git(worktree, "reset", "--soft", commit.strip())
    if code != 0:
        raise NonConcluant("compte", "empreinte du Mac non isolée")
    return tete.strip()


def remettre_la_tete(worktree, tete):
    """Remet la tête du worktree sur `tete` (l'index et les fichiers ne bougent pas) ; True quand c'est fait."""
    code, _ = _git(worktree, "reset", "--soft", tete)
    return code == 0


def substituer_fichier(depot, worktree, chemin, ref):
    """Remplace `chemin` du worktree de compte par celui de `ref` (origin/main) lu dans `depot`, puis l'ajoute à l'index de ce worktree seul (D3 : le tests/run_all.sh
    de main juge le même arbre). Une référence inconnue : non concluant."""
    code, contenu = _git(depot, "show", f"{ref}:{chemin}", octets=True)
    if code != 0:
        raise NonConcluant("compte", "sortie illisible : compte")
    (Path(worktree) / chemin).write_bytes(contenu)
    code, _ = _git(worktree, "add", "--", chemin)
    if code != 0:
        raise NonConcluant("compte", "sortie illisible : compte")


# Les juges que le passage M substitue dans le worktree de compte et le dossier de leurs propres tests, substitué avec eux (D1 de mechanical-proof-judge-tests, R-20261130-05 (1)).
# Un juge neuf que M substitue y a sa ligne, dans le change qui le substitue. Limite déclarée (D5) : les nouveaux tests du lanceur ne sont plus lancés par main, la branche est jugée
# sur eux par les témoins seuls (R-20261204-26 : plus de passage B). Remplace : la substitution du seul tests/run_all.sh (R-20261118-20) ; retrait : si l'auteur revient au lanceur seul.
JUGES_ET_LEURS_TESTS = {"tests/run_all.sh": "tests/run_all/"}


def _fichiers_du_dossier(depot, ref, dossier):
    """Les fichiers de `dossier` à `ref`, triés ; illisible : non concluant. Un dossier absent rend ()."""
    code, sortie = _git(depot, "ls-tree", "-r", "--name-only", ref, "--", dossier)
    if code != 0:
        raise NonConcluant("compte", "sortie illisible : compte")
    return tuple(sorted(ligne for ligne in sortie.splitlines() if ligne))


def substituer_dossier(depot, worktree, dossier, ref, sommet):
    """Fait de `dossier` du worktree de compte exactement celui de `ref` (origin/main) : ses fichiers sont écrits et ajoutés à l'index de ce worktree seul, ceux du sommet du
    train que main n'a pas sont retirés des fichiers et de l'index (aucun commit, aucune référence, aucun autre worktree). Rend les `Ecrits` pour `retablir` : les fichiers de main
    que le sommet n'a pas (retirés par leurs chemins connus, jamais un nettoyage du dossier) et le dossier à reprendre du sommet. `ref` sans ce dossier : non concluant."""
    de_main = _fichiers_du_dossier(depot, ref, dossier)
    if not de_main:
        raise NonConcluant("compte", "sortie illisible : compte")
    du_sommet = _fichiers_du_dossier(depot, sommet, dossier)
    code, _ = _git(worktree, "checkout", "-q", ref, "--", dossier)
    if code != 0:
        raise NonConcluant("compte", "sortie illisible : compte")
    en_trop = [f for f in du_sommet if f not in de_main]
    if en_trop:
        code, _ = _git(worktree, "rm", "-q", "--", *en_trop)
        if code != 0:
            raise NonConcluant("compte", "sortie illisible : compte")
    return Ecrits(tuple(f for f in de_main if f not in du_sommet), (dossier,), ())


# --- Sonde WP : la preuve d'un arbre de la branche, lancée pour de vrai (D2) -------------------------------------------------------------------------

SONDE_DELAI = 120


def sonder_preuve(outil, python=None):
    """La sonde réelle de l'outil de preuve d'un arbre de la branche (`outil`, chemin de son fichier) : un dépôt Git jetable et un dossier de données jetable,
    l'outil lancé comme un processus enfant isolé (`python -I`) sur un arbre qui n'a que la phase portable (aucune preuve attendue), puis sur le même arbre avec
    les trois phases et la ligne du Mac (`conteneur` attendu : le contrôle positif). Rend le verdict de `verdict_preuve`. Rien n'est écrit hors des dossiers
    jetables, retirés à la fin."""
    with tempfile.TemporaryDirectory(prefix="preuve-mecanique-") as dossier:
        racine = Path(dossier)
        depot, donnees = racine / "depot", racine / "donnees"
        depot.mkdir()
        (donnees / "ci").mkdir(parents=True)
        code, _ = _git(depot, "init", "-q")
        code_arbre, sortie = _git(depot, "write-tree")
        code_commun, commun = _git(depot, "rev-parse", "--path-format=absolute", "--git-common-dir")
        if code != 0 or code_arbre != 0 or code_commun != 0 or not sortie.strip():
            return Verdict("non_concluant", "preuve", ("sortie illisible : preuve",))
        arbre = sortie.strip()
        (Path(commun.strip()) / "pmzilla-run-mac-ok").write_text(arbre + "\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in _GIT_RETIRES}
        env["PMZILLA_LAB_DATA"] = str(donnees)
        reponses = []
        for phases in ("portable", "portable,base,e2e"):
            (donnees / "ci" / "preuves").write_text(f"{arbre}\tcle-d-essai\t{phases}\n", encoding="utf-8")
            try:
                r = subprocess.run([python or sys.executable, "-I", str(outil), arbre, "--worktree", str(depot)], capture_output=True, text=True,
                                   timeout=SONDE_DELAI, env=env, cwd=str(depot), stdin=subprocess.DEVNULL)
                reponses.append((r.returncode, r.stdout))
            except (OSError, subprocess.SubprocessError):
                reponses.append((127, ""))
        return verdict_preuve(*reponses)


# --- Passages (D2, D3) ---------------------------------------------------------------------------------------------------------------------------

PLACES = 2   # au plus deux passages en même temps : les deux places du conteneur du profil à huit processeurs (D3)
ATTESTATIONS = "preuves-mecaniques"
TEMOINS_VUS = "preuves-mecaniques-temoins"
UN_AN = 365 * 86400
SUBSTITUTIONS = ("FINISH_TRAIN_CI", "FINISH_TRAIN_RUNNER")   # un gate substitué n'est jamais une preuve (D6)
FORME_DATE = "%Y-%m-%dT%H:%M:%SZ"


class Demande(NamedTuple):
    """Ce que l'outil reçoit du train : le dépôt qui porte les objets du train, le sommet du train, le sommet et la base de la branche, le dossier des worktrees,
    le ci_local.sh de l'arbre d'exécution (les juges de main), le dossier `ci` des attestations, l'environnement des passages, l'horloge et, quand le train les
    donne, les sorties de son gate (conteneur et Mac) pour ne pas le rejouer."""
    depot: object
    sommet_train: str
    sommet_branche: str
    base: str
    worktrees: object
    ci_local: object
    dossier_ci: object
    env: object = None
    maintenant: object = None
    sortie_gate: object = None        # (code, texte) du passage du conteneur du gate
    sortie_gate_mac: object = None    # (code, texte) de la passe Mac du gate
    ref_main: str = "origin/main"
    essai: bool = False
    attendus: object = None           # {témoin : ensemble de libellés rouges} ; ROUGES_ATTENDUS sinon
    outil_preuve_main: object = None  # le tools/preuve_arbre.py de l'arbre d'exécution (main) pour la sonde WP de main (D9) ; celui qui est à côté de cet outil sinon


class Resultat(NamedTuple):
    verdict: Verdict
    lignes: tuple          # une ligne `témoin vu rouge : <passage>` par témoin tenu
    attestation: object    # l'état écrit (tenue ou auteur), None quand aucune ligne n'a été écrite
    residus: tuple = ()    # les worktrees que le retrait sans force n'a pas pu retirer


def _env_de(demande):
    return dict(demande.env) if demande.env is not None else dict(os.environ)


def _maintenant(demande):
    return demande.maintenant if demande.maintenant is not None else time.time()


def lancer(commande, cwd, env):
    """(code, sortie réunie) d'une commande ; 127 quand elle ne peut pas tourner. Aucun délai : un passage attend sa place dans la file du conteneur."""
    try:
        r = subprocess.run(commande, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                           stdin=subprocess.DEVNULL)
    except OSError:
        return 127, ""
    return r.returncode, r.stdout


def passage_conteneur(ci_local, worktree, env):
    """Le passage du conteneur sur l'arbre de travail du worktree, sans rien écrire (`run --travail` : ni preuve, ni verdict, ni rapport)."""
    return lancer(["bash", str(ci_local), "run", "--travail"], worktree, env)


def passage_mac(worktree, env):
    """La passe Mac du lanceur du worktree."""
    return lancer(["bash", "tests/run_all.sh", "--mac"], worktree, env)


def lancer_en_parallele(taches, maximum=PLACES):
    """{nom : résultat} des `taches` (liste de (nom, appelable)), au plus `PLACES` à la fois, jamais plus."""
    with ThreadPoolExecutor(max_workers=max(1, min(maximum, PLACES))) as pool:
        futures = [(nom, pool.submit(fonction)) for nom, fonction in taches]
        return {nom: futur.result() for nom, futur in futures}


def chemins_touches(depot, base, sommet):
    """Les chemins que la branche touche depuis sa base (`git diff --name-only`, sans détection de renommage)."""
    code, sortie = _git(depot, "diff", "--name-only", "--no-renames", base, sommet)
    if code != 0:
        raise NonConcluant("preuve", "sortie illisible : preuve")
    return tuple(sortie.splitlines())


def _arbre_du_train(demande):
    code, sortie = _git(demande.depot, "rev-parse", f"{demande.sommet_train}^{{tree}}")
    if code != 0 or not sortie.strip():
        raise NonConcluant("preuve", "sortie illisible : preuve")
    return sortie.strip()


ROLES_DES_WORKTREES = ("temoin", "compte", "base", "basemac")


def noms_des_worktrees(worktrees, sommet_train):
    """{rôle : chemin} des worktrees jetables d'un train (R6, conception D2) : `<dossier des worktrees>/<rôle>-<12 premiers caractères du sommet du train>`, jamais un
    pid ni une heure, pour que le train inscrive ces noms dans le verrou de fin avant leur création. `temoin` : l'étape des témoins ;
    `compte` : le passage M ; `base` : le passage de la base dans le conteneur ; `basemac` : sa passe Mac. Un nom déjà pris (un résidu) rend la création impossible :
    non concluant, jamais un retrait forcé."""
    return {role: Path(worktrees) / f"{role}-{sommet_train[:12]}" for role in ROLES_DES_WORKTREES}


def _chemin_worktree(demande, role):
    return noms_des_worktrees(demande.worktrees, demande.sommet_train)[role]


# --- Attestation (D6) ----------------------------------------------------------------------------------------------------------------------------

def _horodatage(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(FORME_DATE)


def _perimee(ligne, maintenant):
    """True quand la ligne porte une date lisible de plus d'un an ; une ligne sans date lisible est gardée."""
    try:
        date = datetime.datetime.strptime(ligne.split("\t")[-1], FORME_DATE).replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return False
    return date.timestamp() < maintenant - UN_AN


def _ajouter_ligne(dossier, nom, champs, maintenant):
    """Ajoute une ligne `<champs><TAB><date UTC>` au fichier `nom` du dossier, purge les lignes de plus d'un an, remplace le fichier d'un coup (fichier temporaire
    renommé), propriétaire seul."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / nom
    gardees = []
    try:
        gardees = [l for l in fichier.read_text(encoding="utf-8").splitlines() if l and not _perimee(l, maintenant)]
    except (OSError, UnicodeDecodeError):
        pass
    gardees.append("\t".join([*champs, _horodatage(maintenant)]))
    temporaire = dossier / f".{nom}.{os.getpid()}.tmp"
    fd = os.open(str(temporaire), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as sortie:
        sortie.write("\n".join(gardees) + "\n")
    os.replace(temporaire, fichier)


def ecrire_attestation(dossier_ci, arbre, sommet, etat, maintenant, env, essai=False):
    """Écrit la ligne `<arbre du train><TAB><sommet de la branche><TAB><état><TAB><date UTC>` dans `ci/preuves-mecaniques` du dossier de données, et purge les lignes
    de plus d'un an. Jamais en essai, jamais quand FINISH_TRAIN_CI ou FINISH_TRAIN_RUNNER est posée (un gate substitué n'est jamais une preuve) : rend alors False.
    Seul cet outil l'écrit, jamais le shell du train ni une session. Les appelants de l'outil ne passent aucun argument qui l'écrive."""
    if essai or any(variable in env for variable in SUBSTITUTIONS):
        return False
    _ajouter_ligne(dossier_ci, ATTESTATIONS, [arbre, sommet, etat], maintenant)
    return True


def _marquer_temoins(dossier_ci, arbre, sommet, maintenant):
    """Note que les témoins de cet arbre et de ce sommet ont été vus rouges : l'étape du compte ne l'écrit qu'à cette condition. Ce n'est pas une preuve."""
    _ajouter_ligne(dossier_ci, TEMOINS_VUS, [arbre, sommet], maintenant)


def _temoins_vus(dossier_ci, arbre, sommet):
    try:
        texte = (Path(dossier_ci) / TEMOINS_VUS).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return any(l.split("\t")[:2] == [arbre, sommet] for l in texte.splitlines())


# --- Étape des témoins (D2, D6) ------------------------------------------------------------------------------------------------------------------

def _passer_temoin(demande, worktree, temoin, env):
    """Le verdict d'un témoin : les témoins sont écrits dans le worktree, le passage de la branche tourne, le worktree est remis au sommet du train."""
    if temoin == "WP":
        v = sonder_preuve(Path(worktree) / "tools" / "preuve_arbre.py")
        if v.etat != "tenu":
            return v
        # passage M (D9, R-20261118-20 ; R-20261204-26) : les deux mêmes sondes avec l'outil de main, qui doit les tenir aussi ; la sonde de la branche ne lève jamais un refus de main
        outil_main = demande.outil_preuve_main or Path(__file__).resolve().parent / "preuve_arbre.py"
        v_main = sonder_preuve(outil_main)
        if v_main.etat == "refuse":
            return Verdict("refuse", "double", ("passage M rouge avec l'outillage de main (WP)",))
        return v_main
    ecrits = ecrire_temoins(worktree, [temoin])
    try:
        if temoin == "WM":
            code, sortie = passage_mac(worktree, env)
        else:
            code, sortie = passage_conteneur(Path(worktree) / "tools" / "ci_local.sh", worktree, env)
        return verdict_temoin(temoin, sortie, code, (demande.attendus or ROUGES_ATTENDUS).get(temoin))
    finally:
        retablir(worktree, ecrits, demande.sommet_train)


def _comptes_requis(chemins):
    """M1 pour toute branche de la voie mécanique (R-20261118-26, R-20261118-41 (3)) : le compte, la lecture des lignes `Test-retire:` et la comparaison à la base tournent dès
    que la branche touche un chemin de l'ensemble admis de tools/finish_checks.py (CHEMINS_ADMIS, lu là, jamais recopié), tools/preuve_arbre.py seul compris ; l'étape des
    témoins n'écrit donc jamais une ligne `tenue`. Ensemble illisible : vrai (le compte est requis, le doute n'atteste jamais)."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import finish_checks
        admis = finish_checks.CHEMINS_ADMIS
    except Exception:
        return True
    return any(c in admis for c in chemins)


def _touche_le_reserve(chemins):
    """Vrai quand la branche touche un chemin de l'ensemble réservé de tools/finish_checks.py (CHEMINS_RESERVES, D1) ou de l'ensemble sans attestation (CHEMINS_SANS_ATTESTATION, D3c du retrait de l'ancien) : l'outil n'écrit alors aucune ligne `tenue`, la politique et
    le train de l'auteur décident (R-20261118-24, Q7). L'ensemble n'est lu que dans ce module de main, jamais dans
    la branche, un argument ou une variable ; illisible : vrai (le doute n'atteste jamais une ligne `tenue`, mais n'empêche jamais `tests-retires`, D2 du retrait de l'ancien).
    Seuls les chemins changés comptent."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import finish_checks
        reserves = frozenset(finish_checks.CHEMINS_RESERVES) | frozenset(finish_checks.CHEMINS_SANS_ATTESTATION)
    except Exception:
        return True
    # D2 du retrait de l'ancien : le doute (ensemble illisible) rend vrai, et l'appelant écrit quand même `tests-retires`
    return any(c in reserves for c in chemins)


def etape_temoins(demande):
    """L'étape des témoins : choisit les passages d'après les chemins que la branche touche, lance chacun dans le worktree témoin (détaché sur le sommet du train,
    un témoin à la fois), puis retire le worktree sans force. Quand tout est tenu : la note des témoins vus, que l'étape du compte lit, jamais une attestation (M1 s'applique
    à toute branche de la voie mécanique, la sonde de la preuve d'un arbre seule comprise). Rend un `Resultat` ; 85 et 86 n'écrivent aucune ligne."""
    env = _env_de(demande)
    try:
        chemins = chemins_touches(demande.depot, demande.base, demande.sommet_branche)
        passages = choisir_passages(chemins)
        arbre = _arbre_du_train(demande)
    except NonConcluant as e:
        return Resultat(e.verdict(), (), None)
    verdict, lignes, residus = Verdict("tenu", "preuve", ()), [], []
    if passages:
        worktree, cree = _chemin_worktree(demande, "temoin"), False
        try:
            creer_worktree(demande.depot, worktree, demande.sommet_train)
            cree = True
            for temoin in passages:
                v = _passer_temoin(demande, worktree, temoin, env)
                if v.etat != "tenu":
                    verdict = v
                    break
                lignes.append(f"témoin vu rouge : {v.passage}")
        except NonConcluant as e:
            verdict = e.verdict()
        finally:
            if cree and not retirer_worktree(demande.depot, worktree):
                residus.append(str(worktree))
    if verdict.etat == "tenu" and passages:      # un passage de témoin vient d'un chemin de l'ensemble admis : le compte est requis (M1), l'attestation est écrite par lui seul
        _marquer_temoins(demande.dossier_ci, arbre, demande.sommet_branche, _maintenant(demande))
    return Resultat(verdict, tuple(lignes), None, tuple(residus))


# --- Retrait délibéré d'un test (R-20261118-07, M1 ; D3) -----------------------------------------------------------------------------------------

LIGNE_DECLARATION = re.compile(r"^Test-retire:[ \t]+(?P<suite>[A-Za-z0-9_-]+)[ \t]+(?P<test>\S.*?)[ \t]*$")
DECLARATION_ILLISIBLE = "déclaration de test retiré illisible"


class Baisse(NamedTuple):
    etat: str       # aucune, declaree ou non_declaree
    lignes: tuple   # les phrases de la conception D8 (baisse déclarée acceptée, baisse non déclarée)


def lire_declarations(texte):
    """[(suite, test)] des lignes `Test-retire: <suite> <test>` d'un texte de messages de commit ; une ligne qui commence par `Test-retire:` sans suite et sans test est
    illisible (non concluant). Une mention au milieu d'une ligne n'est pas une déclaration. Aucune déclaration n'est lue ailleurs que dans les commits."""
    declarations = []
    for ligne in texte.splitlines():
        if not ligne.startswith("Test-retire:"):
            continue
        m = LIGNE_DECLARATION.match(ligne)
        if m is None:
            raise NonConcluant("compte", DECLARATION_ILLISIBLE)
        declarations.append((m.group("suite"), m.group("test")))
    return declarations


# Point de départ déclaré des lignes `Test-retire:` (change train-mechanical-proof-declared-base, R-20261219-05, exception R-20261219-06) : les commits qui précèdent ce commit
# (482 lignes hors format entre d1ee9b79d et main) ne sont pas lus ; tout commit après lui est lu avec la grammaire inchangée. Constante de l'outil de main : aucune option ni variable ne la nomme.
BASE_DES_DECLARATIONS = "f92a383be74a65410d0707276a751d2e16bc722a"
BASE_ILLISIBLE = "commit de base des déclarations illisible"


def _git_texte(depot, *args):
    code, sortie = _git(depot, *args)
    if code != 0:
        raise NonConcluant("compte", "sortie illisible : compte")
    return sortie


def _est_ancetre(depot, ancetre, descendant):
    """Vrai si `ancetre` est un ancêtre (ou égal) de `descendant` ; une erreur de Git est non concluante."""
    code, _ = _git(depot, "merge-base", "--is-ancestor", ancetre, descendant)
    if code not in (0, 1):
        raise NonConcluant("compte", "sortie illisible : compte")
    return code == 0


def _verifier_base_des_declarations(depot, base_des_declarations, sommet):
    """La base doit être un commit du dépôt, ancêtre du sommet ; sinon non concluant (86), avant tout worktree."""
    code, _ = _git(depot, "rev-parse", "--verify", "--quiet", f"{base_des_declarations}^{{commit}}")
    if code != 0 or not _est_ancetre(depot, base_des_declarations, sommet):
        raise NonConcluant("compte", BASE_ILLISIBLE)


def declarations_de_la_branche(depot, base, sommet, base_des_declarations=None):
    """Les déclarations des commits de la branche lus depuis la base des déclarations (D1, D2) : `base..sommet` quand la base des déclarations est un ancêtre de `base`, sinon les commits
    de `sommet` hors `base` et hors la base des déclarations. Rend toujours la liste ; la constante du module est lue à l'appel quand la base n'est pas donnée."""
    borne = BASE_DES_DECLARATIONS if base_des_declarations is None else base_des_declarations
    _verifier_base_des_declarations(depot, borne, sommet)
    if _est_ancetre(depot, borne, base):
        sortie = _git_texte(depot, "log", "--format=%B", f"{base}..{sommet}")
    else:
        sortie = _git_texte(depot, "log", "--format=%B", sommet, f"^{base}", f"^{borne}")
    return lire_declarations(sortie)


def ligne_declarations_anterieures(depot, base, sommet, base_des_declarations=None):
    """La ligne de rapport de D3 quand la plage commence avant la base des déclarations, sinon None."""
    borne = BASE_DES_DECLARATIONS if base_des_declarations is None else base_des_declarations
    _verifier_base_des_declarations(depot, borne, sommet)
    if _est_ancetre(depot, borne, base):
        return None
    texte = _git_texte(depot, "log", "--format=%B", f"{base}..{borne}")
    lignes = sum(1 for l in texte.splitlines() if l.startswith("Test-retire:"))
    commits = int(_git_texte(depot, "rev-list", "--count", f"{base}..{borne}").strip() or 0)
    return f"déclarations antérieures à la base non lues : {lignes} ligne(s) Test-retire: dans {commits} commit(s), base {borne[:12]}"


def _nom_de_la_suite(label):
    for suffixe, _ in SUFFIXES:
        if label.endswith(" " + suffixe):
            return label[: -len(suffixe) - 1].rstrip()
    return label


def comparer_arbre_de_base(base, train, declarations, lecture_b=None):
    """Compare, suite par suite, les juges de main sur l'arbre de base (`base`) et sur l'arbre du train (`train`), `{phase : Lecture}` de `lire_passage`. Une baisse du
    nombre de tests d'une suite (ou sa disparition, ou celle de la phase) est une baisse ; une hausse n'en est pas une. Une baisse est déclarée quand les tests retirés
    d'un nom de suite (tous genres confondus) ne dépassent pas ses lignes `Test-retire:` ; sinon elle est non déclarée. Aucune baisse : `aucune` (état `tenue`).
    Une baisse, déclarée ou non : l'état `tests-retires` (routes-gardes-sensibles, D9 : la revue Opus complète la juge, plus le train de l'auteur). Les lignes sont celles de la conception D8.
    `lecture_b` (D2 de mechanical-proof-judge-tests) : quand le dossier du lanceur a été substitué dans M, la suite `run_all` est lue de la lecture de B (le lanceur de la branche sur ses tests), pas de M."""
    declares = {}
    for suite, _ in declarations:
        declares[suite] = declares.get(suite, 0) + 1
    baisses = []
    for phase, lecture in base.items():
        comptes_train = _comptes(train[phase]) if phase in train else {}
        if lecture_b is not None:
            comptes_train = {label: n for label, n in comptes_train.items() if not _est_la_suite(label, "run_all")}
            if phase in lecture_b:
                comptes_train.update({label: n for label, n in _comptes(lecture_b[phase]).items() if _est_la_suite(label, "run_all")})
        for label, n_base in _comptes(lecture).items():
            n_train = comptes_train.get(label, 0)
            if n_train < n_base:
                baisses.append((label, _nom_de_la_suite(label), n_base, n_train))
    if not baisses:
        return Baisse("aucune", ())
    retires = {}
    for _, nom, n_base, n_train in baisses:
        retires[nom] = retires.get(nom, 0) + n_base - n_train
    declarees = {nom: n for nom, n in retires.items() if n <= declares.get(nom, 0)}
    lignes = [f"baisse non déclarée : {label} : {n_base} → {n_train} : train de l'auteur"
              for label, nom, n_base, n_train in baisses if nom not in declarees]
    if declarees:
        lignes.insert(0, f"baisse déclarée acceptée : {sum(declarees.values())} test(s) retiré(s)")
    return Baisse("non_declaree" if len(declarees) < len(retires) else "declaree", tuple(lignes))


# --- Étape du compte (D3, D6) --------------------------------------------------------------------------------------------------------------------

def _lire_passage_complet(sortie):
    """{phase : Lecture} d'un passage du conteneur, avec ses trois phases ; sinon non concluant."""
    lectures = lire_passage(sortie)
    if not all(phase in lectures for phase in PHASES):
        raise NonConcluant("compte", "sortie illisible : compte")
    return lectures


def _verifier_code(code, passage="compte"):
    if code not in (0, 1):
        raise NonConcluant(passage, f"conteneur indisponible (code {code})")


def _lire_mac(sortie, code):
    lecture = lire_sortie(sortie, "verte" if code == 0 else "rouge")
    if not lecture.series:
        raise NonConcluant("compte", "sortie illisible : mac")
    return {"mac": lecture}


OUTILLAGE_DU_PASSAGE = {"M": "de main"}   # R-20261204-26 : la clé B (l'outillage de la branche) est retirée avec le passage B


def passage_rouge(lectures_m):
    """Le passage M de la voie mécanique (D9, R-20261118-20 ; R-20261204-26) : le passage sur l'arbre du train des juges de main (M) doit être vert dans chaque phase qu'il lance, celui
    qui n'est pas le gate compris. `lectures_m` : `{phase : Lecture}` (phases du conteneur, `mac`). Rend la première phrase
    `passage M rouge avec l'outillage de main (M <phase>)` (phases dans l'ordre portable, base, e2e, mac), ou None quand aucune phase n'est rouge.
    Une phase sautée, sans objet ou non lancée n'est pas rouge (le passage amont rouge est dit par la sienne). Remplace : `passage_rouge(lectures_m, lectures_b)` et le passage B. Retrait : avec la voie."""
    for nom, lectures in (("M", lectures_m),):
        for phase in (*PHASES, "mac"):
            lecture = lectures.get(phase)
            if lecture is not None and lecture.etat == "rouge":
                return f"passage M rouge avec l'outillage {OUTILLAGE_DU_PASSAGE[nom]} ({nom} {phase})"
    return None


def _lire_base(lectures):
    """{phase : Lecture} d'un passage de la base, dont chaque phase est cohérente (ligne `?`, total incohérent, sortie illisible : non concluant, comme M) :
    une lecture de base douteuse ne compte jamais 0, une baisse ne devient pas invisible (R3)."""
    for nom, lecture in lectures.items():
        cause = _cause(lecture, nom)
        if cause:
            raise NonConcluant(nom, cause)
    return lectures


def etape_compte(demande):
    """L'étape du compte : les juges de main (passage M seul, R-20261204-26 : le ci_local.sh de l'arbre d'exécution et le tests/run_all.sh de main substitué dans un worktree de compte) passent sur l'arbre du train ; la sortie du gate vaut pour M
    quand tests/run_all.sh n'est pas touché. La passe Mac suit la même règle.
    Compte de M sur l'arbre du train comparé sans tolérance à celui de l'arbre de base (`comparer_arbre_de_base`) ; `comparer_comptes` ne sert plus qu'à `juger --compte`. M1, pour toute branche de la voie mécanique (R-20261118-26) : les juges de main passent aussi sur l'arbre de base,
    qui est celui de main (`demande.ref_main`, R1), dans le conteneur et sur le Mac pour les suites qui lui sont propres ; toute baisse, déclarée ou non, et toute
    déclaration `Test-retire:` donnent la ligne `auteur`. Les passes Mac tournent sur des têtes isolées (`isoler_la_tete`) : aucune empreinte `pmzilla-run-mac-ok` n'est effacée ni écrite. L'attestation `tenue`
    n'est écrite que si les témoins de cet arbre et de ce sommet ont été vus rouges. Les worktrees que le retrait sans force n'a pas pu retirer sont dans `residus`.
    Tableau des juges substitués dans M avec leurs tests (D1, `JUGES_ET_LEURS_TESTS`) : tests/run_all.sh avec le dossier tests/run_all/, quand la branche change le lanceur. Limite déclarée
    (D5) : les nouveaux tests du lanceur ne sont plus lancés par main, la branche en est jugée par les témoins seuls (R-20261204-26 : plus de passage B). Remplace : le lanceur de main sur les tests de la
    branche (refus 85 de la branche qui change le lanceur et ses tests) ; retrait : si l'auteur revient à la substitution du lanceur seul."""
    residus = []
    try:
        resultat = _etape_compte(demande, residus)
    except BaseException as e:      # R17 de la revue de T2 : une erreur inattendue ne perd pas les résidus que le retrait sans force a laissés (`main` les dit)
        e.residus = tuple(residus)
        raise
    return resultat._replace(residus=tuple(residus))


def _etape_compte(demande, residus):
    env = _env_de(demande)
    cree, wt_b, wt_m, tetes = [], None, None, {}
    ecrits_m = Ecrits((), ("tests/run_all.sh",), ())      # ce que `retablir` remet dans le worktree de compte
    try:
        chemins = chemins_touches(demande.depot, demande.base, demande.sommet_branche)
        if not _comptes_requis(chemins):
            return Resultat(Verdict("tenu", "compte", ()), (), None)
        run_all, passage = "tests/run_all.sh" in chemins, "ci/passage.sh" in chemins
        arbre = _arbre_du_train(demande)
        if not _temoins_vus(demande.dossier_ci, arbre, demande.sommet_branche):
            raise NonConcluant("preuve", "appel invalide : étape des témoins absente")
        base_des_declarations = BASE_DES_DECLARATIONS      # lue à l'appel
        declarations = declarations_de_la_branche(demande.depot, demande.base, demande.sommet_branche, base_des_declarations)   # illisible : 86, avant tout worktree et tout passage
        ligne_anterieure = ligne_declarations_anterieures(demande.depot, demande.base, demande.sommet_branche, base_des_declarations)
        gate = demande.sortie_gate
        # la sortie du gate vaut pour M quand tests/run_all.sh n'est pas touché ; sinon un passage de main (M1 pour toute branche de la voie mécanique, R-20261118-26)
        # R-20261204-26 : M (les juges de main) est le seul passage sur l'arbre du train ; la sortie du gate vaut pour M quand tests/run_all.sh n'est pas touché
        gate_m = gate is not None and not run_all
        gate_mac = demande.sortie_gate_mac
        mac_m = run_all or gate_mac is None               # la passe Mac de main sur l'arbre du train (le gate Mac vaut pour M quand tests/run_all.sh n'est pas touché)
        if not gate_m or mac_m:
            wt_m = _chemin_worktree(demande, "compte")
            creer_worktree(demande.depot, wt_m, demande.sommet_train)
            cree.append(wt_m)
            substituer_fichier(demande.depot, wt_m, "tests/run_all.sh", demande.ref_main)
            if run_all:      # D1 : la branche change le lanceur, le dossier de ses propres tests est celui de main dans M
                dossier = substituer_dossier(demande.depot, wt_m, JUGES_ET_LEURS_TESTS["tests/run_all.sh"], demande.ref_main, demande.sommet_train)
                ecrits_m = Ecrits(dossier.chemins, ecrits_m.listes + dossier.listes, ())
        wt_base = _chemin_worktree(demande, "base")      # M1 : les juges de main sur l'arbre de base (main, R1), un passage de plus
        creer_worktree(demande.depot, wt_base, demande.ref_main)
        cree.append(wt_base)
        wt_base_mac = _chemin_worktree(demande, "basemac")      # M1 : la passe Mac de main sur l'arbre de base, dans son worktree (sa tête est isolée le temps de la passe)
        creer_worktree(demande.depot, wt_base_mac, demande.ref_main)
        cree.append(wt_base_mac)
        taches = []
        if not gate_m:
            taches.append(("M", lambda: passage_conteneur(demande.ci_local, wt_m, env)))
        taches.append(("base", lambda: passage_conteneur(demande.ci_local, wt_base, env)))
        sorties = lancer_en_parallele(taches)
        if gate_m:
            sorties["M"] = gate
        for nom in ("M", "base"):
            _verifier_code(sorties[nom][0])
        lectures = {nom: _lire_passage_complet(sorties[nom][1]) for nom in ("M", "base")}
        lecture_base, lecture_train = _lire_base(dict(lectures["base"])), dict(lectures["M"])
        details = []
        rouge = passage_rouge(lectures["M"])      # R-20261204-26 : M seul doit tenir
        if rouge:
            return Resultat(Verdict("refuse", "double", (rouge,)), (), None)
        passes = ([("M", wt_m)] if mac_m else []) + [("base", wt_base_mac)]
        for nom, worktree in passes:           # B1 : avant la passe Mac, la tête de chaque worktree est isolée ; elle est remise dans le `finally`
            tetes[worktree] = isoler_la_tete(worktree)
        mac = lancer_en_parallele([(nom, lambda w=worktree: passage_mac(w, env)) for nom, worktree in passes])
        if gate_mac is not None and not run_all:
            mac["M"] = gate_mac
        for nom in ("M", "base"):
            if mac[nom][0] not in (0, 1):
                raise NonConcluant("compte", "sortie illisible : mac")
        lu_m, lu_base = (_lire_mac(mac[nom][1], mac[nom][0]) for nom in ("M", "base"))
        rouge = passage_rouge(lu_m)
        if rouge:
            return Resultat(Verdict("refuse", "double", (rouge,)), (), None)
        lecture_base.update(_lire_base(lu_base))
        lecture_train.update(lu_m)
        lecture_b = None      # R-20261204-26 : plus de lecture de B ; le dossier du lanceur de M est celui de main (D1)
        if details:
            return Resultat(Verdict("refuse", "compte", tuple(details)), (), None)
        baisse = comparer_arbre_de_base(lecture_base, lecture_train, declarations, lecture_b)      # M1 : une baisse, déclarée ou non, est le train de l'auteur
        lignes = baisse.lignes
        if baisse.etat == "aucune" and declarations:      # un test retiré, un autre ajouté : le compte ne baisse pas, mais la branche retire délibérément un test (R2)
            lignes = (f"baisse déclarée acceptée : {len(declarations)} test(s) retiré(s)",)
        # change routes-gardes-sensibles (D9, R-20261201-11 (6)) : une baisse, déclarée ou non, donne l'état `tests-retires` et non plus `auteur` : la revue Opus complète au sommet exact compare la baisse de chaque
        # suite aux tests que la différence retire ; aucune ligne `auteur` n'est plus écrite par cet outil (une ancienne ligne `auteur` reste lue par la politique comme un train de l'auteur).
        etat = "tenue" if baisse.etat == "aucune" and not declarations else "tests-retires"
        # un chemin de l'ensemble réservé, ou le doute sur cet ensemble : aucune ligne `tenue`, mais `tests-retires` est toujours écrite (D2 du retrait de l'ancien, avis d'Argus ; R-20261118-24, Q7)
        # change trains-sans-auteur (D2) : les ensembles réservé et sans attestation sont lus dans ce module de main (retrait de l'ancien, D3c)
        # sans baisse, l'ensemble réservé touché ou illisible bloque la ligne `tenue` ; avec une baisse, `tests-retires` est écrite quand même.
        ecrite = False if (etat == "tenue" and _touche_le_reserve(chemins)) else ecrire_attestation(
            demande.dossier_ci, arbre, demande.sommet_branche, etat, _maintenant(demande), env, demande.essai)
        if ligne_anterieure is not None:
            lignes = (ligne_anterieure,) + tuple(lignes)      # D3 : la ligne de rapport est la première des lignes de l'étape
        return Resultat(Verdict("tenu", "compte", ()), lignes, etat if ecrite else None)
    except NonConcluant as e:
        return Resultat(e.verdict(), (), None)
    finally:
        for worktree, tete in tetes.items():      # la tête d'avant, avant tout retrait : un worktree dont la tête est vide n'est pas propre
            remettre_la_tete(worktree, tete)
        if wt_m is not None and wt_m in cree:      # le fichier substitué est dans l'index du worktree de compte : remis au sommet avant le retrait sans force (R5 : jamais sur un chemin non créé)
            retablir(wt_m, ecrits_m, demande.sommet_train)
        residus.extend(str(w) for w in cree if not retirer_worktree(demande.depot, w))


# --- Nettoyage d'une sortie anormale du train (R16 de la revue de T2 ; D2 (c)) -------------------------------------------------------------------------

def nettoyer(depot, worktrees, sommet_train, ref_main="origin/main"):
    """Retire, SANS force, les worktrees jetables d'un train qu'une sortie anormale a laissés (le piège de sortie du train l'appelle) : pour chacun des quatre noms de
    `noms_des_worktrees` qui existe et que le dépôt connaît, la tête est remise sur le sommet sur lequel il a été créé (le sommet du train ; `ref_main` pour `base` et
    `basemac`, créés sur main, R4 de la revue de T3), l'index aussi, les fichiers des témoins et les listes complétées sont retirés par leurs chemins connus, puis le worktree
    est retiré sans force. Rend les chemins que le retrait sans force n'a pas pu retirer (jamais un retrait forcé, jamais une commande sur un dossier que le dépôt ne connaît
    pas comme worktree). Pour le worktree de compte seul (D3) : le dossier tests/run_all/ est repris du sommet du train, puis les fichiers de celui de main que le sommet n'a pas sont retirés
    par leurs chemins, jamais un retrait forcé ; un fichier qu'il ne peut retirer laisse le worktree en résidu. Remplace : le seul lanceur remis ; retrait : avec la substitution du dossier."""
    code, liste = _git(depot, "worktree", "list", "--porcelain")
    connus = {l[len("worktree "):] for l in liste.splitlines() if l.startswith("worktree ")} if code == 0 else set()
    chemins_des_temoins = tuple(c for temoin in TEMOINS for c in TEMOINS[temoin])
    listes = tuple(FICHIER_DE_LA_LISTE.values())
    residus = []
    for role, chemin in noms_des_worktrees(worktrees, sommet_train).items():
        if not Path(chemin).exists() or str(chemin) not in connus and str(Path(chemin).resolve()) not in connus:
            continue
        sommet = ref_main if role in ("base", "basemac") else sommet_train
        _git(chemin, "reset", "--soft", sommet)
        _git(chemin, "read-tree", sommet)
        dossier = JUGES_ET_LEURS_TESTS["tests/run_all.sh"] if role == "compte" else None      # D3 : le dossier de main posé par M, pour le worktree de compte seul
        for fichier in listes + ("tests/run_all.sh",) + ((dossier,) if dossier else ()):     # chacune seule : un chemin absent de l'arbre ne doit pas empêcher les autres
            _git(chemin, "checkout", "-q", sommet, "--", fichier)
        if dossier:      # les fichiers de main que le sommet n'a pas, retirés par leurs chemins connus (jamais sur base ni basemac, créés sur main : ils y sont suivis)
            try:
                du_sommet = set(_fichiers_du_dossier(depot, sommet, dossier))
                for fichier in _fichiers_du_dossier(depot, ref_main, dossier):
                    if fichier not in du_sommet:
                        try:
                            (Path(chemin) / fichier).unlink()
                        except OSError:
                            pass
            except NonConcluant:
                pass
        for temoin in chemins_des_temoins:
            try:
                (Path(chemin) / temoin).unlink()
            except OSError:
                pass
        if not retirer_worktree(depot, chemin):
            residus.append(str(chemin))
    return tuple(residus)


# --- Sous-commande `run` et ses codes (D8 ; R-20261118-07, M3) -----------------------------------------------------------------------------------

CODE_TENU, CODE_USAGE, CODE_SESSION, CODE_REFUSE, CODE_NON_CONCLUANT = 0, 2, 3, 85, 86
SESSION_VARIABLE = "CLAUDECODE"
REFUS_SESSION = "preuve_mecanique : session Claude Code, lancement refusé"
USAGE = ("preuve_mecanique : usage : preuve_mecanique.py run --sommet-train <c> --sommet-branche <c> --base <c> [--depot <chemin>] [--etape temoins|compte|tout] "
         "[--sortie-gate <fichier> --code-gate <n>] [--sortie-gate-mac <fichier> --code-gate-mac <n>] [--essai] | "
         "juger --temoin W1|W2|W3|WM --code <n> --sortie <fichier> [--attendu <étiquette>]... | "
         "juger --compte --sortie-m <fichier> --code-m <n> --sortie-b <fichier> --code-b <n>")
HEX40 = re.compile(r"[0-9a-f]{40}")
OPTIONS_A_VALEUR = ("--depot", "--sommet-train", "--sommet-branche", "--base", "--etape", "--sortie-gate", "--code-gate", "--sortie-gate-mac", "--code-gate-mac")


class Usage(Exception):
    pass


def _analyser(arguments):
    """{option : valeur} des arguments de `run` ; Usage pour toute forme inconnue, valeur manquante, option répétée, sommet qui n'est pas un hachage de 40 caractères,
    étape inconnue, code qui n'est pas un entier, sortie du gate sans son code (ou le contraire)."""
    valeurs, i = {}, 0
    while i < len(arguments):
        option = arguments[i]
        if option == "--essai":
            valeurs["--essai"] = True
            i += 1
            continue
        if option not in OPTIONS_A_VALEUR or option in valeurs or i + 1 >= len(arguments):
            raise Usage()
        valeurs[option] = arguments[i + 1]
        i += 2
    for requis in ("--sommet-train", "--sommet-branche", "--base"):
        if requis not in valeurs or not HEX40.fullmatch(valeurs[requis]):
            raise Usage()
    if valeurs.get("--etape", "tout") not in ("temoins", "compte", "tout"):
        raise Usage()
    for sortie, code in (("--sortie-gate", "--code-gate"), ("--sortie-gate-mac", "--code-gate-mac")):
        if (sortie in valeurs) != (code in valeurs):
            raise Usage()
        if code in valeurs and not re.fullmatch(r"[0-9]{1,3}", valeurs[code]):
            raise Usage()
    return valeurs


def _sortie_du_gate(valeurs, sortie, code):
    if sortie not in valeurs:
        return None
    try:
        return int(valeurs[code]), Path(valeurs[sortie]).read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise Usage() from None


def _dossiers_du_lab(env):
    """(dossier ci des attestations, dossier des worktrees) d'après les règles partagées de tools/lab_paths.py."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lab_paths
    ci = lab_paths.data_folder(env) / "ci"
    voulu = env.get(lab_paths.VAR_WORKTREES)
    worktrees = Path(voulu).expanduser() if voulu else lab_paths.worktrees_folder(lab_paths.content_root(env), env)
    return ci, worktrees


def _nettoyer_main(arguments, env):
    """`nettoyer --sommet-train <c> [--depot <chemin>]` : retire sans force les worktrees jetables du train laissés par une sortie anormale (`nettoyer`). Code 0 (une ligne
    `preuve_mecanique : worktree non retiré : <chemin>` par résidu), 2 usage, 86 quand les dossiers du lab sont introuvables. Aucun worktree n'est créé, aucun passage lancé."""
    valeurs, i = {}, 0
    while i < len(arguments):
        if arguments[i] not in ("--sommet-train", "--depot") or arguments[i] in valeurs or i + 1 >= len(arguments):
            print(USAGE, file=sys.stderr)
            return CODE_USAGE
        valeurs[arguments[i]] = arguments[i + 1]
        i += 2
    depot = Path(valeurs["--depot"]) if "--depot" in valeurs else Path(__file__).resolve().parent.parent
    if not HEX40.fullmatch(valeurs.get("--sommet-train", "")) or not depot.is_dir():
        print(USAGE, file=sys.stderr)
        return CODE_USAGE
    try:
        _, worktrees = _dossiers_du_lab(env)
    except Exception:
        print("preuve_mecanique : non concluante : preuve : dossiers du lab introuvables")
        return CODE_NON_CONCLUANT
    for residu in nettoyer(depot, worktrees, valeurs["--sommet-train"]):
        print(f"preuve_mecanique : worktree non retiré : {residu}")
    return CODE_TENU


# --- Sous-commande `juger` (essai jetable, tâche 4.3 ; conception D5) ---------------------------------------------------------------------------------

TEMOINS_JUGES = ("W1", "W2", "W3", "WM")
OPTIONS_JUGER_UNIQUES = ("--temoin", "--code", "--sortie", "--sortie-m", "--code-m", "--sortie-b", "--code-b")


def juger_compte(sortie_m, code_m, sortie_b, code_b):
    """Le verdict du compte (D3) de deux passages du conteneur déjà capturés, celui de main (M) et celui de la branche (B), sans rien lancer : codes 0 et 1 seuls, trois phases lisibles
    dans chaque sortie, puis `comparer_comptes`. Une sortie jugée contre elle-même est tenue. Pure. Appelée par la preuve lourde de la nuit et par `juger` ; le train ne l'appelle plus (reduire-gestes-auteur-preuve-courte, D5)."""
    try:
        _verifier_code(code_m)
        _verifier_code(code_b)
        return comparer_comptes(_lire_passage_complet(sortie_m), _lire_passage_complet(sortie_b))
    except NonConcluant as e:
        return e.verdict()


def _analyser_juger(arguments):
    """{option : valeur} (`--attendu` : liste, `--compte` : True) des arguments de `juger` ; Usage pour toute forme inconnue, option répétée (sauf `--attendu`), valeur manquante, code qui
    n'est pas un entier, témoin inconnu, ou un mélange des deux formes (un témoin et un compte)."""
    valeurs, attendus, i = {}, [], 0
    while i < len(arguments):
        option = arguments[i]
        if option == "--compte":
            if "--compte" in valeurs:
                raise Usage()
            valeurs["--compte"] = True
            i += 1
            continue
        if option not in (*OPTIONS_JUGER_UNIQUES, "--attendu") or i + 1 >= len(arguments) or (option in valeurs):
            raise Usage()
        if option == "--attendu":
            attendus.append(arguments[i + 1])
        else:
            valeurs[option] = arguments[i + 1]
        i += 2
    if "--compte" in valeurs:
        if set(valeurs) != {"--compte", "--sortie-m", "--code-m", "--sortie-b", "--code-b"} or attendus:
            raise Usage()
        formes = ("--code-m", "--code-b")
    else:
        if set(valeurs) != {"--temoin", "--code", "--sortie"} or valeurs["--temoin"] not in TEMOINS_JUGES:
            raise Usage()
        formes = ("--code",)
    for option in formes:
        if not re.fullmatch(r"[0-9]{1,3}", valeurs[option]):
            raise Usage()
    valeurs["--attendu"] = attendus
    return valeurs


def _lire_fichier(chemin):
    try:
        return Path(chemin).read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise Usage() from None


def _juger_main(arguments):
    """`juger` : le verdict de la preuve sur une sortie enregistrée (un témoin W1, W2, W3 ou WM avec son ensemble rouge `--attendu`) ou sur deux (`--compte` : une sortie M et une sortie B, comparées). Rien n'est
    lancé, aucun worktree créé, aucun fichier écrit, jamais l'attestation ; pas de refus en session (elle ne décide rien et n'écrit rien). Codes : 0 tenu, 85 refusé, 86 non concluant, 2 usage."""
    try:
        valeurs = _analyser_juger(arguments)
        if "--compte" in valeurs:
            verdict = juger_compte(_lire_fichier(valeurs["--sortie-m"]), int(valeurs["--code-m"]), _lire_fichier(valeurs["--sortie-b"]), int(valeurs["--code-b"]))
        else:
            verdict = verdict_temoin(valeurs["--temoin"], _lire_fichier(valeurs["--sortie"]), int(valeurs["--code"]), valeurs["--attendu"])
    except Usage:
        print(USAGE, file=sys.stderr)
        return CODE_USAGE
    details = f" : {' ; '.join(verdict.details)}" if verdict.details else ""
    if verdict.etat == "refuse":
        print(f"preuve_mecanique : juger : refusée : {verdict.passage}{details}")
        return CODE_REFUSE
    if verdict.etat == "non_concluant":
        print(f"preuve_mecanique : juger : non concluante : {verdict.passage}{details}")
        return CODE_NON_CONCLUANT
    print(f"preuve_mecanique : juger : tenu : {verdict.passage}")
    return CODE_TENU


def main(argv=None, env=None):
    """Sous-commande `run` : 0 preuve tenue, 2 usage, 3 refusé dans une session Claude Code (avant tout worktree, tout passage et toute écriture ; aucune variable ni
    aucun argument ne le lève), 85 refusé, 86 non concluant. Rien d'autre que ces codes."""
    argv = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    if argv[:1] in (["run"], ["nettoyer"]) and SESSION_VARIABLE in env:
        print(REFUS_SESSION, file=sys.stderr)
        return CODE_SESSION
    if argv[:1] == ["nettoyer"]:
        return _nettoyer_main(argv[1:], env)
    if argv[:1] == ["juger"]:       # essai jetable, tâche 4.3 (D5) : lecture seule, jamais refusée en session
        return _juger_main(argv[1:])
    if argv[:1] == ["temoins"] and len(argv) == 1:       # la garde du témoin du train (D2 (b)) lit ces chemins ici, jamais une seconde copie dans le script
        for chemin in sorted({c for temoin in TEMOINS for c in TEMOINS[temoin]}):
            print(chemin)
        return CODE_TENU
    try:
        if argv[:1] != ["run"]:
            raise Usage()
        valeurs = _analyser(argv[1:])
        gate, gate_mac = _sortie_du_gate(valeurs, "--sortie-gate", "--code-gate"), _sortie_du_gate(valeurs, "--sortie-gate-mac", "--code-gate-mac")
        depot = Path(valeurs["--depot"]) if "--depot" in valeurs else Path(__file__).resolve().parent.parent
        if not depot.is_dir():
            raise Usage()
    except Usage:
        print(USAGE, file=sys.stderr)
        return CODE_USAGE
    try:
        ci, worktrees = _dossiers_du_lab(env)
    except Exception:
        print("preuve_mecanique : non concluante : preuve : dossiers du lab introuvables")
        return CODE_NON_CONCLUANT
    # retrait de l'ancien (D3c) : `--voie` n'existe plus : `_analyser` la refuse (Usage, code 2)
    demande = Demande(depot=depot, sommet_train=valeurs["--sommet-train"], sommet_branche=valeurs["--sommet-branche"], base=valeurs["--base"], worktrees=worktrees,
                      ci_local=Path(__file__).resolve().parent / "ci_local.sh", dossier_ci=ci, env=dict(env), sortie_gate=gate, sortie_gate_mac=gate_mac,
                      essai="--essai" in valeurs)
    etape = valeurs.get("--etape", "tout")
    try:
        attestation, passages = None, True
        for nom in ("temoins", "compte") if etape == "tout" else (etape,):
            resultat = (etape_temoins if nom == "temoins" else etape_compte)(demande)
            for ligne in resultat.lignes:
                print(f"preuve_mecanique : {ligne}")
            for residu in resultat.residus:
                print(f"preuve_mecanique : worktree non retiré : {residu}")
            attestation = resultat.attestation or attestation
            v = resultat.verdict
            if v.etat == "refuse":
                print(f"preuve_mecanique : refusée : {v.passage} : {' ; '.join(v.details)}")
                return CODE_REFUSE
            if v.etat == "non_concluant":
                print(f"preuve_mecanique : non concluante : {v.passage} : {' ; '.join(v.details)}")
                return CODE_NON_CONCLUANT
        if etape != "compte":
            passages = bool(choisir_passages(chemins_touches(depot, demande.base, demande.sommet_branche)))
    except NonConcluant as e:
        print(f"preuve_mecanique : non concluante : {e.passage} : {e.cause}")
        return CODE_NON_CONCLUANT
    except Exception as e:     # le doute refuse : jamais une trace, jamais un code qui ressemble à une preuve
        for residu in getattr(e, "residus", ()):
            print(f"preuve_mecanique : worktree non retiré : {residu}")
        print(f"preuve_mecanique : non concluante : preuve : erreur inattendue ({type(e).__name__})")
        return CODE_NON_CONCLUANT
    if not passages:
        print("preuve_mecanique : aucun passage pour les chemins touchés")
        return CODE_TENU
    print("preuve_mecanique : preuve tenue" + (f" ({etape})" if etape != "tout" else ""))
    if attestation:
        print(f"preuve_mecanique : attestation : {attestation}")
    return CODE_TENU


if __name__ == "__main__":
    sys.exit(main())
