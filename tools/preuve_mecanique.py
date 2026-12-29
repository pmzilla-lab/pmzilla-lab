"""
PMZilla Lab : la preuve mécanique du lanceur de tests et de la preuve d'un arbre (change runner-mechanical-proof ; décisions R-20261118-04, -06, -07 et -08 ; décisions de l'auteur du 24/12).

    python3 -I tools/preuve_mecanique.py run --sommet <c> [--depot <chemin>]
    python3 -I tools/preuve_mecanique.py nettoyer --sommet-train <c> [--depot <chemin>]
    python3 -I tools/preuve_mecanique.py juger --temoin W1|W2|W3|WM --code <n> --sortie <fichier> [--attendu <étiquette>]...
    python3 -I tools/preuve_mecanique.py run --sommet "$(git rev-parse HEAD)"

Des témoins courts (des tests volontairement rouges, écrits dans un worktree jetable) prouvent que les passages du lanceur savent rougir : W1 (phase portable, suites preuve_mecanique et mothra),
WM (passe Mac, la seule ligne du témoin), W2 (phase de la base, suite preuve_arbre), W3 (bout en bout, un test vert à côté du rouge) et WP (la sonde de la preuve d'un arbre, un appel). Chacun ne
lance que sa phase, son verdict ne lit que cette phase, et sa sortie complète est gardée sous `ci/witness-outputs`. `run` les lance toujours tous (durée stable) : chaque passe
(tools/portables_mac.sh, 01:00 et 18:00) l'appelle après ses phases, hors de son verdict.

Décision de l'auteur du 24/12 (R-20261118-04, point 2, remplacé) : le compte des tests est retiré, avec le passage M, les lignes `Test-retire:`, l'attestation et `juger --compte`.
Remplace : les passages complets, le choix des passages par chemin touché, la seconde sonde et le compte. Retrait : avec l'outil.

`nettoyer` retire sans force le worktree laissé par une sortie anormale.

Codes de sortie :
  0 tous les témoins tenus
  2 usage
  3 refusé dans une session Claude Code (`run`, `nettoyer`), avant tout worktree, tout passage et toute écriture, sans variable ni argument qui le lève
  85 refusé (un témoin non vu rouge, un témoin trouvé dans l'arbre jugé)
  86 non concluant (conteneur indisponible, sortie illisible, appel invalide, témoin impossible, erreur inattendue : le doute refuse, jamais un vert)

Worktree jetable (R6) : `<dossier des worktrees>/temoin-<12 premiers caractères du sommet>`. La passe Mac d'un témoin tourne sur une tête isolée (`isoler_la_tete`) : aucune empreinte
`pmzilla-run-mac-ok` n'est effacée ni écrite. Variables lues : CLAUDECODE (la présence refuse), PMZILLA_LAB_DATA, PMZILLA_LAB_WORKTREES, PMZILLA_LAB_WORKSPACE (tools/lab_paths.py).

Lecture des sorties (conception D3) : `lire_ligne_suite`, `lire_ligne_sautes`, `lire_ligne_total` lisent les lignes du lanceur ; `decouper_phases` coupe la sortie d'un passage du conteneur aux
lignes `ci_passage : phase <p> : <état>` (ou `rejeu`), imprimées APRÈS la sortie de leur phase ; `verdict_temoin` et `verdict_preuve` jugent. Un verdict est `(etat, passage, details)` : `tenu`,
`refuse` (code 85) ou `non_concluant` (code 86). Les contenus des témoins sont des constantes de cet outil, jamais lus dans la branche jugée.
"""
from __future__ import annotations

import datetime
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

sys.dont_write_bytecode = True

# --- Formes lues ---------------------------------------------------------------------------------------------------------------------------------

