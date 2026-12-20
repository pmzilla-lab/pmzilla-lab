#!/usr/bin/env python3
"""PMZilla Lab : contrôle et audit d'un verrou npm modifié par la session (décisions R-20261118-17, point 2, et R-20261118-36).

    python3 -I <espace de travail>/tools/npm_verrou_session.py installer [--resoudre] <dossier mothra d'un worktree>

Décision de l'auteur (R-20261118-17) : « verrou npm modifié : installation et audit autonomes si l'audit ne signale aucune vulnérabilité haute ou
critique et si les dépendances restent dans les bornes déjà déclarées. Nouvelle dépendance directe ou montée de version majeure : remonte à
l'auteur. » Précisée par R-20261118-36 : l'outil n'installe rien sur le Mac. Il résout le verrou (`npm install --package-lock-only
--ignore-scripts`, seulement avec `--resoudre`), contrôle les bornes et les sources, puis audite (`npm audit --package-lock-only`) ; aucun
script de paquet ne tourne sur le Mac et aucun node_modules n'est écrit. L'installation réelle des paquets se fait après l'audit, dans le conteneur
de preuve : la CI locale et le train installent déjà le verrou dans le conteneur (rien n'y change).

Ordre, sans exception :
  1. le lieu et l'état : le dossier est le dossier mothra d'un worktree lié du lab (jamais l'espace de travail ni le dossier d'exécution), arbre
     propre, aucune fin en cours, origin/main lisible, package.json et .npmrc identiques à origin/main (conditions de tools/npm_ci_conditions.py,
     moins l'égalité des verrous, que l'étape suivante remplace) ;
  2. les bornes et les sources, lues dans le verrou modifié et dans celui d'origin/main, avant tout npm : mêmes dépendances directes et mêmes
     bornes déclarées (espaces de travail compris), chaque dépendance directe installée dans sa borne déclarée, aucune version majeure nouvelle
     (comparée par chemin et par nom de paquet ; 0.y est une majeure sur y) ; toute entrée nouvelle ou modifiée vient de
     https://registry.npmjs.org/ avec son intégrité et à l'URL exacte de son archive (`resolved` égal à
     https://registry.npmjs.org/<nom>/-/<nom sans portée>-<version>.tgz, nom et version lus de l'entrée), sans alias (`name` différent de la
     clé), sans lien d'espace de travail nouveau ou changé, et une entrée à version égale garde sa source et son intégrité ; un paquet
     transitif nouveau du registre est permis, sa version lue ; une clé nouvelle hors de node_modules refuse ; toute borne ou version illisible
     refuse ;
  3. avec `--resoudre` seulement : `npm install --package-lock-only --ignore-scripts --no-audit --no-fund` ; le verrou écrit est alors contrôlé
     comme à l'étape 2 (le worktree reste modifié : le verrou résolu est à commiter par la session) ;
  4. l'audit : `npm audit --json --package-lock-only` ; aucune vulnérabilité haute ni critique, sinon refus ; un résultat illisible, une erreur de
     npm ou une sortie absente refuse aussi (fermé par défaut).
Un refus des étapes 1 et 2 ne lance aucun npm. Un environnement qui configure npm (npm_config_*, NODE_OPTIONS) refuse. L'outil ne lance que `npm
audit` et `npm install`, toujours avec `--package-lock-only` : jamais `npm ci`, jamais d'option de forçage.

L'outil se lance sous `python3 -I`, par le chemin absolu de sa copie de l'espace de travail seulement, vérifié sur son chemin résolu (la copie d'un worktree, que la branche écrit, ou celle du
dossier d'exécution est refusée avant tout, comme gh_issue.py). Il est classé `juge` (tools/finish_protected.txt) et protégé en écriture par les
règles deny de .claude/deny/41-protection-gardes.txt.

Le module ne lance npm que par son exécuteur (liste d'arguments, sans shell, entrée standard fermée, borne de temps) ; les tests lui en donnent
un faux. Bibliothèque standard seulement ; Git en lecture (celles du module des conditions, dont il appelle `_Git`, `_propre` et `DELAI_TOTAL` : un
test garde ces noms). Limites énoncées : ni ~/.npmrc ni la configuration globale de npm ne sont lues ; `npm` est pris dans le PATH de la session ;
sous le bac à sable, le réseau vers registry.npmjs.org est celui que R-20261118-36 (1) décide.

Codes de sortie : 0 verrou contrôlé et audité, aucune vulnérabilité haute ou critique ; 2 refus, usage incorrect ou échec de npm.

Un refus est une ligne unique sur la sortie d'erreur, qui finit par « remonte à l'auteur. ». Aucun code neuf : 0 et 2 sont ceux de la garde npm.

Exemple (les arguments ; le lancement réel est sous `python3 -I`, par le chemin absolu de la copie de l'espace de travail, comme ci-dessus) :
    python3 tools/npm_verrou_session.py installer ../worktrees/wt-exemple/mothra

Remplace en partie : R-20261031-53 (le verrou modifié reste à l'auteur, tools/npm_guard.py), pour ce seul cas : le `npm ci` d'un verrou identique
à origin/main reste tel quel et le verrou modifié reste refusé à `npm ci` seul ; la garde et les règles deny de `npm ci` ne changent pas.
Retrait : tombe avec R-20261118-17 et R-20261118-36 si l'auteur les retire, et avec le changement qui donne à un worktree son node_modules sans
npm de la session (condition de retrait de tools/npm_ci_conditions.py, R-20261030-39 point 2).
"""
import json
import os
import re
import subprocess
import sys
import time

