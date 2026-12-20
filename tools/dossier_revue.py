#!/usr/bin/env python3
"""PMZilla Lab : dossier de revue, préparé en lecture seule sur Git pour un relecteur (change review-dossier, R-20261128-26 (a), levier 3 des leviers de fluidité des branches jugées).

La session prépare, en lecture seule sur Git, tout ce qu'un relecteur lit : le diff, l'histoire, la liste des fichiers, la base, ce que main a changé depuis la base et son recoupement avec la branche, le
change tel qu'il est sur main, le range-diff après un rebase. Le relecteur n'a besoin que de Read.

    python3 -I tools/dossier_revue.py branche <clé> <branche> [--change <nom>] [--remplacer] [--json] [--language fr|en]
    python3 -I tools/dossier_revue.py index   <clé> --depot <worktree> [--change <nom>] [--remplacer] [--json] [--language fr|en]
    python3 -I tools/dossier_revue.py rebase  <clé> <branche> --ancien <hash> [--change <nom>] [--remplacer] [--json] [--language fr|en]

Trois objets : une branche à son sommet, l'index d'un worktree (le diff indexé, jamais l'arbre de travail), un sommet rebasé comparé à son ancien sommet.
Le dossier est écrit sous <dossier des brouillons du lab>/<clé>/dossier-<12 premiers caractères du sommet> (dossier-index-<12 premiers caractères de l'empreinte de
l'index> pour un index) : un dossier temporaire frère, renommé en entier, jamais un dossier partiel sous son nom final. Le dossier des brouillons vient de
tools/lab_paths.py, il n'est jamais créé ; aucun lien symbolique n'est suivi sous lui ; modes 0700 et 0600.

Fichiers (design D4) : index.md (format 1 : le sommet, la base, main, la date de Paris, l'outil et s'il est modifié, le change, les comptes, puis le tableau
fichier / lignes / sha256), diff.patch, diff-index.patch (index), historique.txt (hash, sujet et corps, jamais un auteur ni une adresse), fichiers.txt, base.txt,
main-depuis.txt, intersection.txt, main-intersection.patch, main-change/ (proposal, design, tasks et les specs delta, tels qu'ils sont sur main), range-diff.txt (rebase).

Git n'est lu que par une aide à liste fermée de sous-commandes (rev-parse, merge-base, diff, log, show, range-diff, ls-tree, worktree list --porcelain, symbolic-ref -q HEAD),
verrous facultatifs coupés, sans shell ; jamais d'écriture dans le dépôt. Les identités (auteurs et committers lus) sont remplacées par [auteur retiré] dans l'histoire et le
range-diff ; le contenu du dépôt (le diff, main-change/) est copié tel que Git le donne. Aucune base, aucun Jira, aucun chemin fermé, aucun réseau.

Codes de sortie : 0 dossier écrit ; 2 usage ; 3 destination refusée ou écriture impossible ; 4 lecture Git impossible ou erreur inattendue ; 78 chemins du lab introuvables.
Sur la sortie standard : le chemin relatif <clé>/<nom>, des comptes et le sommet, jamais une ligne de contenu.

Remplace : la préparation à la main des fichiers de revue par la session (diff, log, fichiers, base, main depuis la base, range-diff, diff de l'index). Retrait : quand les agents de
revue reçoivent un accès Git en lecture seule par un outil déclaré, ou par décision de l'auteur ; revu au désherbage après la refonte de la livraison (R-20261128-09).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # R-20261111-13 : python3 -I ignore PYTHONDONTWRITEBYTECODE ; l'import du module voisin n'écrit aucun .pyc
_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)
import lab_paths  # noqa: E402

FORMAT = 1
MARQUE = "[auteur retiré]"
OBJETS = ("branche", "index", "rebase")
MOTIF_CLE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MOTIF_ANCIEN = re.compile(r"[0-9a-f]{7,40}")
MOTIF_BRANCHE = re.compile(r"[A-Za-z0-9._/+@-]+")
TYPES_DE_BRANCHE = ("feat/", "fix/", "test/", "chore/", "spec/")
DELAI_GIT = 120
FICHIER_OUTIL = "tools/dossier_revue.py"

SOUS_COMMANDES = ("rev-parse", "merge-base", "diff", "log", "show", "range-diff", "ls-tree")
FORMES_EXACTES = {"worktree": ("worktree", "list", "--porcelain"), "symbolic-ref": ("symbolic-ref", "-q", "HEAD")}
OPTIONS_REFUSEES = ("--output", "--no-index", "--ext-diff", "--textconv", "--open-files-in-pager")
OPTIONS_DIFF = ("--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/")

CONNUS = re.compile(r"(index\.md|diff\.patch|diff-index\.patch|historique\.txt|fichiers\.txt|base\.txt|main-depuis\.txt|intersection\.txt|main-intersection\.patch|"
                    r"range-diff\.txt|main-change/(proposal|design|tasks)\.md|main-change/specs/[^/]+/spec\.md)")
ENTETE_INDEX = "dossier de revue : format="

MESSAGES = {
    "fr": {
        "ok": "dossier de revue écrit : {dossier} ({f} fichiers, {c} commits, {i} fichiers communs avec main)",
        "ok_sommet": "sommet : {sommet}",
        "cle": "clé invalide : un seul segment en minuscules, chiffres et tirets",
        "change": "nom de change invalide",
        "branche": "branche introuvable : {branche}",
        "ancien": "ancien sommet introuvable ou mal formé",
        "etranger": "dépôt étranger : le worktree n'appartient pas au dépôt de l'outil",
        "aucun_propre": "aucun commit propre : le sommet est déjà dans main",
        "index_vide": "index vide : rien à relire",
        "brouillons": "dossier des brouillons introuvable",
        "hors": "destination refusée : hors du dossier des brouillons",
        "lien": "destination refusée : lien symbolique",
        "present": "dossier déjà présent : {dossier} (--remplacer pour le refaire)",
        "non_reconnu": "dossier existant non reconnu : {dossier}",
        "ecriture": "écriture impossible : {dossier}",
        "main": "main introuvable",
        "base": "aucune base commune avec main",
        "git": "lecture git impossible : {etape}",
        "inattendue": "erreur inattendue : {type}",
    },
    "en": {
        "ok": "review dossier written: {dossier} ({f} files, {c} commits, {i} files in common with main)",
        "ok_sommet": "tip: {sommet}",
        "cle": "invalid key: one segment of lower case letters, digits and hyphens",
        "change": "invalid change name",
        "branche": "branch not found: {branche}",
        "ancien": "former tip not found or malformed",
        "etranger": "foreign repository: the worktree does not belong to the tool's repository",
        "aucun_propre": "no own commit: the tip is already in main",
        "index_vide": "empty index: nothing to review",
        "brouillons": "drafts folder not found",
        "hors": "destination refused: outside the drafts folder",
        "lien": "destination refused: symbolic link",
        "present": "dossier already present: {dossier} (--remplacer to redo it)",
        "non_reconnu": "existing folder not recognised: {dossier}",
        "ecriture": "write impossible: {dossier}",
        "main": "main not found",
        "base": "no common base with main",
        "git": "git read impossible: {etape}",
        "inattendue": "unexpected error: {type}",
    },
}


class ErreurDossier(Exception):
    """Un refus ou un échec dit par une phrase de D8 ; son code de sortie ; str() est la phrase (dans la langue donnée, français par défaut)."""

    def __init__(self, code, cle, langue="fr", **valeurs):
        self.code = code
        self.cle = cle
        self.valeurs = valeurs
        self.langue = langue if langue in MESSAGES else "fr"
        super().__init__(self.formater(self.langue))

    def formater(self, langue):
        langue = langue if langue in MESSAGES else "fr"
        return MESSAGES[langue][self.cle].format(**self.valeurs)


class ErreurGit(Exception):
    """Un appel de Git qui a échoué (code de retour, ou -1 : lancement impossible ou délai dépassé)."""

    def __init__(self, code):
        self.code = code
        super().__init__("git %s" % code)


def _verifier(arguments):
    """Refus avant tout processus : sous-commande hors de la liste fermée, forme non exacte de worktree et de symbolic-ref, options refusées (D2)."""
    if not arguments:
        raise ValueError("aucun argument")
    sous = arguments[0]
    if sous in FORMES_EXACTES:
        if tuple(arguments) != FORMES_EXACTES[sous]:
            raise ValueError("forme refusée : " + sous)
    elif sous not in SOUS_COMMANDES:
        raise ValueError("sous-commande refusée : " + sous)
    avant = arguments[:arguments.index("--")] if "--" in arguments else arguments
    for argument in avant[1:]:
        if argument.startswith("-O"):
            raise ValueError("option refusée : -O")
        for option in OPTIONS_REFUSEES:
            if argument == option or argument.startswith(option + "="):
                raise ValueError("option refusée : " + option)


def essayer_git(depot, *arguments):
    """Lance une lecture Git dans le dossier donné ; rend (code de retour, sortie standard en octets). Les verrous facultatifs sont coupés, aucun shell, un délai."""
    arguments = tuple(str(a) for a in arguments)
    _verifier(arguments)
    commande = ["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=false", "--no-pager", *arguments]
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        r = subprocess.run(commande, cwd=str(depot), env=env, capture_output=True, timeout=DELAI_GIT, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise ErreurGit(-1)
    return r.returncode, r.stdout


def lire_git(depot, *arguments):
    """Une lecture Git qui doit réussir (code 0) ; rend la sortie standard en octets, lève ErreurGit sinon."""
    code, sortie = essayer_git(depot, *arguments)
    if code != 0:
        raise ErreurGit(code)
    return sortie


def _git(depot, etape, *arguments):
    try:
        return lire_git(depot, *arguments)
    except ErreurGit:
        raise ErreurDossier(4, "git", etape=etape)


def _git_rc(depot, etape, *arguments):
    """Comme _git mais le code 1 est une réponse (rien trouvé) : rend (code, sortie) pour 0 et 1, échec de l'étape pour le reste."""
    try:
        code, sortie = essayer_git(depot, *arguments)
    except ErreurGit:
        raise ErreurDossier(4, "git", etape=etape)
    if code not in (0, 1):
        raise ErreurDossier(4, "git", etape=etape)
    return code, sortie


