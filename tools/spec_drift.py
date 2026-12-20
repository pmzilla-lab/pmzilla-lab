#!/usr/bin/env python3
"""PMZilla Lab : lecteur des blocs d'exigences d'OpenSpec et empreinte du bloc de base d'un bloc MODIFIED (bibliothèque standard seulement).

    python3 -I tools/spec_drift.py <sous-commande>

Sous-commandes : « check » (sans argument) et « stamp <change> ». check, qui n'écrit rien, rend rouge (code 1) chaque bloc MODIFIED d'un change
ouvert dont le bloc de base a dérivé depuis l'empreinte notée ou est absent de main, et chaque ligne de bases.txt orpheline ou illisible ; l'absence
de base, le texte de plus de 500 caractères d'une exigence ADDED ou MODIFIED (mesuré comme OpenSpec le mesure une fois le delta fusionné, jamais
sur les specs de base) et les exigences modifiées par plusieurs changes ne sont que des signalements (le code ne change pas) ; rouges triés par
change, capacité et nom, puis signalements, puis la ligne de fin ; code 3 si un fichier de openspec/ est illisible. stamp lit le bloc de base de chaque bloc MODIFIED du change,
imprime la différence unifiée du bloc de base au bloc du change (étiquettes main et <change>), puis écrit le seul bases.txt du change : une
ligne « <capacité>, <nom de base>, <empreinte> » séparée par des tabulations, triée, sous une ligne de commentaire ; rien n'est écrit si un bloc
est absent de main et ajouté par aucun autre change ouvert (code 1) ; un bloc absent de main mais ajouté par un autre change ouvert est ignoré :
sa ligne d'attente « <capacité>, <nom de base>, attente, <changes qui l'ajoutent> » est écrite, avec un signalement, et check la signale puis la rend
rouge (« sans base après archive ») quand un change nommé n'est plus ouvert ; sans bloc MODIFIED, un bases.txt existant est retiré. Codes : 0, 1, 2 (usage, change inconnu ou archivé),
3 (fichier de openspec/ illisible). Ne lit que les fichiers de openspec/ de l'arbre où l'outil tourne : ni réseau, ni base, ni commande Git.

Bloc : les lignes d'un titre « ### Requirement: <nom> » jusqu'à la ligne qui précède le titre suivant de niveau 2 ou 3, ou la fin du
fichier ; fins de ligne lues comme « \\n », lignes blanches finales retirées ; le nom est le texte après « ### Requirement: », rogné, et deux noms
ne se correspondent que s'ils sont égaux. Nom de base d'un bloc MODIFIED : son nom, ou, s'il est la cible (TO) d'un renommage de la section
« RENAMED Requirements » du même delta, l'ancien nom (FROM), car OpenSpec applique les renommages avant les blocs MODIFIED. Empreinte :
SHA-256 hexadécimal des octets UTF-8 du bloc de base. Remplace : rien. Retrait : permanent.

Exemple (contrôler la dérive des changes ouverts depuis la racine d'un arbre ; sans sous-commande, l'outil imprime son usage et sort avec
le code 2 ; l'outil se lance sous python3 -I) :
    python3 tools/spec_drift.py check
    python3 tools/spec_drift.py stamp mon-change
"""
from __future__ import annotations

import difflib
import hashlib
import re
import sys
from collections import namedtuple
from pathlib import Path

ENTETE = "### Requirement:"
SECTIONS = ("ADDED", "MODIFIED", "REMOVED", "RENAMED")
_TITRE_N2_N3 = re.compile(r"^#{2,3}(?!#)")
_SECTION = re.compile(r"^##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\s*$")
_RENOMMAGE = re.compile(r"^\s*-\s*(FROM|TO):\s*`?###\s*Requirement:\s*(.*?)\s*`?\s*$")


def _lignes(texte):
    return texte.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def lire_blocs(texte):
    """Liste ordonnée de (nom, texte du bloc) des blocs d'exigence du texte d'un fichier de spec."""
    blocs = []
    nom = None
    courant = []

    def clore():
        if nom is not None:
            while courant and not courant[-1].strip():
                courant.pop()
            blocs.append((nom, "\n".join(courant)))

    for ligne in _lignes(texte):
        if ligne.startswith(ENTETE):
            clore()
            nom = ligne[len(ENTETE):].strip()
            courant = [ligne]
        elif _TITRE_N2_N3.match(ligne):
            clore()
            nom = None
            courant = []
        elif nom is not None:
            courant.append(ligne)
    clore()
    return blocs