_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)

import npm_ci_conditions  # noqa: E402  (module voisin : les conditions de lieu et d'état)

DELAI_RESOLUTION = 600
DELAI_AUDIT = 180
RESOLUTION = ["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund"]
AUDIT = ["npm", "audit", "--json", "--package-lock-only"]
SECTIONS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
REGISTRE = "https://registry.npmjs.org/"
MAX_NOMS = 5   # nombre de noms cités par phrase : la ligne reste courte
NOM_DU_SCRIPT = "npm_verrou_session.py"

PHRASES = {
    "dependance": "nouvelle dépendance directe ou borne déclarée modifiée : {d}",
    "absent": "dépendance directe absente du verrou : {d}",
    "borne": "version hors de la borne déclarée : {d}",
    "borne-illisible": "borne déclarée illisible : {d}",
    "majeure": "montée de version majeure : {d}",
    "version-illisible": "version illisible : {d}",
    "verrou-illisible": "verrou illisible : {d}",
    "source": "source ou intégrité hors du registre npm : {d}",
    "archive": "archive différente de celle du paquet et de la version annoncés : {d}",
    "cle": "entrée nouvelle hors de node_modules : {d}",
    "contenu": "contenu modifié à version égale : {d}",
    "alias": "alias de paquet : {d}",
    "lien": "lien d'espace de travail nouveau ou modifié : {d}",
    "environnement": "environnement npm configuré",
    "copie": "lancé hors de la copie de l'espace de travail",
    "impossible": "vérification impossible",
    "audit-haut": "audit : {d} vulnérabilité(s) haute(s) ou critique(s)",
    "audit-illisible": "audit : résultat illisible ou absent",
    "resolution": "npm install --package-lock-only en échec (code {d})",
}
PREFIXE = "npm verrou : refusé : "
FIN = "; remonte à l'auteur."
OK = "npm verrou : verrou contrôlé et audité, aucune vulnérabilité haute ou critique."
USAGE = "usage : npm_verrou_session.py installer [--resoudre] <dossier mothra d'un worktree>"


class BorneIllisible(Exception):
    """Une borne ou une version que ce module ne sait pas lire : refusée dans le doute."""


# --- Versions et bornes (sous-ensemble de semver, tout le reste est illisible) ----------------------------------------------------------