def _texte(octets):
    return octets.decode("utf-8", "replace")


def _hash(octets):
    return _texte(octets).strip()


def _sha(octets):
    return hashlib.sha256(octets).hexdigest()


def _lignes(octets):
    return [l for l in _texte(octets).split("\n") if l]


def _depaqueter(chemin):
    """Un chemin tel que Git le cite (entre guillemets, échappements du C) vers le chemin réel ; un chemin sans guillemets est rendu tel quel."""
    if len(chemin) < 2 or chemin[0] != '"' or chemin[-1] != '"':
        return chemin
    s = chemin[1:-1]
    sortie = bytearray()
    simples = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, "\\": 92, '"': 34}
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            i += 1
            c = s[i]
            if c in "01234567":
                j = i
                while j < len(s) and j < i + 3 and s[j] in "01234567":
                    j += 1
                sortie.append(int(s[i:j], 8) & 0xFF)
                i = j
                continue
            sortie.append(simples.get(c, ord(c) & 0xFF))
        else:
            sortie.extend(c.encode("utf-8"))
        i += 1
    return sortie.decode("utf-8", "replace")


def _liste(lignes):
    """Une liste vide s'écrit « (aucun) » sur une ligne (D4)."""
    return ("\n".join(lignes) + "\n") if lignes else "(aucun)\n"


