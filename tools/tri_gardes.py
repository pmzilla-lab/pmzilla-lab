#!/usr/bin/env python3
"""PMZilla Lab : le tri des gardes d'une branche, module autonome de la copie figée de la fusion protégée (change test-strategy-protected-merge, design D5 ; arbitrage d'Ulysse du 10/12 : jamais finish_checks.py depuis la copie figée).

    python3 -I tri_gardes.py gardes --repo <dépôt> --base <base> --tip <sommet> [--json]

Exemple :

    python3 -I tools/tri_gardes.py gardes --repo . --base origin/main --tip 0123456789abcdef0123456789abcdef01234567 --json

Imprime la classe du changement de gardes entre la base et le sommet exact (40 hexadécimaux minuscules) : `plus-strict`, `neutre` ou `plus-permissif` ; avec --json, `{"format": 1, "classe": ..., "causes": [...]}`. Un calcul
impossible (Git en échec, JSON illisible, base inconnue) est `plus-permissif` avec sa cause : le doute n'ouvre jamais la voie. Code 0 quand le tri est lu, 2 pour un usage refusé. Lecture seule : rien n'est écrit, jamais sous .claude/.

Autonome : bibliothèque standard seulement, tous les imports en tête, aucun import de finish_checks.py ; `tools/finish_checks.py` importe ce module (une seule source, aucune copie du tri), et c'est son seul appelant restant : l'enveloppe
fusionner_protegee.sh et sa copie figée sont retirées. Remplace : le tri qui vivait dans tools/finish_checks.py (trier_branche_gardes, trier_changement_gardes). Retrait : avec tools/finish_checks.py, par le change test-strategy-old-finish-removal.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True   # lecture seule : aucun fichier .pyc

PREFIXE = "tri_gardes : "
FORMAT = 1
_HEX40 = re.compile(r"[0-9a-f]{40}")


class Impossible(Exception):
    """Un calcul impossible : le message est la raison, déjà dite en une phrase."""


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


def _regles_deny(repo, rev: str) -> set[str]:
    """L'ensemble assemblé des règles deny à une révision : les lignes de .claude/deny/<nn>-<sujet>.txt, comparées en ensemble (une règle déplacée d'un fichier à l'autre n'est pas retirée). Git en échec : calcul impossible."""
    fait = _git(repo, "ls-tree", "-r", "--name-only", rev, "--", ".claude/deny/")
    if fait.returncode != 0:
        raise Impossible("git en échec")
    regles = set()
    for nom in fait.stdout.decode("utf-8", errors="replace").splitlines():
        if re.fullmatch(r"\.claude/deny/\d{2}-[a-z0-9-]+\.txt", nom):
            texte = _afficher(repo, rev, nom)
            regles.update(ligne for ligne in (texte or "").splitlines() if ligne.strip())
    return regles


def _reglages(repo, rev: str, chemin: str) -> dict:
    texte = _afficher(repo, rev, chemin)
    if texte is None:
        return {}
    try:
        valeur = json.loads(texte)
    except ValueError:
        raise Impossible(f"{chemin} illisible")
    if not isinstance(valeur, dict):
        raise Impossible(f"{chemin} illisible")
    return valeur


# Délégation des trains, morceau 3 (R-20261207-232, -233 ; Q62, Q64) : le TRI MÉCANIQUE d'un changement de gardes en une classe. `plus-strict` (un deny ajouté, une entrée allow retirée) et `neutre` (rien ne change) peuvent
# sortir du geste de l'auteur ; `plus-permissif` (un deny retiré ou remplacé, une entrée allow ajoutée, un crochet ou un autre réglage ajouté, changé ou retiré, et tout doute) lui reste (A5, Q62). Ne remplace pas
# `causes_de_retour`, qui continue de renvoyer au train R2 ce que la route R2 garde. Remplace : rien. Retrait : sur la décision de l'auteur seule.
CLASSE_PLUS_STRICT, CLASSE_NEUTRE, CLASSE_PLUS_PERMISSIF = "plus-strict", "neutre", "plus-permissif"


def _doute_gardes(detail: str) -> dict:
    return {"classe": CLASSE_PLUS_PERMISSIF, "causes": [f"calcul impossible : {detail}"]}


FICHIER_GERE = "config/gere/50-pmzilla-bac-a-sable.json"
# Les fichiers de garde que le tri compare octet pour octet (C2 de l'audit du R2) : crochets git, garde de session, quarantaine. Toute différence est `plus-permissif` : le doute n'ouvre jamais la voie.
CHEMINS_GARDE_OPAQUES = ("tools/hooks/", "tools/garde_session.py", "tools/outils_figes/liste.txt", ".claude/quarantaine/")
# Le fichier géré du bac à sable : les ensembles qui s'ouvrent quand on ajoute (commandes exclues, dossiers écrivables) et ceux qui s'ouvrent quand on retire (refus d'écriture et de lecture).
_ENSEMBLES_GERE = (("excludedCommands", (), "ajout"), ("filesystem", ("allowWrite",), "ajout"), ("filesystem", ("denyWrite",), "retrait"), ("filesystem", ("denyRead",), "retrait"))


def _causes_gere(avant: dict, apres: dict) -> tuple[set, bool]:
    """(causes qui desserrent, resserrement vu) entre deux fichiers gérés du bac à sable (JSON déjà lus). Les ensembles se comparent dans le bon sens ; tout autre réglage changé desserre."""
    causes, strict = set(), False
    sb_avant, sb_apres = avant.get("sandbox") or {}, apres.get("sandbox") or {}
    if not isinstance(sb_avant, dict) or not isinstance(sb_apres, dict):
        return {"réglage du bac à sable changé : sandbox"}, False
    traites = set()
    for cle, sous, sens in _ENSEMBLES_GERE:
        if sous:
            fs_avant, fs_apres = sb_avant.get(cle) or {}, sb_apres.get(cle) or {}
            if not isinstance(fs_avant, dict) or not isinstance(fs_apres, dict):
                continue
            liste_avant, liste_apres, nom = fs_avant.get(sous[0]) or [], fs_apres.get(sous[0]) or [], f"{cle}.{sous[0]}"
        else:
            liste_avant, liste_apres, nom = sb_avant.get(cle) or [], sb_apres.get(cle) or [], cle
        traites.add(nom)
        if not isinstance(liste_avant, list) or not isinstance(liste_apres, list):
            causes.add(f"réglage du bac à sable changé : {nom}")
            continue
        ajoutes, retires = set(map(str, liste_apres)) - set(map(str, liste_avant)), set(map(str, liste_avant)) - set(map(str, liste_apres))
        for x in sorted(ajoutes if sens == "ajout" else retires):
            causes.add(f"bac à sable, {nom} {'ajouté' if sens == 'ajout' else 'retiré'} : {x}")
        if (retires if sens == "ajout" else ajoutes):
            strict = True
    for cle in sorted((set(sb_avant) | set(sb_apres)) - {"excludedCommands", "filesystem"}):
        if sb_avant.get(cle, _ABSENT) != sb_apres.get(cle, _ABSENT):
            causes.add(f"réglage du bac à sable changé : {cle}")
    fs_avant, fs_apres = sb_avant.get("filesystem") or {}, sb_apres.get("filesystem") or {}
    if isinstance(fs_avant, dict) and isinstance(fs_apres, dict):
        for cle in sorted((set(fs_avant) | set(fs_apres)) - {"allowWrite", "denyWrite", "denyRead"}):
            if fs_avant.get(cle, _ABSENT) != fs_apres.get(cle, _ABSENT):
                causes.add(f"réglage du bac à sable changé : filesystem.{cle}")
    elif fs_avant != fs_apres:
        causes.add("réglage du bac à sable changé : filesystem")
    for cle in sorted((set(avant) | set(apres)) - {"sandbox"}):
        if avant.get(cle, _ABSENT) != apres.get(cle, _ABSENT):
            causes.add(f"réglage du fichier géré changé : {cle}")
    return causes, strict


def trier_changement_gardes(avant, apres) -> dict:
    """Trie un changement de gardes en `{"classe": "plus-strict"|"neutre"|"plus-permissif", "causes": [...]}`. `avant` et `apres` : `{"deny": [règles], "allow": [entrées], "hooks": {événement: valeur},
    "autres": {clé: valeur}}`. Pure : aucune entrée n'est modifiée. Les règles se comparent en ensemble (une règle déplacée d'un fichier à l'autre n'est ni retirée ni ajoutée). Une entrée mal formée ou None est
    `plus-permissif` avec une cause « calcul impossible : … » (le doute n'ouvre jamais la voie) ; `causes` est trié, sans doublon, une par élément qui desserre."""
    try:
        for nom, etat in (("avant", avant), ("apres", apres)):
            if (not isinstance(etat, dict) or not isinstance(etat.get("deny"), list) or not isinstance(etat.get("allow"), list)
                    or not isinstance(etat.get("hooks"), dict) or not isinstance(etat.get("autres"), dict)
                    or not all(isinstance(r, str) for r in etat["deny"] + etat["allow"])):
                return _doute_gardes(f"état {nom} illisible")
        causes: set[str] = set()
        deny_avant, deny_apres = set(avant["deny"]), set(apres["deny"])
        allow_avant, allow_apres = set(avant["allow"]), set(apres["allow"])
        for regle in deny_avant - deny_apres:
            causes.add(f"règle deny retirée : {regle}")
        for entree in allow_apres - allow_avant:
            causes.add(f"entrée allow ajoutée : {entree}")
        for evenement in set(avant["hooks"]) | set(apres["hooks"]):
            if avant["hooks"].get(evenement, _ABSENT) != apres["hooks"].get(evenement, _ABSENT):
                causes.add(f"crochet ajouté, changé ou retiré : {evenement}")
        for cle in set(avant["autres"]) | set(apres["autres"]):
            if avant["autres"].get(cle, _ABSENT) != apres["autres"].get(cle, _ABSENT):
                causes.add(f"réglage ajouté, changé ou retiré : {cle}")
        for etat in (avant, apres):
            if not isinstance(etat.get("gere", {}), dict) or not isinstance(etat.get("opaques", {}), dict):
                return _doute_gardes("état des fichiers annexes illisible")
        causes_gere, strict_gere = _causes_gere(avant.get("gere", {}), apres.get("gere", {}))
        causes |= causes_gere
        opaques_avant, opaques_apres = avant.get("opaques", {}), apres.get("opaques", {})
        for chemin in sorted(set(opaques_avant) | set(opaques_apres)):
            if opaques_avant.get(chemin) != opaques_apres.get(chemin):
                causes.add(f"fichier de garde ajouté, changé ou retiré : {chemin}")
        if causes:
            return {"classe": CLASSE_PLUS_PERMISSIF, "causes": sorted(causes)}
        if deny_apres - deny_avant or allow_avant - allow_apres or strict_gere:
            return {"classe": CLASSE_PLUS_STRICT, "causes": []}
        return {"classe": CLASSE_NEUTRE, "causes": []}
    except Exception as e:   # le doute est plus permissif : jamais d'exception hors de la fonction
        return _doute_gardes(f"erreur inattendue ({type(e).__name__})")


_ABSENT = object()
_PIRE_CLASSE = (CLASSE_NEUTRE, CLASSE_PLUS_STRICT, CLASSE_PLUS_PERMISSIF)


def _etat_gardes(repo, rev: str) -> dict:
    """L'état des gardes à une révision, pour `trier_changement_gardes` : les règles deny de .claude/deny/<nn>-<sujet>.txt (plus celles de permissions.deny du réglage de base), permissions.allow, les crochets et
    tout autre réglage de .claude/settings.base.json (les autres clés de permissions comptent comme `permissions.<clé>`). Lecture seule. Lève Impossible quand Git ou le JSON est illisible."""
    if _commit(repo, rev) is None:
        raise Impossible("révision introuvable")
    reglages = _reglages(repo, rev, ".claude/settings.base.json")
    permissions = reglages.get("permissions") or {}
    if not isinstance(permissions, dict) or not isinstance(permissions.get("allow", []), list) or not isinstance(permissions.get("deny", []), list):
        raise Impossible("permissions illisibles")
    crochets = reglages.get("hooks") or {}
    if not isinstance(crochets, dict):
        raise Impossible("crochets illisibles")
    autres = {cle: valeur for cle, valeur in reglages.items() if cle not in ("permissions", "hooks")}
    autres.update({f"permissions.{cle}": valeur for cle, valeur in permissions.items() if cle not in ("allow", "deny")})
    opaques = {}
    fait = _git(repo, "ls-tree", "-r", rev, "--", *CHEMINS_GARDE_OPAQUES)
    if fait.returncode != 0:
        raise Impossible("git en échec")
    for ligne in fait.stdout.decode("utf-8", errors="replace").splitlines():
        meta, _tab, chemin = ligne.partition("\t")
        opaques[chemin] = meta
    return {"deny": sorted(_regles_deny(repo, rev) | set(permissions.get("deny", []))), "allow": list(permissions.get("allow", [])), "hooks": crochets, "autres": autres,
            "gere": _reglages(repo, rev, FICHIER_GERE), "opaques": opaques}


def trier_branche_gardes(repo, bases: list[str], sommet: str) -> dict:
    """Le tri d'une branche, lu dans Git : l'état des gardes de chaque base comparé à celui du sommet, la pire classe l'emporte (causes réunies, triées, sans doublon). Lecture seule, jamais d'écriture sous .claude/ ;
    Git en échec ou JSON illisible : `plus-permissif`, « calcul impossible : … »."""
    try:
        if not isinstance(bases, list) or not bases:
            return _doute_gardes("aucune base")
        fin = _etat_gardes(repo, sommet)
        classe, causes = CLASSE_NEUTRE, set()
        for base in bases:
            tri = trier_changement_gardes(_etat_gardes(repo, base), fin)
            causes.update(tri["causes"])
            if _PIRE_CLASSE.index(tri["classe"]) > _PIRE_CLASSE.index(classe):
                classe = tri["classe"]
        return {"classe": classe, "causes": sorted(causes)}
    except Impossible as e:
        return _doute_gardes(str(e))
    except Exception as e:
        return _doute_gardes(f"erreur inattendue ({type(e).__name__})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tri_gardes.py", description="Tri des gardes d'une branche, en lecture seule.")
    sous = parser.add_subparsers(dest="commande", required=True)
    p_gardes = sous.add_parser("gardes", help="tri des gardes d'une branche (plus-strict, neutre, plus-permissif) : 0 lu, 2 usage")
    p_gardes.add_argument("--repo", default=".", help="dépôt Git (défaut : le dossier courant)")
    p_gardes.add_argument("--base", required=True, help="base de la comparaison")
    p_gardes.add_argument("--tip", required=True, help="sommet exact de la branche (40 hexadécimaux minuscules)")
    p_gardes.add_argument("--json", action="store_true", help="sortie JSON, format 1")
    args = parser.parse_args(argv)   # une erreur d'usage sort avec le code 2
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


if __name__ == "__main__":
    sys.exit(main())