_PRE = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"   # identifiants non vides séparés par des points
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-(" + _PRE + r"))?(?:\+[0-9A-Za-z.-]+)?$")
_PARTIELLE = re.compile(r"^v?(\d+|[xX*])(?:\.(\d+|[xX*]))?(?:\.(\d+|[xX*]))?(?:-(" + _PRE + r"))?(?:\+[0-9A-Za-z.-]+)?$")
_NOM = re.compile(r"^(?:@[A-Za-z0-9][A-Za-z0-9._~-]*/)?[A-Za-z0-9][A-Za-z0-9._~-]*$")   # un nom de paquet, portée comprise : ni « .. », ni « % »
_JETON = re.compile(r"^(\^|~|>=|<=|>|<|=)?v?(\d+|[xX*])(\.(\d+|[xX*]))?(\.(\d+|[xX*]))?(-" + _PRE + r")?(\+[0-9A-Za-z.-]+)?$")


def lire_version(texte):
    """(majeure, mineure, correctif, préversion ou None) d'une version complète, ou BorneIllisible."""
    m = _VERSION.match(texte.strip()) if isinstance(texte, str) else None
    if not m:
        raise BorneIllisible(str(texte)[:40])
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)


def _cle_pre(pre):
    """Clé d'ordre d'une préversion : aucune préversion est supérieure à toute préversion ; chiffres avant lettres."""
    if pre is None:
        return (1,)
    return (0, tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")))


def _cle(version):
    return version[:3], _cle_pre(version[3])


def _comparer(a, b):
    ka, kb = _cle(a), _cle(b)
    return (ka > kb) - (ka < kb)


def _partielle(texte):
    """(majeure, mineure, correctif, préversion) d'une version partielle ; None à la place d'un nombre absent ou joker."""
    m = _PARTIELLE.match(texte)
    if not m:
        raise BorneIllisible(texte[:40])
    nombres = [None if g is None or g in "xX*" else int(g) for g in m.group(1, 2, 3)]
    for i, n in enumerate(nombres):   # un nombre après un joker (1.x.3) est illisible
        if n is not None and None in nombres[:i]:
            raise BorneIllisible(texte[:40])
    return nombres[0], nombres[1], nombres[2], m.group(4)


def _comparateurs(jeton):
    """Liste de (opérateur, version complète) d'un jeton de borne (opérateur facultatif, version partielle)."""
    m = re.match(r"^(\^|~|>=|<=|>|<|=)?\s*(.*)$", jeton)
    op, reste = m.group(1) or "", m.group(2)
    if not reste:
        raise BorneIllisible(jeton[:40])
    maj, mi, co, pre = _partielle(reste)
    plein = lambda a, b, c, p=None: (a or 0, b or 0, c or 0, p)   # noqa: E731
    if maj is None:   # « * », « x » : toute version ; « < * » et « > * » n'en admettent aucune pour npm : illisibles ici
        if op in ("<", ">"):
            raise BorneIllisible(jeton[:40])
        return [(">=", (0, 0, 0, None))]
    if op in ("", "="):
        if co is not None:
            return [("=", plein(maj, mi, co, pre))]
        if mi is not None:
            return [(">=", plein(maj, mi, 0)), ("<", plein(maj, mi + 1, 0))]
        return [(">=", plein(maj, 0, 0)), ("<", plein(maj + 1, 0, 0))]
    if op == "~":
        if mi is None:
            return [(">=", plein(maj, 0, 0)), ("<", plein(maj + 1, 0, 0))]
        return [(">=", plein(maj, mi, co or 0, pre)), ("<", plein(maj, mi + 1, 0))]
    if op == "^":
        bas = plein(maj, mi, co, pre)
        if maj > 0 or mi is None:
            haut = plein(maj + 1, 0, 0)
        elif mi > 0 or co is None:
            haut = plein(0, mi + 1, 0)
        else:
            haut = plein(0, 0, co + 1)
        return [(">=", bas), ("<", haut)]
    if op == ">=":
        return [(">=", plein(maj, mi, co, pre))]
    if op == ">":
        if co is not None:
            return [(">", plein(maj, mi, co, pre))]
        return [(">=", plein(maj, mi + 1, 0))] if mi is not None else [(">=", plein(maj + 1, 0, 0))]
    if op == "<":
        return [("<", plein(maj, mi, co, pre))]
    if co is not None:   # « <= »
        return [("<=", plein(maj, mi, co, pre))]
    return [("<", plein(maj, mi + 1, 0))] if mi is not None else [("<", plein(maj + 1, 0, 0))]


def _jeton_valide(jeton):
    return bool(_JETON.match(jeton))


def _ensemble(texte):
    """Comparateurs d'un ensemble (sans « || ») : jetons séparés par des blancs, ou intervalle « a - b »."""
    texte = texte.strip()
    if " - " in texte:
        bas, _, haut = texte.partition(" - ")
        if not _jeton_valide(bas.strip()) or not _jeton_valide(haut.strip()) or re.match(r"^[\^~<>=]", bas.strip() + haut.strip()):
            raise BorneIllisible(texte[:40])
        return _comparateurs(">=" + bas.strip()) + _comparateurs("<=" + haut.strip())
    resultat = []
    jetons = texte.split()
    # un opérateur seul suivi d'un blanc (« >= 1.2.0 ») est lu comme collé
    i = 0
    while i < len(jetons):
        if jetons[i] in ("^", "~", ">=", "<=", ">", "<", "=") and i + 1 < len(jetons):
            jetons[i:i + 2] = [jetons[i] + jetons[i + 1]]
        i += 1
    for jeton in jetons:
        if not _jeton_valide(jeton):
            raise BorneIllisible(jeton[:40])
        resultat.extend(_comparateurs(jeton))
    return resultat or [(">=", (0, 0, 0, None))]


def _verifie(version, comparateur):
    op, cible = comparateur
    c = _comparer(version, cible)
    return {"=": c == 0, ">=": c >= 0, ">": c > 0, "<=": c <= 0, "<": c < 0}[op]


def satisfait(version, borne):
    """Vrai si `version` est dans `borne` (sous-ensemble de semver : exacte, ^, ~, comparateurs, x, *, « || », intervalle). Les préversions
    n'entrent que dans un ensemble dont un comparateur porte une préversion de la même version. Illisible : BorneIllisible."""
    v = lire_version(version)
    if not isinstance(borne, str):
        raise BorneIllisible(str(borne)[:40])
    parties = borne.split("||")
    if len(parties) > 1 and not all(p.strip() for p in parties):
        raise BorneIllisible(borne[:40])   # « a || » : un ensemble vide dans une alternative est illisible
    ensembles = [_ensemble(e) for e in parties]
    for comparateurs in ensembles:
        if not all(_verifie(v, c) for c in comparateurs):
            continue
        if v[3] is not None and not any(c[1][3] is not None and c[1][:3] == v[:3] for c in comparateurs):
            continue
        return True
    return False


# --- Les verrous ------------------------------------------------------------------------------------------------------------------------

def _propre(texte):
    return npm_ci_conditions._propre(texte)[:80]


def _majeure(version):
    """La clé de majeure d'une version lue : (majeure,), ou (0, mineure) quand la majeure est 0 (^0.2.3 exclut 0.3.0)."""
    return (version[0],) if version[0] else (0, version[1])


def _texte_majeure(cle):
    return ".".join(str(n) for n in cle)


def _nom_du_chemin(chemin):
    """Le nom du paquet installé à un chemin du verrou (après le dernier « node_modules/ »)."""
    return chemin.rsplit("node_modules/", 1)[-1]


def _est_installe(chemin):
    return chemin.startswith("node_modules/") or "/node_modules/" in chemin


def _entrees_directes(paquets):
    """{(clé de l'entrée, section, nom) : borne} des dépendances directes : le paquet racine (clé « ») et chaque espace de travail (entrée dont
    la clé n'est pas sous un node_modules et qui n'est pas un lien)."""
    directes = {}
    for cle, entree in paquets.items():
        if not isinstance(entree, dict) or entree.get("link") or "node_modules/" in cle or cle.startswith("node_modules"):
            continue
        for section in SECTIONS:
            bornes = entree.get(section, {})
            if not isinstance(bornes, dict):
                raise BorneIllisible(cle)
            for nom, borne in bornes.items():
                directes[(cle, section, nom)] = borne
    return directes


def _installee(paquets, cle, nom):
    """L'entrée installée d'une dépendance directe : d'abord sous l'espace de travail qui la déclare, puis à la racine."""
    chemins = ([f"{cle}/node_modules/{nom}"] if cle else []) + [f"node_modules/{nom}"]
    for chemin in chemins:
        if chemin in paquets:
            return paquets[chemin]
    return None


def _refus_des_majeures(paquets, origine):
    """Refus de version illisible et de version majeure nouvelle : par chemin (même chemin, autre majeure), puis par nom de paquet (une majeure
    absente d'origin/main pour un nom qu'elle connaît, même à un autre chemin). Un nom inconnu d'origin/main est un transitif nouveau : permis."""
    refus, majeures = [], []
    for chemin in sorted(set(paquets) & set(origine)):
        nouveau, ancien = paquets[chemin], origine[chemin]
        if not chemin or not isinstance(nouveau, dict) or not isinstance(ancien, dict) or nouveau.get("link") or ancien.get("link"):
            continue
        if nouveau.get("version") == ancien.get("version"):
            continue
        try:
            a, n = lire_version(ancien.get("version")), lire_version(nouveau.get("version"))
        except BorneIllisible:
            refus.append(("version-illisible", _propre(chemin)))
            continue
        if _majeure(a) != _majeure(n):
            majeures.append(f"{_propre(chemin)} ({_texte_majeure(_majeure(a))} vers {_texte_majeure(_majeure(n))})")
    connues = {}   # nom -> majeures présentes dans origin/main
    for chemin, entree in origine.items():
        if chemin and _est_installe(chemin) and isinstance(entree, dict) and not entree.get("link"):
            try:
                connues.setdefault(_nom_du_chemin(chemin), set()).add(_majeure(lire_version(entree.get("version"))))
            except BorneIllisible:
                continue
    for chemin in sorted(set(paquets) - set(origine)):
        entree = paquets[chemin]
        if not chemin or not _est_installe(chemin) or not isinstance(entree, dict) or entree.get("link"):
            continue
        nom = _nom_du_chemin(chemin)
        if nom not in connues:
            continue
        try:
            cle = _majeure(lire_version(entree.get("version")))
        except BorneIllisible:
            refus.append(("version-illisible", _propre(chemin)))
            continue
        if cle not in connues[nom]:
            majeures.append(f"{_propre(chemin)} (majeure {_texte_majeure(cle)} nouvelle)")
    return refus + [("majeure", m) for m in majeures[:MAX_NOMS]]


def archive_attendue(nom, version):
    """L'URL exacte de l'archive d'un paquet du registre : https://registry.npmjs.org/<nom>/-/<nom sans portée>-<version>.tgz (pour @a/b :
    @a/b/-/b-<version>.tgz), ou None quand `nom` n'est pas un nom de paquet (point, pourcentage, barre en trop, espace)."""
    if not isinstance(nom, str) or not _NOM.match(nom):
        return None
    return f"{REGISTRE}{nom}/-/{nom.rsplit('/', 1)[-1]}-{version}.tgz"


def _refus_des_sources(paquets, origine):
    """Refus des entrées nouvelles ou modifiées : clé nouvelle hors de node_modules, version illisible, source hors du registre npm ou intégrité
    absente, archive autre que celle du paquet et de la version annoncés (`resolved` exigé à l'URL exacte, nom lu de `name` sinon de la clé), alias
    (`name` différent de la clé), contenu changé à version égale (source ou intégrité), lien d'espace de travail nouveau ou dont la cible change.
    Une entrée identique à celle d'origin/main n'est pas relue : origin/main est la référence."""
    cles, versions, sources, archives, contenus, alias, liens = [], [], [], [], [], [], []
    for chemin in sorted(paquets):
        entree = paquets[chemin]
        if not chemin:
            continue
        ancien = origine.get(chemin)
        if chemin not in origine and (not isinstance(entree, dict) or not (entree.get("link") or _est_installe(chemin))):
            cles.append(chemin)   # fermé par défaut : une clé nouvelle hors de node_modules n'est ni un lien ni un paquet installé
            continue
        if not isinstance(entree, dict):
            if isinstance(ancien, dict):
                cles.append(chemin)   # une clé d'origin/main dont la valeur n'est plus un objet : fermé par défaut
            continue
        if entree.get("link"):
            if not (isinstance(ancien, dict) and ancien.get("link") and ancien.get("resolved") == entree.get("resolved")):
                liens.append(chemin)
            continue
        if not _est_installe(chemin) or entree == ancien:   # l'entrée d'un espace de travail n'a ni source ni tarball
            continue
        resolue, integrite = entree.get("resolved"), entree.get("integrity")
        registre = isinstance(resolue, str) and resolue.startswith(REGISTRE) and isinstance(integrite, str) and integrite
        if not registre:
            sources.append(chemin)
        if "name" in entree and entree["name"] != _nom_du_chemin(chemin):
            alias.append(chemin)
        try:
            lire_version(entree.get("version"))
        except BorneIllisible:
            versions.append(chemin)   # la version entre dans l'URL attendue : illisible, elle refuse (aussi pour un transitif nouveau)
        else:
            nom = entree["name"] if "name" in entree else _nom_du_chemin(chemin)
            if registre and resolue != archive_attendue(nom, entree["version"]):
                archives.append(chemin)
        if isinstance(ancien, dict) and ancien.get("version") == entree.get("version") and (
                resolue != ancien.get("resolved") or integrite != ancien.get("integrity")):
            contenus.append(chemin)
    refus = []
    for code, liste in (("cle", cles), ("version-illisible", versions), ("source", sources), ("archive", archives), ("contenu", contenus),
                        ("alias", alias), ("lien", liens)):
        refus += [(code, _propre(c)) for c in liste[:MAX_NOMS]]
    return refus


def refus_du_verrou(paquets, origine):
    """Refus (code, détail) d'un verrou modifié, dans l'ordre : dépendances directes, bornes, versions majeures, sources. `paquets` et `origine`
    sont les tables « packages » du verrou modifié et de celui d'origin/main. [] : dans les bornes déjà déclarées, du registre."""
    refus = []
    try:
        actuelles, anciennes = _entrees_directes(paquets), _entrees_directes(origine)
    except BorneIllisible as erreur:
        return [("verrou-illisible", _propre(str(erreur)))]
    noms = sorted({cle[2] for cle in set(actuelles) ^ set(anciennes)} | {cle[2] for cle in actuelles if cle in anciennes and actuelles[cle] != anciennes[cle]})
    refus += [("dependance", _propre(n)) for n in noms[:MAX_NOMS]]
    if noms:
        return refus   # les bornes de l'origine sont la référence : elles ne sont lues que quand elles n'ont pas changé
    for (cle, section, nom), borne in sorted(actuelles.items()):
        entree = _installee(paquets, cle, nom)
        if entree is None:
            if section != "optionalDependencies":
                refus.append(("absent", _propre(nom)))
            continue
        if not isinstance(entree, dict) or entree.get("link"):
            continue   # lien d'espace de travail : pas de version
        try:
            lire_version(entree.get("version"))
        except BorneIllisible:
            refus.append(("version-illisible", _propre(nom)))
            continue
        try:
            if not satisfait(entree.get("version"), borne):
                refus.append(("borne", _propre(nom)))
        except BorneIllisible:
            refus.append(("borne-illisible", _propre(nom)))
    for r in _refus_des_majeures(paquets, origine) + _refus_des_sources(paquets, origine):
        if r not in refus:   # une version illisible vue des deux côtés n'est écrite qu'une fois
            refus.append(r)
    return refus


def _table_packages(texte, chemin):
    """La table « packages » d'un verrou lu en texte, ou (None, refus)."""
    try:
        contenu = json.loads(texte)
    except (ValueError, TypeError):
        return None, ("verrou-illisible", _propre(chemin))
    paquets = contenu.get("packages") if isinstance(contenu, dict) else None
    if not isinstance(paquets, dict):
        return None, ("verrou-illisible", _propre(chemin))
    return paquets, None


def _refus_des_bornes(dossier, chemins):
    """Refus des bornes et des sources pour chaque verrou différent (chemins relatifs à la racine du worktree), lus sur le disque et dans
    origin/main."""
    top = os.path.dirname(os.path.realpath(str(dossier)))
    git = npm_ci_conditions._Git(os.path.realpath(str(dossier)), time.monotonic() + npm_ci_conditions.DELAI_TOTAL)
    refus = []
    for chemin in chemins:
        try:
            with open(os.path.join(top, chemin), "rb") as f:
                actuel = f.read().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            refus.append(("verrou-illisible", _propre(chemin)))
            continue
        code, brut, _ = git.lire("cat-file", "blob", f"refs/remotes/origin/main:{chemin}")
        if code != 0:
            refus.append(("verrou-illisible", _propre(chemin)))   # verrou nouveau, absent d'origin/main : rien à comparer
            continue
        paquets, erreur = _table_packages(actuel, chemin)
        origine, erreur_origine = _table_packages(brut.decode("utf-8", "replace"), chemin)
        if erreur or erreur_origine:
            refus.append(erreur or erreur_origine)
            continue
        refus += refus_du_verrou(paquets, origine)
    return refus


# --- L'audit ----------------------------------------------------------------------------------------------------------------------------

def verdict_audit(code, sortie):
    """Refus (code, détail) de la sortie de `npm audit --json --package-lock-only`, ou None. Seuls les décomptes élevés sont repris."""
    if code not in (0, 1):   # npm audit rend 1 quand il trouve des vulnérabilités ; tout autre code est une panne
        return ("audit-illisible", "")
    try:
        contenu = json.loads(sortie)
    except (ValueError, TypeError):
        return ("audit-illisible", "")
    if not isinstance(contenu, dict) or "error" in contenu:
        return ("audit-illisible", "")
    metadonnees = contenu.get("metadata")
    decomptes = metadonnees.get("vulnerabilities") if isinstance(metadonnees, dict) else None
    if not isinstance(decomptes, dict):
        return ("audit-illisible", "")
    valeurs = [decomptes.get("high"), decomptes.get("critical")]
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in valeurs):
        return ("audit-illisible", "")
    total = sum(valeurs)
    return ("audit-haut", str(total)) if total else None