def bloc_de(blocs, nom):
    """Texte du bloc de ce nom exact dans la liste de lire_blocs, ou None."""
    for n, texte in blocs:
        if n == nom:
            return texte
    return None


def lire_delta(texte):
    """Sections d'un delta : ADDED, MODIFIED et REMOVED en listes de (nom, bloc) ; RENAMED en dictionnaire {TO: FROM}."""
    resultat = {"ADDED": [], "MODIFIED": [], "REMOVED": [], "RENAMED": {}}
    morceaux = {}
    section = None
    for ligne in _lignes(texte):
        m = _SECTION.match(ligne)
        if m:
            section = m.group(1)
            morceaux.setdefault(section, [])
        elif re.match(r"^##(?!#)", ligne):
            section = None
        elif section is not None:
            morceaux[section].append(ligne)
    for nom_section, lignes in morceaux.items():
        if nom_section == "RENAMED":
            ancien = None
            for ligne in lignes:
                m = _RENOMMAGE.match(ligne)
                if not m:
                    continue
                if m.group(1) == "FROM":
                    ancien = m.group(2)
                elif ancien is not None:
                    resultat["RENAMED"][m.group(2)] = ancien
                    ancien = None
        else:
            resultat[nom_section] = lire_blocs("\n".join(lignes))
    return resultat


def nom_de_base(nom, renommages):
    """Nom du bloc de base d'un bloc MODIFIED : l'ancien nom (FROM) si le nom est la cible d'un renommage du même delta, sinon le nom."""
    return renommages.get(nom, nom)


def bloc_de_base(racine, capacite, nom):
    """Bloc de ce nom dans openspec/specs/<capacité>/spec.md de l'arbre `racine`, ou None (fichier ou bloc absent)."""
    fichier = Path(racine) / "openspec" / "specs" / capacite / "spec.md"
    if not fichier.is_file():
        return None
    return bloc_de(lire_blocs(fichier.read_text(encoding="utf-8")), nom)


def empreinte(bloc):
    """SHA-256 hexadécimal des octets UTF-8 du bloc."""
    return hashlib.sha256(bloc.encode("utf-8")).hexdigest()


LONGUEUR_MAX = 500
_TITRE_QUELCONQUE = re.compile(r"^#{1,6}\s")
_METADONNEE = re.compile(r"^\*\*[^*]+\*\*:")
_BARRIERE = re.compile(r"^\s*(`{3,}|~{3,})(.*)")
_BARRIERE_FERMANTE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")


def _lignes_de_code(lignes):
    """Pour chaque ligne, vrai si elle fait partie d'un bloc de code clos par des barrières (barrières comprises), comme OpenSpec."""
    masque = [False] * len(lignes)
    ouverte = None
    for i, ligne in enumerate(lignes):
        if ouverte is None:
            m = _BARRIERE.match(ligne)
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                ouverte = (m.group(1)[0], len(m.group(1)))
                masque[i] = True
            continue
        masque[i] = True
        m = _BARRIERE_FERMANTE.match(ligne)
        if m and m.group(1)[0] == ouverte[0] and len(m.group(1)) >= ouverte[1]:
            ouverte = None
    return masque


def longueur(bloc):
    """Longueur du texte d'une exigence, comme `openspec validate --strict` la mesure une fois le delta fusionné (la fixture de l'oracle fait foi).

    Le texte est fait des lignes qui suivent le titre jusqu'au premier titre de niveau 1 à 6 hors bloc de code (le plus souvent « #### Scenario: »),
    rognées, jointes par « \\n », sans les lignes blanches, les lignes d'un bloc de code ni les lignes « **Clé** : » (gardées seulement si rien d'autre
    ne reste) ; un corps vide laisse le titre sans « ### ». Unités UTF-16 comme JavaScript."""
    lignes = _lignes(bloc)
    corps = lignes[1:]
    masque = _lignes_de_code(corps)
    gardees, metadonnees = [], []
    for ligne, dans_le_code in zip(corps, masque):
        if dans_le_code:
            continue
        if _TITRE_QUELCONQUE.match(ligne):
            break
        rognee = ligne.strip()
        if not rognee:
            continue
        (metadonnees if _METADONNEE.match(rognee) else gardees).append(rognee)
    texte = "\n".join(gardees or metadonnees) or lignes[0].lstrip("#").strip()
    return len(texte.encode("utf-16-le")) // 2