LIGNE_SUITE = re.compile(r"^(?=\S)(?P<label>\S.*?) +(?P<n>[0-9]+|\?) tests · (?P<reste>.*)$")
LIGNE_SAUTES = re.compile(r"^Tests sautés : (\d+) \(suites Python (\d+), branches shell (\d+)(?:, suites npm (\d+))?\)$")
LIGNE_TOTAL = re.compile(r"^TOTAL : (\d+) tests dans (\d+) suites · (?P<reste>.*)$")
TOTAL_EN_ECHEC = re.compile(r"^(\d+) suite\(s\) en échec : (?P<noms>.*?) · durée totale")
# `ci_passage : rejeu : …` ferme le passage des seules suites demandées (`run --index <suite>`) : c'est la phase portable.
LIGNE_PHASE = re.compile(r"^ci_passage : (?:phase (portable|base|e2e)|rejeu) : (verte|rouge|sautée|sans objet|non lancée)")

SUFFIXES = (("(shell)", "shell"), ("(npm)", "npm"))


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


class Phase(NamedTuple):
    nom: str
    etat: str
    lignes: list


class Verdict(NamedTuple):
    etat: str        # tenu, refuse ou non_concluant
    passage: str     # portable, base, e2e, mac ou preuve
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
    series, suites, sautes = [], [], None
    for ligne in _lignes(texte):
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
                   _somme_totaux([x.total for x in series]), tuple(series))


def decouper_phases(sortie):
    """(phases, reste) : la sortie d'un passage du conteneur coupée aux lignes `ci_passage : phase <p> : <état>`, chaque phase portant ses lignes
    (sa ligne de fin comprise) ; `reste` : les lignes après la dernière ligne de phase."""
    phases, courant = [], []
    for ligne in _lignes(sortie):
        courant.append(ligne)
        m = LIGNE_PHASE.match(ligne)
        if m:
            phases.append(Phase(m.group(1) or "portable", m.group(2), courant))
            courant = []
    return phases, courant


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

_E2E_VERT = '''// Témoin de la preuve mécanique : une attente vraie, à côté du rouge, pour voir qu'un test a bien passé.
import { expect, test } from "../../mothra/node_modules/@playwright/test";

test("témoin vert de la preuve mécanique", async () => {
  expect(1).toBe(1);
});
'''

RED_SPEC = "tests/e2e/temoin-rouge.spec.ts"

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
    "W3": {RED_SPEC: _E2E_ROUGE, "tests/e2e/temoin-vert.spec.ts": _E2E_VERT},
}

# Les lignes que le témoin ajoute aux listes du lanceur, (liste, ligne) : `shell` la liste des suites shell, `mac` la liste des suites propres au Mac,
# `dbtest` les suites par défaut de la passe de la base.
# Aucun passage court ne lance les gardes de ces listes : les lignes `mac` et `attendu_shell` ne gardent l'arbre témoin cohérent que pour un passage complet, et les tests du témoin les exigent encore.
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


# Playwright, "line" reporter: every test is announced by a `[n/m]` progress line, green ones included; a failure is a numbered header `N) [project] › spec:line:col › title` and a line of the list under `N failed`.
FAILURE_HEADER = re.compile(r"^\s+\d+\) \[[^\]]+\] › (?:[^\s›]*/)?([^\s›/]+\.spec\.ts):\d+:\d+ ›")
FAILED_COUNT = re.compile(r"^\s+\d+ failed$")
FAILED_ITEM = re.compile(r"^\s+\[[^\]]+\] › (?:[^\s›]*/)?([^\s›/]+\.spec\.ts):\d+:\d+ ›")
ONE_PASSED_LINE = re.compile(r"^\s*1 passed\b")
E2E_RED_BY_THE_PASS = re.compile(r"^ci_passage : phase e2e : rouge · [0-9]+ s : passe$")


def _e2e_gaps(lines):
    """What a red e2e phase lacks to be the witness: the cause `passe`, the witness spec as the only red one, and the green spec beside it (« 1 passed »)."""
    cleaned = [ANSI_CODES.sub("", line).rstrip() for line in lines]
    gaps = []
    if not E2E_RED_BY_THE_PASS.match(cleaned[-1]):
        gaps.append("cause de la phase e2e autre que « passe »")
    expected = Path(RED_SPEC).name
    red, listed = set(), False
    for line in cleaned:
        header = FAILURE_HEADER.match(line)
        item = FAILED_ITEM.match(line) if listed else None
        if header or item:
            red.add((header or item).group(1))
        listed = bool(FAILED_COUNT.match(line)) or (listed and item is not None)
    if red != {expected}:
        gaps.append("spécification rouge attendue : " + expected + ", lue : " + (", ".join(sorted(red)) or "aucune"))
    if not any(ONE_PASSED_LINE.match(line) for line in cleaned):
        gaps.append("le test vert du témoin n'a pas passé")
    return gaps