# --- La décision ------------------------------------------------------------------------------------------------------------------------

def message(refus):
    """La ligne unique d'un refus : le préfixe, les phrases jointes par « ; », la fin. Rien de la commande, du chemin absolu ni de la sortie de npm."""
    return PREFIXE + "; ".join(PHRASES[code].format(d=detail) for code, detail in refus) + FIN


def _message_de_lieu(autres):
    """Refus des conditions de lieu et d'état : les phrases du module des conditions, telles quelles."""
    return PREFIXE + "; ".join(phrase for _, phrase in autres) + FIN


def _controles(dossier, worktrees, apres_resolution=False):
    """(ligne de refus ou None, chemins des verrous différents) : les conditions de lieu et d'état, puis les bornes et les sources. Après une
    résolution, le verrou réécrit est une modification non commitée attendue : cette seule condition est tolérée."""
    echecs = npm_ci_conditions.verifier(dossier, worktrees)
    verrous = [chemin for code, chemin in echecs if code == "verrou"]
    autres = [(code, npm_ci_conditions.phrase(code, chemin)) for code, chemin in echecs
              if code != "verrou" and not (apres_resolution and code == "non-commite")]
    if autres:
        return _message_de_lieu(autres), verrous
    refus = _refus_des_bornes(dossier, verrous)
    return (message(refus) if refus else None), verrous