USAGE = "spec_drift : usage : spec_drift.py check | stamp <change>"
ENTETE_BASES = "# écrit par tools/spec_drift.py stamp ; ne pas modifier à la main"


class CalculImpossible(Exception):
    """Un fichier de openspec/ est absent ou illisible : code 3."""


def _lire(fichier):
    try:
        return fichier.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as erreur:
        raise CalculImpossible(f"{fichier.name} illisible : {type(erreur).__name__}") from erreur


def _dossier_du_change(racine, change):
    """Dossier d'un change ouvert, ou None (inconnu, archivé ou nom qui sort de openspec/changes/)."""
    changes = Path(racine) / "openspec" / "changes"
    if not changes.is_dir():
        raise CalculImpossible("openspec/changes absent")
    if change in ("", "archive") or change.startswith(".") or "/" in change or "\\" in change:
        return None
    dossier = changes / change
    return dossier if dossier.is_dir() else None


def blocs_modified(racine, change):
    """Liste triée de (capacité, nom de base, nom, bloc du change) des blocs MODIFIED du change, deltas lus par capacité."""
    resultat = []
    dossier = _dossier_du_change(racine, change)
    for fichier in sorted((dossier / "specs").glob("*/spec.md")):
        delta = lire_delta(_lire(fichier))
        for nom, bloc in delta["MODIFIED"]:
            resultat.append((fichier.parent.name, nom_de_base(nom, delta["RENAMED"]), nom, bloc))
    return sorted(resultat, key=lambda e: (e[0], e[1]))


def stamp(racine, change, sortie):
    """Sous-commande stamp : écrit (ou retire) le seul bases.txt du change nommé ; rend le code de sortie."""
    try:
        if _dossier_du_change(racine, change) is None:
            sortie(f"spec_drift : change inconnu ou archivé : {change}")
            return 2
        bases = Path(racine) / "openspec" / "changes" / change / "bases.txt"
        blocs = blocs_modified(racine, change)
        if not blocs:
            if bases.is_file():
                bases.unlink()
                sortie(f"spec_drift : aucun bloc MODIFIED : {change} : fichier de bases retiré")
            else:
                sortie(f"spec_drift : aucun bloc MODIFIED : {change}")
            return 0
        lignes = []
        attentes = []
        absents = []
        ajouts = _ajouts_des_autres(racine, change)
        nombre = 0
        for capacite, base, _, bloc in blocs:
            texte_base = bloc_de_base(racine, capacite, base)
            if texte_base is None:
                ajouteurs = ajouts.get((capacite, base), [])
                if ajouteurs:
                    lignes.append(f"{capacite}\t{base}\tattente\t{','.join(ajouteurs)}")
                    attentes.append(
                        f"spec_drift : signalement : bloc ignoré, exigence ajoutée par un change ouvert : "
                        f"{change} : {capacite} : « {base} » : {', '.join(ajouteurs)}"
                    )
                else:
                    absents.append(f"spec_drift : rien n'est écrit : {change} : {capacite} : « {base} » absente de main")
                continue
            for ligne in difflib.unified_diff(
                texte_base.split("\n"), bloc.split("\n"), fromfile="main", tofile=change, lineterm=""
            ):
                sortie(ligne)
            lignes.append(f"{capacite}\t{base}\t{empreinte(texte_base)}")
            nombre += 1
        if absents:
            for phrase in absents:
                sortie(phrase)
            return 1
        bases.write_bytes(("\n".join([ENTETE_BASES] + lignes) + "\n").encode("utf-8"))
        for phrase in attentes:
            sortie(phrase)
        sortie(f"spec_drift : base notée : {change} : {nombre} exigence(s)")
        return 0
    except (CalculImpossible, OSError, UnicodeDecodeError) as erreur:
        sortie(f"spec_drift : calcul impossible ({erreur})")
        return 3


Constat = namedtuple("Constat", "genre change capacite exigence detail rouge")