class Identites:
    """Les noms et adresses des auteurs et committers lus, gardés en mémoire seulement ; remplace leurs occurrences par la marque et les compte."""

    def __init__(self):
        self.valeurs = set()
        self.retirees = 0
        self._motif = None

    def ajouter(self, *valeurs):
        for v in valeurs:
            v = v.strip()
            if len(v) >= 3 and v not in self.valeurs:
                self.valeurs.add(v)
                self._motif = None

    def remplacer(self, texte):
        if not self.valeurs:
            return texte
        if self._motif is None:
            ordre = sorted(self.valeurs, key=lambda v: (-len(v), v))
            self._motif = re.compile("|".join(re.escape(v) for v in ordre), re.IGNORECASE)
        texte, n = self._motif.subn(MARQUE, texte)
        self.retirees += n
        return texte

    def lignes_auteur(self, texte):
        """Une ligne « Author: ... » (après les marques du diff et les espaces) garde son préfixe et devient « Author: [auteur retiré] »."""
        texte, n = re.subn(r"^([ \t]*(?:[-+][ \t]*)?)Author:[^\n]*$", lambda m: m.group(1) + "Author: " + MARQUE, texte, flags=re.MULTILINE)
        self.retirees += n
        return texte


def _resoudre(depot, etape, reference):
    """Le hash complet d'une référence ou d'un commit (rev-parse --verify -q) ; None quand il n'existe pas (code 1) ; l'étape en échec pour tout autre code."""
    code, sortie = _git_rc(depot, etape, "rev-parse", "--verify", "-q", reference + "^{commit}")
    h = _hash(sortie)
    return h if code == 0 and re.fullmatch(r"[0-9a-f]{40,64}", h) else None