# What the output of each expected suite must print: the witness's own name, or a red of another cause would pass for it.
WITNESS_MARKS = {
    "preuve_mecanique": ("test_temoin_rouge.TemoinRouge",),
    "preuve_mecanique (shell)": ("témoin de la preuve mécanique : rouge voulu",),
    "mothra (npm)": ("témoin rouge de la preuve mécanique", "temoin-preuve-mecanique.test"),
    "preuve_arbre": ("test_temoin_base.TemoinBase",),
    "preuve_arbre (shell)": ("témoin de la preuve mécanique : rouge voulu",),
}


def _unnamed_witnesses(lines, labels):
    """The labels of `labels` whose block (their suite line up to the next suite or total line) never names their witness."""
    blocks, current = {}, None
    for line in _lignes(lines):
        suite = lire_ligne_suite(line)
        if suite is not None:
            current = suite.label
        elif line.startswith("TOTAL : "):
            current = None
        if current is not None:
            blocks[current] = blocks.get(current, "") + line + "\n"
    return sorted(label for label in labels if label in WITNESS_MARKS and not any(mark in blocks.get(label, "") for mark in WITNESS_MARKS[label]))


def verdict_temoin(temoin, sortie, code, attendus=None):
    """Le verdict d'un témoin rouge (D2 ; décision de l'auteur du 24/12) : `temoin` parmi W1, W2, W3 (sortie d'un passage du conteneur) ou WM (sortie du lanceur sur le Mac) ; `code` : le code
    de la commande ; `attendus` : l'ensemble exact des étiquettes qui doivent être rouges (W1, W2, WM). Seule la phase du témoin est lue : les autres ne sont pas demandées et leur état ne
    compte pas. Tenu : code 1, la phase rouge sur exactement le rouge attendu (W3 : cause `passe`, la seule spécification rouge est celle du témoin, le test vert a passé).
    Un ensemble plus étroit ou plus large, un vert : refus. Une grammaire inconnue, une phase absente, un code autre que 0 et 1 : preuve non concluante."""
    passage = PASSAGE_DU_TEMOIN[temoin]
    attendus = frozenset(attendus or ())
    if temoin in ("W1", "W2", "WM") and not attendus:      # jamais de repli sur un ensemble vide : une phase rouge sans suite rouge serait tenue
        return _non_concluant(passage, f"appel invalide : ensemble attendu absent ({temoin})")
    if code not in (0, 1):
        return _non_concluant(passage, f"conteneur indisponible (code {code})" if temoin != "WM" else f"sortie illisible : {passage}")

    def gaps_of_suites(rouges):
        details = []
        if rouges - attendus:
            details.append("rouges en plus : " + ", ".join(sorted(rouges - attendus)))
        if attendus - rouges:
            details.append("rouges manquantes : " + ", ".join(sorted(attendus - rouges)))
        return details
    if temoin == "WM":
        lecture = lire_sortie(sortie, "rouge" if code == 1 else "verte")
        cause = _cause(lecture, passage)
        if cause:
            return _non_concluant(passage, cause)
        rouges = frozenset(s.label for s in lecture.suites if s.rouge)
        noms = frozenset(s.nom for s in lecture.suites if s.rouge)
        unnamed = _unnamed_witnesses(sortie, rouges & attendus)
        ok = code == 1 and rouges == attendus and lecture.total is not None and lecture.total.echecs \
            and frozenset(lecture.total.noms) == noms and not unnamed
        details = gaps_of_suites(rouges) + (["témoin non nommé : " + ", ".join(unnamed)] if unnamed else [])
        return Verdict("tenu", passage, ()) if ok else Verdict("refuse", passage, tuple(details))
    phases = {p.nom: p for p in decouper_phases(sortie)[0]}
    if passage not in phases:
        return _non_concluant(passage, f"sortie illisible : {passage}")
    lecture = lire_sortie(phases[passage].lignes, phases[passage].etat)
    cause = _cause(lecture, passage)
    if cause:
        return _non_concluant(passage, cause)
    rouges = frozenset(s.label for s in lecture.suites if s.rouge)
    details = [] if lecture.etat == "rouge" else [f"phase {passage} : {lecture.etat} au lieu de rouge"]
    if temoin == "W3":
        details += _e2e_gaps(phases[passage].lignes) if not details else []
    else:
        details += gaps_of_suites(rouges)
        unnamed = _unnamed_witnesses(phases[passage].lignes, rouges & attendus)
        if unnamed:
            details.append("témoin non nommé : " + ", ".join(unnamed))
    return Verdict("tenu", passage, ()) if code == 1 and not details else Verdict("refuse", passage, tuple(details))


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