_LIGNE_DE_BASE = re.compile(r"^([^\t]+)\t([^\t]+)\t([0-9a-fA-F]{64})$")
_LIGNE_D_ATTENTE = re.compile(r"^([^\t]+)\t([^\t]+)\tattente\t([^\t]+)$")
_RANG_SIGNALEMENT = {
    "sans base": 0,
    "absente de main, ajoutée par un change ouvert": 0,
    "trop longue": 1,
    "modifiée par plusieurs changes": 2,
}


def blocs_a_mesurer(racine, change):
    """Liste triée de (capacité, nom affiché, bloc) des blocs ADDED et MODIFIED du change ; le nom d'un bloc MODIFIED renommé dans son delta dit aussi son nom de base."""
    resultat = []
    dossier = _dossier_du_change(racine, change)
    for fichier in sorted((dossier / "specs").glob("*/spec.md")):
        delta = lire_delta(_lire(fichier))
        for nom, bloc in delta["ADDED"]:
            resultat.append((fichier.parent.name, nom, bloc))
        for nom, bloc in delta["MODIFIED"]:
            base = nom_de_base(nom, delta["RENAMED"])
            affiche = nom if base == nom else f"{nom} (renommé depuis {base})"
            resultat.append((fichier.parent.name, affiche, bloc))
    return sorted(resultat, key=lambda e: (e[0], e[1]))


def blocs_ajoutes(racine, change):
    """Ensemble des (capacité, nom) des blocs ADDED du change."""
    resultat = set()
    dossier = _dossier_du_change(racine, change)
    for fichier in (dossier / "specs").glob("*/spec.md"):
        for nom, _ in lire_delta(_lire(fichier))["ADDED"]:
            resultat.add((fichier.parent.name, nom))
    return resultat


def _ajouts_des_autres(racine, change):
    """Dictionnaire {(capacité, nom): noms triés des autres changes ouverts qui l'ajoutent} (le change nommé est exclu)."""
    resultat = {}
    for autre in changes_ouverts(racine):
        if autre == change:
            continue
        for cle in blocs_ajoutes(racine, autre):
            resultat.setdefault(cle, []).append(autre)
    for noms in resultat.values():
        noms.sort()
    return resultat


def changes_ouverts(racine):
    """Noms triés des changes ouverts : les dossiers de openspec/changes/ autres que archive et les dossiers cachés."""
    changes = Path(racine) / "openspec" / "changes"
    if not changes.is_dir():
        raise CalculImpossible("openspec/changes absent")
    return sorted(d.name for d in changes.iterdir() if d.is_dir() and d.name != "archive" and not d.name.startswith("."))


def lire_bases(texte):
    """Lecture d'un bases.txt : (lignes lisibles (n, capacité, nom, valeur), numéros des lignes illisibles) ; les commentaires sont sautés.

    La valeur est l'empreinte (chaîne) d'une ligne de base, ou le tuple des noms de changes d'une ligne d'attente."""
    lignes = _lignes(texte)
    if lignes and lignes[-1] == "":
        lignes.pop()
    lisibles, illisibles = [], []
    for n, ligne in enumerate(lignes, 1):
        if ligne.startswith("#"):
            continue
        m = _LIGNE_DE_BASE.match(ligne)
        if m:
            lisibles.append((n, m.group(1), m.group(2), m.group(3)))
            continue
        m = _LIGNE_D_ATTENTE.match(ligne)
        if m:
            lisibles.append((n, m.group(1), m.group(2), tuple(x for x in m.group(3).split(",") if x)))
        else:
            illisibles.append(n)
    return lisibles, illisibles


def _cle_de_tri(constat):
    ligne = int(constat.detail) if constat.genre == "ligne de base illisible" else 0
    return (constat.change, constat.capacite, constat.exigence, ligne)