def _arbres(depot):
    """Les worktrees de git worktree list --porcelain : liste de (dossier, branche ou None)."""
    blocs, courant = [], {}
    for ligne in _texte(_git(depot, "arbre", "worktree", "list", "--porcelain")).split("\n"):
        if not ligne:
            if courant:
                blocs.append(courant)
            courant = {}
            continue
        cle, _, valeur = ligne.partition(" ")
        courant[cle] = valeur
    if courant:
        blocs.append(courant)
    return [(b.get("worktree", ""), b.get("branch")) for b in blocs]


def _paris():
    try:
        from zoneinfo import ZoneInfo
        maintenant = datetime.datetime.now(ZoneInfo("Europe/Paris"))
    except Exception:
        maintenant = datetime.datetime.now().astimezone()
    return maintenant.isoformat(timespec="seconds")


def _outil(code):
    """(hash de HEAD de la racine du code, « oui » ou « non » : le fichier de l'outil diffère de HEAD). Seule lecture d'un arbre de travail hors de l'objet index :
    le fichier de l'outil lui-même, jamais le dépôt relu."""
    tete = _hash(_git(code, "outil", "rev-parse", "HEAD"))
    code_retour, sortie = _git_rc(code, "outil", "rev-parse", "--verify", "-q", "HEAD:" + FICHIER_OUTIL)
    if code_retour != 0:
        return tete, "oui"
    donnees = Path(__file__).resolve().read_bytes()
    blob = hashlib.sha1(b"blob %d\0" % len(donnees) + donnees).hexdigest()
    return tete, ("non" if blob == _hash(sortie) else "oui")


def _nom_de_change(branche):
    """Le change candidat d'un nom de branche : sans son type ni son -t<n> final ; None quand il n'a pas la forme d'un nom de change."""
    if not branche:
        return None
    nom = branche
    for prefixe in TYPES_DE_BRANCHE:
        if nom.startswith(prefixe):
            nom = nom[len(prefixe):]
            break
    nom = re.sub(r"-t[0-9]+$", "", nom)
    return nom if len(nom) <= 40 and MOTIF_CLE.fullmatch(nom) else None