def installer(dossier, worktrees=None, executeur=None, env=None, resoudre=False):
    """(code, ligne) : 0 et la ligne OK quand le verrou est contrôlé et audité, 2 et une ligne de refus sinon. `executeur(arguments, dossier,
    délai)` rend (code de npm, sortie) ; sans lui, npm est lancé par sous-processus. `env` remplace l'environnement lu (tests)."""
    etape = "lecture"
    try:
        environnement = os.environ if env is None else env
        if any(nom.lower().startswith("npm_config_") or nom == "NODE_OPTIONS" for nom in environnement):
            return 2, message([("environnement", "")])
        ligne, _ = _controles(dossier, worktrees)
        if ligne:
            return 2, ligne
        executeur = executeur or _executer
        if resoudre:
            etape = "résolution"
            code, _ = executeur(list(RESOLUTION), str(dossier), DELAI_RESOLUTION)
            if code != 0:
                return 2, message([("resolution", str(code))])
            etape = "lecture"
            ligne, _ = _controles(dossier, worktrees, apres_resolution=True)   # le verrou écrit par npm est contrôlé comme les autres
            if ligne:
                return 2, ligne
        etape = "audit"
        code, sortie = executeur(list(AUDIT), str(dossier), DELAI_AUDIT)
        refus = verdict_audit(code, sortie)
    except Exception:   # tout le reste, délai compris : refusé, sans trace ; l'audit qui échoue est un audit illisible
        return 2, message([("audit-illisible", "")] if etape == "audit" else [("impossible", "")])
    return (2, message([refus])) if refus else (0, OK)