def constats(racine):
    """Constats de check sur l'arbre `racine` : liste de Constat, les rouges triés (change, capacité, nom) puis les signalements. N'écrit rien."""
    rouges, signalements = [], []
    modifiees = {}
    ouverts = changes_ouverts(racine)
    for change in ouverts:
        blocs = blocs_modified(racine, change)
        fichier = Path(racine) / "openspec" / "changes" / change / "bases.txt"
        lisibles, illisibles = lire_bases(_lire(fichier)) if fichier.is_file() else ([], [])
        notees = {}
        orphelines = []
        for _, capacite, nom, valeur in lisibles:
            if (capacite, nom) in notees:
                orphelines.append((capacite, nom))
            else:
                notees[(capacite, nom)] = valeur
        for capacite, nom, bloc in blocs_a_mesurer(racine, change):
            n = longueur(bloc)
            if n > LONGUEUR_MAX:
                signalements.append(Constat("trop longue", change, capacite, nom, str(n), False))
        presents = {(capacite, base) for capacite, base, _, _ in blocs}
        for n in illisibles:
            rouges.append(Constat("ligne de base illisible", change, "", "", str(n), True))
        for cle in notees:
            if cle not in presents:
                orphelines.append(cle)
        for capacite, nom in orphelines:
            rouges.append(Constat("ligne de base orpheline", change, capacite, nom, "", True))
        ajouts = _ajouts_des_autres(racine, change)
        for capacite, base in sorted(presents):
            modifiees.setdefault((capacite, base), []).append(change)
            texte_base = bloc_de_base(racine, capacite, base)
            valeur = notees.get((capacite, base))
            if isinstance(valeur, tuple):
                archives = [n for n in valeur if n not in ouverts]
                if archives:
                    rouges.append(Constat("sans base après archive", change, capacite, base, ", ".join(archives), True))
                    continue
            if texte_base is None:
                ajouteurs = ajouts.get((capacite, base), [])
                if ajouteurs:
                    signalements.append(
                        Constat("absente de main, ajoutée par un change ouvert", change, capacite, base, ", ".join(ajouteurs), False)
                    )
                    continue
                rouges.append(Constat("absente de main", change, capacite, base, "", True))
                if valeur is None or isinstance(valeur, tuple):
                    signalements.append(Constat("sans base", change, capacite, base, "", False))
                continue
            if valeur is None or isinstance(valeur, tuple):
                signalements.append(Constat("sans base", change, capacite, base, "", False))
            elif empreinte(texte_base) != valeur.lower():
                rouges.append(Constat("dérive", change, capacite, base, "", True))
    for (capacite, base), noms in modifiees.items():
        if len(noms) > 1:
            signalements.append(Constat("modifiée par plusieurs changes", "", capacite, base, ", ".join(sorted(noms)), False))
    rouges.sort(key=_cle_de_tri)
    signalements.sort(key=lambda c: (_RANG_SIGNALEMENT[c.genre],) + _cle_de_tri(c))
    return rouges + signalements


def phrase(constat):
    """Phrase d'un constat (design, « Exit codes, messages and labels »)."""
    c = constat
    tete = f"spec_drift : {'' if c.rouge else 'signalement : '}{c.genre} : "
    if c.genre == "ligne de base illisible":
        return f"{tete}{c.change} : ligne {c.detail}"
    if c.genre == "modifiée par plusieurs changes":
        return f"{tete}{c.capacite} : « {c.exigence} » : {c.detail}"
    if c.genre == "trop longue":
        return f"{tete}{c.change} : {c.capacite} : « {c.exigence} » : {c.detail} caractères (plus de {LONGUEUR_MAX})"
    if c.genre in ("sans base après archive", "absente de main, ajoutée par un change ouvert"):
        return f"{tete}{c.change} : {c.capacite} : « {c.exigence} » : {c.detail}"
    suite = " : l'exigence de main a changé depuis la base notée" if c.genre == "dérive" else ""
    return f"{tete}{c.change} : {c.capacite} : « {c.exigence} »{suite}"


def check(racine, sortie):
    """Sous-commande check : ne met en forme que les constats, n'écrit rien ; rend le code de sortie."""
    try:
        trouves = constats(racine)
    except (CalculImpossible, OSError, UnicodeDecodeError) as erreur:
        sortie(f"spec_drift : calcul impossible ({erreur})")
        return 3
    for constat in trouves:
        sortie(phrase(constat))
    rouges = sum(1 for c in trouves if c.rouge)
    sortie(f"spec_drift : {rouges} écart(s)" if rouges else "spec_drift : aucun écart")
    return 1 if rouges else 0


def main(argv, racine=None, sortie=print):
    """Point d'entrée ; `racine` (arbre) et `sortie` (une ligne à la fois) ne servent qu'aux tests."""
    if racine is None:
        racine = Path(__file__).resolve().parents[1]
    if argv == ["check"]:
        return check(racine, sortie)
    if len(argv) == 2 and argv[0] == "stamp":
        return stamp(racine, argv[1], sortie)
    sortie(USAGE)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