def construire_dossier(depot, objet, cle, branche=None, ancien=None, change=None):
    """Lit Git (lecture seule) et rend l'enregistrement du dossier : les champs de D5, les comptes et le contenu de chaque fichier (clé « contenu », nom -> octets) ;
    n'écrit rien. depot : le dépôt principal (branche, rebase) ou le worktree dont on relit l'index (index)."""
    depot = Path(depot)
    code = Path(lab_paths.code_root(__file__))
    identites = Identites()
    ancienne_base = ancien_hash = diff_index = None
    arbre = "aucun"

    if objet == "index":
        commun = _hash(_git(depot, "arbre", "rev-parse", "--path-format=absolute", "--git-common-dir"))
        commun_outil = _hash(_git(code, "outil", "rev-parse", "--path-format=absolute", "--git-common-dir"))
        if os.path.realpath(commun) != os.path.realpath(commun_outil):
            raise ErreurDossier(2, "etranger")
        sommet = _resoudre(depot, "sommet", "HEAD")
        if sommet is None:
            raise ErreurDossier(4, "git", etape="sommet")
        code_s, sortie_s = _git_rc(depot, "sommet", "symbolic-ref", "-q", "HEAD")
        nom_branche = None
        if code_s == 0:
            nom_branche = _hash(sortie_s)
            nom_branche = nom_branche[len("refs/heads/"):] if nom_branche.startswith("refs/heads/") else nom_branche
        arbre = os.path.basename(os.path.abspath(str(depot))) or "aucun"
    else:
        if not MOTIF_BRANCHE.fullmatch(branche or "") or ".." in branche:
            raise ErreurDossier(2, "branche", branche=branche)
        sommet = _resoudre(depot, "sommet", "refs/heads/" + branche)
        if sommet is None:
            raise ErreurDossier(2, "branche", branche=branche)
        nom_branche = branche
        if objet == "rebase":
            if not ancien or not MOTIF_ANCIEN.fullmatch(ancien):
                raise ErreurDossier(2, "ancien")
            ancien_hash = _resoudre(depot, "sommet", ancien)
            if ancien_hash is None:
                raise ErreurDossier(2, "ancien")

    principal = _resoudre(depot, "main", "refs/heads/main")
    if principal is None:
        raise ErreurDossier(4, "main")
    code_b, sortie_b = _git_rc(depot, "base", "merge-base", principal, sommet)
    base = _hash(sortie_b)
    if code_b != 0 or not base:
        raise ErreurDossier(4, "base")
    if objet != "index" and base == sommet:
        raise ErreurDossier(2, "aucun_propre")
    if objet == "rebase":
        code_a, sortie_a = _git_rc(depot, "base", "merge-base", principal, ancien_hash)
        ancienne_base = _hash(sortie_a)
        if code_a != 0 or not ancienne_base:
            raise ErreurDossier(4, "base")

    # le change tel qu'il est sur main (R-20261127-14)
    candidat = change if change else _nom_de_change(nom_branche)
    fichiers_change = {}
    capacites = []
    nom_change = None
    if candidat:
        listage = _lignes(_git(depot, "change", "ls-tree", "-r", "--name-only", principal, "openspec/changes/%s/" % candidat))
        prefixe = "openspec/changes/%s/" % candidat
        presents = {l[len(prefixe):] for l in listage if l.startswith(prefixe)}
        if change or "proposal.md" in presents:
            nom_change = candidat
            for nom in ("proposal.md", "design.md", "tasks.md"):
                if nom in presents:
                    fichiers_change[nom] = _git(depot, "change", "show", "%s:%s%s" % (principal, prefixe, nom))
            for p in sorted(presents):
                m = re.fullmatch(r"specs/([^/]+)/spec\.md", p)
                if m:
                    capacites.append(m.group(1))
                    fichiers_change[p] = _git(depot, "change", "show", "%s:%s%s" % (principal, prefixe, p))

    # l'histoire, sans auteur ni adresse
    plage = "%s..%s" % (base, sommet)
    format_log = "--format=%H%x1f%P%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%s%x1f%b%x1e"
    enregistrements = []
    for brut in _texte(_git(depot, "historique", "log", "--no-color", "--topo-order", "--reverse", format_log, plage)).split("\x1e"):
        brut = brut.strip("\n")
        if not brut:
            continue
        champs = brut.split("\x1f")
        if len(champs) < 8:
            continue
        identites.ajouter(*champs[2:6])
        enregistrements.append(champs)
    if objet == "rebase":
        for brut in _texte(_git(depot, "historique", "log", "--no-color", "--format=%an%x1f%ae%x1f%cn%x1f%ce%x1e", "%s..%s" % (ancienne_base, ancien_hash))).split("\x1e"):
            identites.ajouter(*brut.strip("\n").split("\x1f"))
    blocs = []
    for h, parents, _an, _ae, _cn, _ce, sujet, corps in (e[:8] for e in enregistrements):
        bloc = "commit %s%s\n%s\n" % (h, " fusion" if len(parents.split()) > 1 else "", sujet)
        if corps.strip():
            bloc += "\n" + corps.strip("\n") + "\n"
        blocs.append(bloc)
    historique = "\n".join(blocs)

    # le diff, la liste, main depuis la base et le recoupement
    cache = ["--cached"] if objet == "index" else []
    cible = [] if objet == "index" else [sommet]
    if objet == "index":
        diff_index = _git(depot, "diff", "diff", "--cached", *OPTIONS_DIFF, "HEAD")
        if not diff_index:
            raise ErreurDossier(2, "index_vide")
    diff = _git(depot, "diff", "diff", *cache, *OPTIONS_DIFF, base, *cible)
    liste = _git(depot, "fichiers", "diff", *cache, "--name-status", *OPTIONS_DIFF, base, *cible)
    depuis = _git(depot, "main", "diff", "--name-status", *OPTIONS_DIFF, base, principal)
    lignes_f = _lignes(liste)
    lignes_m = _lignes(depuis)
    chemins_m = {l.split("\t", 1)[-1] for l in lignes_m}
    communs = [l.split("\t", 1)[-1] for l in lignes_f if l.split("\t", 1)[-1] in chemins_m]
    extrait = b""
    if communs:
        extrait = _git(depot, "extrait", "diff", *OPTIONS_DIFF, base, principal, "--", *[":(literal)" + _depaqueter(c) for c in communs])
    historique = identites.remplacer(historique)
    if objet == "index":
        n_index = len(re.findall(r"^diff --git ", _texte(diff_index), flags=re.MULTILINE))
        historique += ("\n" if historique else "") + "index non commité : %d fichiers\n" % n_index

    if objet != "index":
        for dossier_arbre, ref in _arbres(depot):
            if ref == "refs/heads/" + nom_branche:
                arbre = os.path.basename(dossier_arbre.rstrip("/")) or "aucun"
                break

    range_diff = None
    if objet == "rebase":
        brut = _texte(_git(depot, "range-diff", "range-diff", "--no-color", "%s..%s" % (ancienne_base, ancien_hash), "%s..%s" % (base, sommet)))
        range_diff = identites.remplacer(identites.lignes_auteur(brut))

    tete_outil, modifie = _outil(code)

    contenu = {
        "diff.patch": diff,
        "historique.txt": historique.encode("utf-8"),
        "fichiers.txt": liste if lignes_f else _liste([]).encode("utf-8"),
        "base.txt": (base + "\n").encode("utf-8"),
        "main-depuis.txt": depuis if lignes_m else _liste([]).encode("utf-8"),
        "intersection.txt": _liste(communs).encode("utf-8"),
        "main-intersection.patch": extrait,
    }
    if objet == "index":
        contenu["diff-index.patch"] = diff_index
    if range_diff is not None:
        contenu["range-diff.txt"] = range_diff.encode("utf-8")
    for nom, octets in fichiers_change.items():
        contenu["main-change/" + nom] = octets

    empreinte = _sha(diff_index) if objet == "index" else None
    nom_dossier = ("dossier-index-" + empreinte[:12]) if objet == "index" else ("dossier-" + sommet[:12])
    comptes = {"commits": len(enregistrements), "fichiers": len(lignes_f), "fichiers_main": len(lignes_m), "fichiers_communs": len(communs),
               "identites_retirees": identites.retirees}

    index = ["dossier de revue : format=%d ; objet=%s ; sommet=%s" % (FORMAT, objet, sommet),
             "cle : " + cle,
             "branche : " + (nom_branche or "aucune"),
             "arbre : " + arbre,
             "sommet : " + sommet]
    if objet == "index":
        index.append("empreinte_index : " + empreinte)
    if objet == "rebase":
        index += ["ancien : " + ancien_hash, "ancienne_base : " + ancienne_base]
    index += ["base : " + base, "main : " + principal, "date : " + _paris(), "outil : " + tete_outil, "outil_modifie : " + modifie,
              "change : " + (nom_change or "aucun")]
    if nom_change:
        for nom in ("proposal.md", "design.md", "tasks.md"):
            index.append("main-change/%s : %s" % (nom, "présent" if nom in fichiers_change else "absent de main"))
        for capacite in capacites:
            index.append("main-change/specs/%s/spec.md : présent" % capacite)
    index += ["commits : %d" % comptes["commits"], "fichiers : %d" % comptes["fichiers"], "fichiers_main : %d" % comptes["fichiers_main"],
              "fichiers_communs : %d" % comptes["fichiers_communs"], "identites_retirees : %d" % comptes["identites_retirees"], "",
              "| fichier | lignes | sha256 |", "|---|---|---|"]
    for nom in sorted(contenu):
        index.append("| %s | %d | %s |" % (nom, len(contenu[nom].splitlines()), _sha(contenu[nom])))
    contenu["index.md"] = ("\n".join(index) + "\n").encode("utf-8")

    return {"format": FORMAT, "objet": objet, "cle": cle, "nom": nom_dossier, "sommet": sommet, "base": base, "main": principal,
            "empreinte_index": empreinte, "change": nom_change, "comptes": comptes, "contenu": contenu}