def _executer(arguments, dossier, delai):
    r = subprocess.run(arguments, cwd=dossier, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=delai, check=False)
    return r.returncode, r.stdout


# --- Le lieu de lancement ---------------------------------------------------------------------------------------------------------------

def refus_de_copie(script, espace):
    """Vrai (refusé) sauf si le chemin résolu du script est celui de `tools/` sous l'espace de travail : la copie d'un worktree, que la branche
    écrit, ou celle du dossier d'exécution ne décide pas."""
    if not espace or not script:
        return True
    return os.path.realpath(str(script)) != os.path.join(os.path.realpath(str(espace)), "tools", NOM_DU_SCRIPT)


def decision_de_copie(script, espace):
    """(2, ligne de refus) quand le script n'est pas la copie de l'espace de travail, sinon None."""
    return (2, message([("copie", "")])) if refus_de_copie(script, espace) else None


def _espace_de_travail():
    """L'espace de travail du dépôt qui porte ce script (parent du dossier Git commun), sans lire PMZILLA_LAB_WORKSPACE ; None si illisible."""
    try:
        import lab_paths
        return str(lab_paths.content_root(env={}))
    except Exception:
        return None


def main(argv, worktrees=None, executeur=None, env=None, script=None, espace=None):
    resoudre = len(argv) == 3 and argv[1] == "--resoudre"
    if not (len(argv) == 2 or resoudre) or argv[0] != "installer" or not argv[-1] or argv[-1] == "--resoudre":
        print(USAGE, file=sys.stderr)
        return 2
    refus = decision_de_copie(script or os.path.abspath(__file__), espace if espace is not None else _espace_de_travail())
    if refus:
        print(refus[1], file=sys.stderr)
        return refus[0]
    code, ligne = installer(argv[-1], worktrees=worktrees, executeur=executeur, env=env, resoudre=resoudre)
    print(ligne, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