# --- Les témoins, toujours tous (décision de l'auteur du 24/12) -----------------------------------------------------------------------------------

ORDRE_DES_PASSAGES = ("W1", "WM", "WP", "W2", "W3")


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
# Orchestration (tranche T2) : worktree témoin, passages, sonde de la preuve d'un arbre, sous-commande `run`.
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


def _git(depot, *args):
    """(code, sortie) d'une commande Git sur `depot` ; 127 quand Git ne peut pas tourner. Jamais d'option de force."""
    try:
        r = subprocess.run(["git", "-C", str(depot), *args], capture_output=True, text=True, timeout=GIT_DELAI, env=_env_git(),
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return 127, ""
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
        raise NonConcluant("preuve", "empreinte du Mac non isolée")
    code, commit = _git(worktree, "-c", "user.name=preuve-mecanique", "-c", "user.email=preuve-mecanique@example.invalid", "-c", "commit.gpgsign=false",
                        "commit-tree", ARBRE_VIDE, "-m", "preuve mécanique : tête vide le temps d'une passe Mac")
    if code != 0 or not commit.strip():
        raise NonConcluant("preuve", "empreinte du Mac non isolée")
    code, _ = _git(worktree, "reset", "--soft", commit.strip())
    if code != 0:
        raise NonConcluant("preuve", "empreinte du Mac non isolée")
    return tete.strip()


def remettre_la_tete(worktree, tete):
    """Remet la tête du worktree sur `tete` (l'index et les fichiers ne bougent pas) ; True quand c'est fait."""
    code, _ = _git(worktree, "reset", "--soft", tete)
    return code == 0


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

FORME_DATE = "%Y-%m-%dT%H:%M:%SZ"


class Demande(NamedTuple):
    """Ce que l'étape des témoins reçoit : le dépôt qui porte les objets, le sommet jugé, le dossier des worktrees, le dossier `ci` des notes et des sorties, l'environnement des passages et l'horloge."""
    depot: object
    sommet_train: str
    worktrees: object
    dossier_ci: object
    env: object = None
    maintenant: object = None
    attendus: object = None           # {témoin : ensemble de libellés rouges} ; ROUGES_ATTENDUS sinon


class Resultat(NamedTuple):
    verdict: Verdict
    lignes: tuple          # une ligne `témoin vu rouge : <passage>` par témoin tenu
    residus: tuple = ()    # les worktrees que le retrait sans force n'a pas pu retirer
    diagnostic: tuple = ()  # les tests rouges du passage d'un témoin non tenu (`red_test_lines`), dits par `main` ; n'entre dans aucun verdict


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


def passage_conteneur(ci_local, worktree, env, arguments):
    """Le passage du conteneur sur le worktree, avec les arguments du témoin (`run --index …`)."""
    return lancer(["bash", str(ci_local), "run", *arguments], worktree, env)


def passage_mac(worktree, env):
    """La passe Mac du lanceur du worktree."""
    return lancer(["bash", "tests/run_all.sh", "--mac"], worktree, env)


ROLES_DES_WORKTREES = ("temoin",)


def noms_des_worktrees(worktrees, sommet_train):
    """{rôle : chemin} du worktree jetable d'un sommet (R6, conception D2) : `<dossier des worktrees>/temoin-<12 premiers caractères du sommet>`, jamais un pid ni une heure. Un nom déjà pris (un résidu)
    rend la création impossible : non concluant, jamais un retrait forcé."""
    return {role: Path(worktrees) / f"{role}-{sommet_train[:12]}" for role in ROLES_DES_WORKTREES}


def _chemin_worktree(demande, role):
    return noms_des_worktrees(demande.worktrees, demande.sommet_train)[role]


# --- Horodatage des sorties gardées -----------------------------------------------------------------------------------------------------------------

def _horodatage(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(FORME_DATE)


# --- Étape des témoins (D2, D6) ------------------------------------------------------------------------------------------------------------------

# --- Diagnostic d'un témoin non tenu : la sortie gardée nomme le test rouge ---------------------------------------------------------------------
# Lecture seule de la sortie du passage (synthétique : aucune donnée réelle), bornée ; aucun verdict ne la lit. Retrait : avec l'outil.

DIAGNOSTIC_LINES_PER_PHASE = 30
DIAGNOSTIC_TAIL_LINES = 10      # gardées en fin de liste quand elle est coupée : « N failed » y est
DIAGNOSTIC_LINE_WIDTH = 300
ANSI_CODES = re.compile("\x1b\\[[0-9;]*[A-Za-z]")
# Python (`FAIL:`, `ERROR:`, exception), shell (`ÉCHEC`, `not ok`), npm (`✖`, `×`, `FAIL`) : dans le détail indenté d'une suite rouge
SUITE_FAILURE_LINE = re.compile(r"^\s+((FAIL|ERROR)\b|ECHEC|ÉCHEC|not ok|échec nommé|✖|✗|×|●|[A-Za-z_.]*(Error|Exception)\b)")
# Playwright : « N) [chromium] › … », « N failed » et la liste qui suit, « N flaky », la ligne d'erreur
E2E_FAILURE_LINE = re.compile(r"^\s*(\d+\) \[[^\]]+\] ›|\d+ (failed|flaky)\b|\[[^\]]+\] › |([A-Za-z]*Error)\b)")


def _phase_failure_lines(lines):
    """Les lignes qui nomment le rouge d'une phase : la suite rouge, puis ses tests et leurs erreurs, sans répétition."""
    found, seen, suite_label = [], set(), None
    for line in lines:
        suite = lire_ligne_suite(line)
        if suite is not None:
            suite_label = suite.label if suite.rouge else None
            if suite.rouge:
                found.append(line)
            continue
        if not (E2E_FAILURE_LINE.match(line) or (suite_label and SUITE_FAILURE_LINE.match(line))):
            continue
        key = (suite_label, line.strip())
        if key not in seen:
            seen.add(key)
            found.append(line)
    return found


def red_test_lines(output, default_phase):
    """Les lignes de diagnostic d'un passage : pour chaque phase rouge (ou tout le texte d'un passage sans ligne de phase, nommé `default_phase`), la ligne
    de la phase, la suite, le nom du test et la ligne d'erreur ; sans ligne reconnue, les dernières lignes de la phase. Bornées en nombre et en largeur."""
    cleaned = [ANSI_CODES.sub("", line).rstrip() for line in str(output).split("\n")]
    phases, _ = decouper_phases("\n".join(cleaned))
    blocks = [(p.nom, p.lignes[:-1], p.lignes[-1]) for p in phases if p.etat == "rouge"] if phases else [(default_phase, cleaned, None)]
    result = []
    for name, lines, closing in blocks:
        found = _phase_failure_lines(lines) or [line for line in lines if line.strip()][-DIAGNOSTIC_TAIL_LINES:]
        if len(found) > DIAGNOSTIC_LINES_PER_PHASE:
            dropped = len(found) - DIAGNOSTIC_LINES_PER_PHASE
            found = found[:DIAGNOSTIC_LINES_PER_PHASE - DIAGNOSTIC_TAIL_LINES] + [f"… {dropped} ligne(s) coupée(s)"] + found[-DIAGNOSTIC_TAIL_LINES:]
        if closing is not None:
            found = [closing] + found
        result += [f"diagnostic {name} : {line}"[:DIAGNOSTIC_LINE_WIDTH] for line in found]
    return tuple(result)


WITNESS_OUTPUTS = "witness-outputs"
WITNESS_OUTPUTS_KEPT = 30
MAC_LIST = "tests/suites_mac.txt"
BOTH_LIST = "tests/suites_both.txt"   # suites the Mac part plays as well as the container (change test-strategy-mac-part)


def _keep_output(demande, temoin, sortie):
    """La sortie complète d'un passage de témoin, gardée sous le dossier `ci` (propriétaire seul, les `WITNESS_OUTPUTS_KEPT` dernières). Une écriture en échec ne change aucun verdict."""
    try:
        folder = Path(demande.dossier_ci) / WITNESS_OUTPUTS
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        stamp = _horodatage(_maintenant(demande)).replace(":", "-")
        fd = os.open(str(folder / f"{stamp}-{demande.sommet_train[:12]}-{temoin}.txt"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(sortie)
        for old in sorted(folder.glob("*.txt"))[:-WITNESS_OUTPUTS_KEPT]:
            old.unlink()
    except OSError:
        pass


def _keep_only_witness_mac_line(worktree):
    """La liste des suites propres au Mac du worktree jetable, réduite à la ligne du témoin (les commentaires restent) : la passe Mac ne lance que lui."""
    path = Path(worktree) / MAC_LIST
    witness = [ligne for liste, ligne in LISTES_DES_TEMOINS["WM"] if liste == "mac"]
    comments = [ligne for ligne in path.read_text(encoding="utf-8").splitlines() if not ligne.strip() or ligne.lstrip().startswith("#")]
    path.write_text("\n".join(comments + witness) + "\n", encoding="utf-8")
    code, _ = _git(worktree, "add", "--", MAC_LIST)
    if code != 0:
        raise NonConcluant("mac", "sortie illisible : mac")


def _empty_second_list(worktree):
    """Empties the list of suites played in both places of the throwaway worktree (comments stay), so the Mac witness runs alone."""
    path = Path(worktree) / BOTH_LIST
    comments = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.strip() or line.lstrip().startswith("#")]
    path.write_text("".join(line + "\n" for line in comments), encoding="utf-8")
    if _git(worktree, "add", "--", BOTH_LIST)[0] != 0:
        raise NonConcluant("mac", "sortie illisible : mac")


def _other_specs(worktree):
    """Les spécifications de bout en bout du worktree qui ne sont pas celles du témoin."""
    code, sortie = _git(worktree, "ls-files", "--", "tests/e2e/*.spec.ts")
    if code != 0:
        raise NonConcluant("e2e", "sortie illisible : e2e")
    return tuple(p for p in sortie.splitlines() if p not in TEMOINS["W3"])


PASSAGE_ARGUMENTS = {"W1": ("--index", "preuve_mecanique", "mothra"), "W2": ("--index", "--base", "preuve_arbre"), "W3": ("--index", "--e2e")}


def _passer_temoin(demande, worktree, temoin, env, diagnostic=None):
    """Le verdict d'un témoin : ses fichiers sont écrits dans le worktree, seule sa phase et sa suite tournent, sa sortie complète est gardée, le worktree est remis au sommet du train. `run --index` écrit une ligne de preuve quand tout est vert : cela n'arrive que si le témoin n'est pas vu rouge, et pour un arbre qui porte ses fichiers."""
    if temoin == "WP":
        verdict = sonder_preuve(Path(worktree) / "tools" / "preuve_arbre.py")
    else:
        ecrits = ecrire_temoins(worktree, [temoin])
        second_list = temoin == "WM" and (Path(worktree) / BOTH_LIST).is_file()      # a tree without the list gets none
        try:
            if temoin == "WM":
                ecrits = ecrits._replace(listes=tuple(dict.fromkeys(ecrits.listes + (MAC_LIST,))))
                _keep_only_witness_mac_line(worktree)
                if second_list:
                    _empty_second_list(worktree)
                tete = isoler_la_tete(worktree)      # aucun passage de gate ne suit : la passe ne doit effacer aucune empreinte du Mac
                try:
                    code, sortie = passage_mac(worktree, env)
                finally:
                    remettre_la_tete(worktree, tete)
            else:
                if temoin == "W3":
                    others = _other_specs(worktree)
                    ecrits = ecrits._replace(listes=ecrits.listes + others)
                    if others and _git(worktree, "rm", "-q", "--", *others)[0] != 0:
                        raise NonConcluant("e2e", "sortie illisible : e2e")
                code, sortie = passage_conteneur(Path(worktree) / "tools" / "ci_local.sh", worktree, env, PASSAGE_ARGUMENTS[temoin])
            _keep_output(demande, temoin, sortie)
            verdict = verdict_temoin(temoin, sortie, code, (demande.attendus or ROUGES_ATTENDUS).get(temoin))
            if verdict.etat != "tenu" and diagnostic is not None:
                diagnostic.extend((f"témoin {temoin}", *red_test_lines(sortie, PASSAGE_DU_TEMOIN[temoin])))
        finally:
            retablir(worktree, ecrits, demande.sommet_train)
            if second_list:     # from the checked-out commit, apart from `retablir`: its single checkout fails on a path the commit does not hold
                _git(worktree, "checkout", "-q", "HEAD", "--", BOTH_LIST)
    return verdict


def etape_temoins(demande):
    """Tous les témoins, toujours (décision de l'auteur du 24/12 : durée stable) : chacun dans le worktree témoin (détaché sur le sommet jugé), un à la fois, un témoin non tenu n'arrête pas les
    suivants ; le worktree est retiré sans force. Rend un `Resultat` : une ligne par témoin, le verdict du premier refus sinon du premier non concluant."""
    env = _env_de(demande)
    lignes, verdicts, residus, diagnostic = [], [], [], []
    worktree, cree = _chemin_worktree(demande, "temoin"), False
    try:
        creer_worktree(demande.depot, worktree, demande.sommet_train)
        cree = True
        for temoin in ORDRE_DES_PASSAGES:
            try:
                v = _passer_temoin(demande, worktree, temoin, env, diagnostic)
            except NonConcluant as e:
                v = e.verdict()
            except Exception as e:      # le doute refuse : jamais une trace
                v = _non_concluant(PASSAGE_DU_TEMOIN[temoin], f"erreur inattendue ({type(e).__name__})")
            verdicts.append(v)
            etat = {"tenu": "tenu", "refuse": "refusé", "non_concluant": "non concluant"}[v.etat]
            lignes.append(f"{temoin} : {etat}" + (f" : {' ; '.join(v.details)}" if v.details else ""))
    except NonConcluant as e:
        verdicts.append(e.verdict())
        lignes.append(f"témoins non lancés : {e.cause}")
    finally:
        if cree and not retirer_worktree(demande.depot, worktree):
            residus.append(str(worktree))
    verdict = next((v for etat in ("refuse", "non_concluant") for v in verdicts if v.etat == etat), Verdict("tenu", "preuve", ()))
    return Resultat(verdict, tuple(lignes), tuple(residus), tuple(diagnostic))


# --- Nettoyage d'une sortie anormale (R16 de la revue de T2 ; D2 (c)) ----------------------------------------------------------------------------

def nettoyer(depot, worktrees, sommet_train):
    """Retire, SANS force, le worktree témoin qu'une sortie anormale a laissé, s'il existe et si le dépôt le connaît : la tête est remise sur `sommet_train`, l'index aussi, les fichiers des témoins,
    les listes complétées et les spécifications retirées sont repris par leurs chemins connus, puis le worktree est retiré sans force. Rend les chemins que le retrait sans force n'a pas pu retirer
    (jamais un retrait forcé, jamais une commande sur un dossier que le dépôt ne connaît pas comme worktree)."""
    code, liste = _git(depot, "worktree", "list", "--porcelain")
    connus = {l[len("worktree "):] for l in liste.splitlines() if l.startswith("worktree ")} if code == 0 else set()
    chemins_des_temoins = tuple(c for temoin in TEMOINS for c in TEMOINS[temoin])
    residus = []
    for chemin in noms_des_worktrees(worktrees, sommet_train).values():
        if not Path(chemin).exists() or str(chemin) not in connus and str(Path(chemin).resolve()) not in connus:
            continue
        _git(chemin, "reset", "--soft", sommet_train)
        _git(chemin, "read-tree", sommet_train)
        for fichier in tuple(FICHIER_DE_LA_LISTE.values()) + (BOTH_LIST, "tests/e2e/"):     # chacun seul : un chemin absent de l'arbre ne doit pas empêcher les autres
            _git(chemin, "checkout", "-q", sommet_train, "--", fichier)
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
USAGE = ("preuve_mecanique : usage : preuve_mecanique.py run --sommet <c> [--depot <chemin>] | "
         "nettoyer --sommet-train <c> [--depot <chemin>] | juger --temoin W1|W2|W3|WM --code <n> --sortie <fichier> [--attendu <étiquette>]...")
HEX40 = re.compile(r"[0-9a-f]{40}")
OPTIONS_A_VALEUR = ("--depot", "--sommet")


class Usage(Exception):
    pass


def _analyser(arguments):
    """{option : valeur} des arguments de `run` ; Usage pour toute forme inconnue, valeur manquante, option répétée, sommet qui n'est pas un hachage de 40 caractères."""
    valeurs, i = {}, 0
    while i < len(arguments):
        option = arguments[i]
        if option not in OPTIONS_A_VALEUR or option in valeurs or i + 1 >= len(arguments):
            raise Usage()
        valeurs[option] = arguments[i + 1]
        i += 2
    if not HEX40.fullmatch(valeurs.get("--sommet", "")):
        raise Usage()
    return valeurs


def _dossiers_du_lab(env):
    """(dossier ci, dossier des worktrees) d'après les règles partagées de tools/lab_paths.py."""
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
OPTIONS_JUGER_UNIQUES = ("--temoin", "--code", "--sortie")


def _analyser_juger(arguments):
    """{option : valeur} (`--attendu` : liste) des arguments de `juger` ; Usage pour toute forme inconnue, option répétée (sauf `--attendu`), valeur manquante, code qui n'est pas un entier, témoin inconnu."""
    valeurs, attendus, i = {}, [], 0
    while i < len(arguments):
        option = arguments[i]
        if option not in (*OPTIONS_JUGER_UNIQUES, "--attendu") or i + 1 >= len(arguments) or option in valeurs:
            raise Usage()
        if option == "--attendu":
            attendus.append(arguments[i + 1])
        else:
            valeurs[option] = arguments[i + 1]
        i += 2
    if set(valeurs) != set(OPTIONS_JUGER_UNIQUES) or valeurs["--temoin"] not in TEMOINS_JUGES or not re.fullmatch(r"[0-9]{1,3}", valeurs["--code"]):
        raise Usage()
    valeurs["--attendu"] = attendus
    return valeurs


def _lire_fichier(chemin):
    try:
        return Path(chemin).read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise Usage() from None


def _juger_main(arguments):
    """`juger` : le verdict de la preuve sur une sortie enregistrée d'un témoin (W1, W2, W3 ou WM avec son ensemble rouge `--attendu`). Rien n'est lancé, aucun worktree créé, aucun fichier écrit ;
    pas de refus en session (elle ne décide rien et n'écrit rien). Codes : 0 tenu, 85 refusé, 86 non concluant, 2 usage."""
    try:
        valeurs = _analyser_juger(arguments)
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
    try:
        if argv[:1] != ["run"]:
            raise Usage()
        valeurs = _analyser(argv[1:])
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
    sommet = valeurs["--sommet"]
    demande = Demande(depot=depot, sommet_train=sommet, worktrees=worktrees,
                      dossier_ci=ci, env=dict(env))
    try:
        resultat = etape_temoins(demande)
    except Exception as e:     # le doute refuse : jamais une trace, jamais un code qui ressemble à une preuve
        print(f"preuve_mecanique : non concluante : preuve : erreur inattendue ({type(e).__name__})")
        return CODE_NON_CONCLUANT
    for ligne in (*resultat.lignes, *resultat.diagnostic):
        print(f"preuve_mecanique : {ligne}")
    for residu in resultat.residus:
        print(f"preuve_mecanique : worktree non retiré : {residu}")
    return {"tenu": CODE_TENU, "refuse": CODE_REFUSE, "non_concluant": CODE_NON_CONCLUANT}[resultat.verdict.etat]


if __name__ == "__main__":
    sys.exit(main())