def _dans(racine, chemin):
    return chemin != racine and os.path.commonpath([racine, chemin]) == racine


def _connu(dossier):
    """Vrai quand le dossier existant ne contient que des fichiers que l'outil écrit (noms de D4), sans lien symbolique."""
    for ici, sous, fichiers in os.walk(dossier, followlinks=False):
        for nom in sous + fichiers:
            chemin = os.path.join(ici, nom)
            if os.path.islink(chemin):
                return False
        for nom in fichiers:
            if not CONNUS.fullmatch(os.path.relpath(os.path.join(ici, nom), dossier).replace(os.sep, "/")):
                return False
    return True


def _supprimer(dossier):
    for ici, sous, fichiers in os.walk(dossier, topdown=False, followlinks=False):
        for nom in fichiers:
            os.remove(os.path.join(ici, nom))
        for nom in sous:
            os.rmdir(os.path.join(ici, nom))
    os.rmdir(dossier)


def _ecrire_fichier(racine, nom, octets):
    morceaux = nom.split("/")
    ici = racine
    for m in morceaux[:-1]:
        ici = os.path.join(ici, m)
        if not os.path.isdir(ici):
            os.mkdir(ici, 0o700)
            os.chmod(ici, 0o700)
    fd = os.open(os.path.join(ici, morceaux[-1]), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, octets)
    finally:
        os.close(fd)


def ecrire_dossier(enregistrement, brouillons, langue="fr", remplacer=False):
    """Écrit le dossier sous le dossier des brouillons (D7) : confiné, sans lien, dans un dossier temporaire frère renommé en entier ; rend l'enregistrement
    (format, objet, clé, dossier relatif, sommet, base, main, empreinte, change, comptes, fichiers). Lève ErreurDossier (code 3) : jamais un dossier partiel."""
    cle, nom = enregistrement["cle"], enregistrement["nom"]

    def refus(code, message, **valeurs):
        raise ErreurDossier(code, message, langue=langue, **valeurs)

    relatif = "%s/%s" % (cle, nom)
    racine = os.path.realpath(str(brouillons))
    if not os.path.isdir(racine):
        refus(3, "brouillons")
    dossier_cle = os.path.join(racine, cle)
    if os.path.islink(dossier_cle):
        refus(3, "lien")
    if not _dans(racine, os.path.realpath(dossier_cle)):
        refus(3, "hors")
    destination = os.path.join(dossier_cle, nom)
    if os.path.islink(destination):
        refus(3, "lien")
    existe = os.path.lexists(destination)
    if existe:
        if not remplacer:
            refus(3, "present", dossier=relatif)
        entete = ""
        try:
            with open(os.path.join(destination, "index.md"), "r", encoding="utf-8", errors="replace") as f:
                entete = f.readline()
        except OSError:
            pass
        if not entete.startswith(ENTETE_INDEX) or not _connu(destination):
            refus(3, "non_reconnu", dossier=relatif)
    temporaire = os.path.join(dossier_cle, ".%s.tmp-%d" % (nom, os.getpid()))
    cree = False
    ecartee = None
    try:
        if not os.path.isdir(dossier_cle):
            os.mkdir(dossier_cle, 0o700)
            os.chmod(dossier_cle, 0o700)
        os.mkdir(temporaire, 0o700)
        cree = True
        os.chmod(temporaire, 0o700)
        for fichier, octets in enregistrement["contenu"].items():
            _ecrire_fichier(temporaire, fichier, octets)
        if existe:
            ecartee = os.path.join(dossier_cle, ".%s.old-%d" % (nom, os.getpid()))
            os.rename(destination, ecartee)
            try:
                os.rename(temporaire, destination)
            except OSError:
                os.rename(ecartee, destination)
                ecartee = None
                raise
        else:
            os.rename(temporaire, destination)
        cree = False
        if ecartee:
            _supprimer(ecartee)
    except OSError:
        if cree:
            try:
                _supprimer(temporaire)
            except OSError:
                pass
        refus(3, "ecriture", dossier=relatif)
    fichiers = [{"nom": n, "lignes": len(o.splitlines()), "sha256": _sha(o)} for n, o in sorted(enregistrement["contenu"].items())]
    return {"format": enregistrement["format"], "objet": enregistrement["objet"], "cle": cle, "dossier": relatif, "sommet": enregistrement["sommet"],
            "base": enregistrement["base"], "main": enregistrement["main"], "empreinte_index": enregistrement["empreinte_index"], "change": enregistrement["change"],
            "comptes": dict(enregistrement["comptes"]), "fichiers": fichiers}


def _langue(argv):
    for i, a in enumerate(argv):
        valeur = argv[i + 1] if a == "--language" and i + 1 < len(argv) else (a.split("=", 1)[1] if a.startswith("--language=") else None)
        if valeur is not None:
            return valeur if valeur in MESSAGES else "fr"
    return "fr"


def _analyseur():
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--change", help="nom du change d'openspec/changes lu sur main (défaut : celui de la branche, sans son type ni son -t<n>)")
    parent.add_argument("--remplacer", action="store_true", help="refaire un dossier du même nom déjà écrit par l'outil")
    parent.add_argument("--json", action="store_true", help="écrire l'enregistrement du dossier en JSON sur la sortie standard")
    parent.add_argument("--language", choices=sorted(MESSAGES), default="fr", help="langue des phrases : fr (défaut) ou en")
    analyseur = argparse.ArgumentParser(prog="dossier_revue.py", description="Dossier de revue, lecture seule sur Git.")
    sous = analyseur.add_subparsers(dest="objet", required=True)
    p = sous.add_parser("branche", parents=[parent])
    p.add_argument("cle", help="le sous-dossier des brouillons : un segment en minuscules, chiffres et tirets, 40 caractères au plus")
    p.add_argument("branche")
    p = sous.add_parser("index", parents=[parent])
    p.add_argument("cle", help="le sous-dossier des brouillons : un segment en minuscules, chiffres et tirets, 40 caractères au plus")
    p.add_argument("--depot", required=True, help="le worktree dont on relit l'index (du même dépôt que l'outil)")
    p = sous.add_parser("rebase", parents=[parent])
    p.add_argument("cle", help="le sous-dossier des brouillons : un segment en minuscules, chiffres et tirets, 40 caractères au plus")
    p.add_argument("branche")
    p.add_argument("--ancien", required=True, help="l'ancien sommet, 7 à 40 caractères hexadécimaux en minuscules")
    return analyseur


def _executer(argv, langue):
    if len(argv) >= 2 and argv[0] in OBJETS and argv[1].startswith("-") and not argv[1].startswith("--") and argv[1] != "-h":
        raise ErreurDossier(2, "cle")   # une clé qui commence par un tiret n'est jamais valide ; argparse la prendrait pour une option
    args = _analyseur().parse_args(argv)
    if not (len(args.cle) <= 40 and MOTIF_CLE.fullmatch(args.cle)):
        raise ErreurDossier(2, "cle")
    if args.change is not None and not (len(args.change) <= 40 and MOTIF_CLE.fullmatch(args.change)):
        raise ErreurDossier(2, "change")
    if args.objet == "rebase" and not MOTIF_ANCIEN.fullmatch(args.ancien):
        raise ErreurDossier(2, "ancien")
    dossiers = lab_paths.resolve_or_exit(lang=langue)
    brouillons = dossiers["lab_folder"] / "brouillons"
    depot = Path(args.depot) if args.objet == "index" else dossiers["content_root"]
    enregistrement = construire_dossier(depot, args.objet, args.cle, branche=getattr(args, "branche", None), ancien=getattr(args, "ancien", None), change=args.change)
    resultat = ecrire_dossier(enregistrement, brouillons, langue=langue, remplacer=args.remplacer)
    if args.json:
        print(json.dumps(resultat, ensure_ascii=False, indent=2))
    else:
        c = resultat["comptes"]
        print(MESSAGES[langue]["ok"].format(dossier=resultat["dossier"], f=len(resultat["fichiers"]), c=c["commits"], i=c["fichiers_communs"]))
        print(MESSAGES[langue]["ok_sommet"].format(sommet=resultat["sommet"]))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    langue = _langue(argv)
    try:
        return _executer(argv, langue)
    except ErreurDossier as e:
        print(e.formater(langue), file=sys.stderr)
        return e.code
    except Exception as e:   # jamais une trace ni un texte de Git : le type seulement
        print(MESSAGES[langue]["inattendue"].format(type=type(e).__name__), file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
