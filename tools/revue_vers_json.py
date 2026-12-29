#!/usr/bin/env python3
"""PMZilla Lab : convertisseur déterministe d'une revue d'Argus vers le JSON que lit l'enveloppe de poussée (change review-json-converter, design D1 à D4).

    python3 -I tools/revue_vers_json.py <revue> <arbre> --sortie FICHIER [--repo DOSSIER]
    python3 -I tools/revue_vers_json.py <revue> <arbre> --role-lecture <nom> --migration <fichier> --relations <a,b> --sortie FICHIER [--repo DOSSIER]

Mode rôle de lecture (change migrer-enveloppe, point N5) : mêmes contrôles de la revue, seul un `passe` sans constat produit le fichier de la revue du rôle (ligne 1 `revue : forme=role-lecture ;
modele=opus ; sommet=<SHA-256 du fichier de migration> ; verdict=passe ; bloquants=0`, ligne 2 `relations : <relations triées, séparées par ", ">`) ; le dossier est créé au propriétaire seul, le fichier en 0600 ;
un refus (code 6) ne crée rien ; un nom hors modèle, une migration absente ou des relations hors modèle : code 2.

Exemple :

    python3 -I tools/revue_vers_json.py brouillons/revue-argus.md 0123456789abcdef0123456789abcdef01234567 --sortie /tmp/verdict.json

<arbre> : l'arbre du sommet poussé, 40 hexadécimaux minuscules. Contrôles dans l'ordre (le premier échec est le refus) : fichier ordinaire, ni lien ni plus de 65 536 octets ;
en-tête de la ligne 1 (lue par `revues_entetes.lire_entete`) ; forme `complete` et modèle `opus` ; sommet de 40 hexadécimaux dont l'arbre, calculé par git dans `--repo`
(dossier courant par défaut), est l'arbre demandé ; lignes `constat : <nature> ; <chemin> ; <raison>` ; verdict. Un `passe` sans constat donne `vert` ; un `a-corriger` dont le
nombre de lignes de constat égale le nombre de bloquants donne `rouge` ; tout le reste est un refus, jamais un vert par défaut. Aucun modèle, aucun réseau, aucune base.

Sortie : sur succès seulement, `--sortie` reçoit atomiquement les quatre clés `format`, `arbre`, `verdict`, `constats`.

Codes :
0 vert écrit.
1 rouge écrit.
2 erreur d'usage (arguments, arbre qui n'est pas 40 hexadécimaux minuscules).
6 refus (aucun fichier créé ni changé) ; causes : fichier, en-tête, forme, modele, sommet, arbre, constats, verdict, interne (exception inattendue).

Bibliothèque standard seulement. Remplace : l'écriture à la main du JSON de la revue. Retrait : avec le juge.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

# Sous `python3 -I`, le dossier du script n'est pas dans sys.path : le dossier de ce fichier, liens suivis, passe en tête avant l'import des modules voisins.
# Remplace : rien. Retrait : permanent.
_DOSSIER = os.path.dirname(os.path.realpath(__file__))
if sys.path[:1] != [_DOSSIER]:
    sys.path.insert(0, _DOSSIER)

from revues_entetes import lire_entete  # noqa: E402

FORMAT = 1
NATURES = ("bug", "faille", "code-mort", "garde-affaiblie")
TAILLE_MAX = 65536
PREFIXE = "revue vers json : "
HEX40 = re.compile(r"[0-9a-f]{40}")
NOM_ROLE = re.compile(r"[a-z_][a-z0-9_]{0,62}")
RELATION = re.compile(r"[A-Za-z0-9_.]+")


class Refus(Exception):
    def __init__(self, cause):
        super().__init__(cause)
        self.cause = cause


class _Analyseur(argparse.ArgumentParser):
    def error(self, message):
        raise SystemExit(2)


def _lire(chemin):
    """Le texte de la revue ; refus `fichier` pour un lien, un non-ordinaire, un gros ou un illisible."""
    try:
        if os.path.islink(chemin) or not os.path.isfile(chemin) or os.stat(chemin).st_size > TAILLE_MAX:
            raise Refus("fichier")
        with open(chemin, "rb") as flux:
            brut = flux.read(TAILLE_MAX + 1)
        if len(brut) > TAILLE_MAX:
            raise Refus("fichier")
        return brut.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise Refus("fichier")


def _arbre_du_sommet(sommet, depot):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    try:
        sortie = subprocess.run(["git", "rev-parse", "--verify", "--quiet", sommet + "^{tree}"], cwd=depot, env=env, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise Refus("arbre")
    if sortie.returncode != 0:
        raise Refus("arbre")
    return sortie.stdout.strip()


def _constats(lignes):
    trouves = []
    for ligne in lignes:
        if not ligne.startswith("constat :"):
            continue
        morceaux = ligne[len("constat :"):].strip().split(" ; ", 2)
        if len(morceaux) != 3:
            raise Refus("constats")
        nature, chemin, raison = (m.strip() for m in morceaux)
        if nature not in NATURES or not chemin or not raison:
            raise Refus("constats")
        trouves.append({"nature": nature, "chemin": chemin, "raison": raison})
    return trouves


def convertir(revue, arbre, depot):
    """Rend le dictionnaire de sortie ou lève Refus(cause)."""
    texte = _lire(revue)
    lignes = texte.split("\n")
    lu = lire_entete(lignes[0].rstrip("\r").encode("utf-8"))
    if lu is None or lu[0] is None:
        raise Refus("en-tête")
    v = lu[0]
    if v["forme"] != "complete":
        raise Refus("forme")
    if v["modele"] != "opus":
        raise Refus("modele")
    if not HEX40.fullmatch(v["sommet"]):
        raise Refus("sommet")
    if _arbre_du_sommet(v["sommet"], depot) != arbre:
        raise Refus("arbre")
    constats = _constats(lignes[1:])
    try:
        bloquants = int(v["bloquants"])
    except (ValueError, TypeError):
        raise Refus("verdict")
    # Le convertisseur se suffit (revue d'Argus, tour 1) : passe exige 0 bloquant et aucun constat ; a-corriger exige au moins 1 bloquant ; tout autre verdict est un refus.
    if v["verdict"] == "passe":
        if bloquants != 0 or constats:
            raise Refus("verdict")
        verdict = "vert"
    elif v["verdict"] == "a-corriger":
        if bloquants < 1:
            raise Refus("verdict")
        if len(constats) != bloquants:
            raise Refus("constats")
        verdict = "rouge"
    else:
        raise Refus("verdict")
    return {"format": FORMAT, "arbre": arbre, "verdict": verdict, "constats": constats}


def ecrire(sortie, contenu):
    """Écriture atomique : fichier temporaire du même dossier, puis renommage (JSON pour un dictionnaire, texte tel quel pour une chaîne). Refus `fichier` si l'écriture échoue ; rien ne reste."""
    dossier = os.path.dirname(os.path.abspath(sortie))
    temporaire = None
    try:
        if not os.path.isdir(dossier):
            # le dossier des revues (<données>/revue-poussee) : créé ici, au propriétaire seul, par le seul écrivain (change test-strategy-simple-push, D8)
            os.makedirs(os.path.dirname(dossier), mode=0o700, exist_ok=True)
            os.mkdir(dossier, 0o700)
            os.chmod(dossier, 0o700)
        descripteur, temporaire = tempfile.mkstemp(prefix=".revue-vers-json-", dir=dossier)
        with os.fdopen(descripteur, "w", encoding="utf-8") as flux:
            if isinstance(contenu, str):
                flux.write(contenu)
            else:
                json.dump(contenu, flux, ensure_ascii=False, indent=2)
                flux.write("\n")
        os.replace(temporaire, sortie)
        temporaire = None
    except OSError:
        raise Refus("fichier")
    finally:
        if temporaire is not None:
            try:
                os.unlink(temporaire)
            except OSError:
                pass


def _revue_du_role(nom, migration, relations):
    """Le texte de la revue du rôle de lecture ; ValueError (usage) pour un nom, une migration ou des relations hors modèle. Le sommet est le SHA-256 du fichier de migration, calculé ici."""
    if not NOM_ROLE.fullmatch(nom or ""):
        raise ValueError("nom")
    try:
        if os.path.islink(migration) or not os.path.isfile(migration):
            raise ValueError("migration")
        with open(migration, "rb") as flux:
            empreinte = hashlib.sha256(flux.read()).hexdigest()
    except OSError:
        raise ValueError("migration")
    liste = sorted(r.strip() for r in relations.split(",") if r.strip())
    if not liste or any(not RELATION.fullmatch(r) for r in liste):
        raise ValueError("relations")
    return ("revue : forme=role-lecture ; modele=opus ; sommet=" + empreinte + " ; verdict=passe ; bloquants=0\n"
            "relations : " + ", ".join(liste) + "\n")


def main(argv):
    analyseur = _Analyseur(prog="revue_vers_json.py", add_help=False)
    analyseur.add_argument("revue")
    analyseur.add_argument("arbre")
    analyseur.add_argument("--sortie", required=True)
    analyseur.add_argument("--repo", default=".")
    analyseur.add_argument("--role-lecture")
    analyseur.add_argument("--migration")
    analyseur.add_argument("--relations")
    try:
        args = analyseur.parse_args(argv)
    except SystemExit:
        print(PREFIXE + "usage : <revue> <arbre> --sortie FICHIER [--repo DOSSIER]", file=sys.stderr)
        return 2
    if not HEX40.fullmatch(args.arbre):
        print(PREFIXE + "usage : l'arbre est 40 hexadécimaux minuscules", file=sys.stderr)
        return 2
    role = args.role_lecture is not None
    if role:
        try:
            if args.migration is None or args.relations is None:
                raise ValueError("arguments")
            texte_role = _revue_du_role(args.role_lecture, args.migration, args.relations)
            # Un seul contrat de nom (N13) : le fichier porte le nom de la migration sans .sql, celui que lit migrer.sh (<donnees>/migrer/revue-role/<migration>.md).
            nom_fichier = os.path.basename(args.migration).removesuffix(".sql") + ".md"
            if args.sortie.endswith("/"):
                # Forme dossier : le fichier y est écrit sous le nom du contrat.
                args.sortie = os.path.join(args.sortie, nom_fichier)
            elif os.path.basename(args.sortie) != nom_fichier:
                raise ValueError("sortie")
        except ValueError:
            print(PREFIXE + "usage : --role-lecture <nom> --migration <fichier> --relations <a,b> --sortie <dossier>/<migration sans .sql>.md", file=sys.stderr)
            return 2
    elif args.migration is not None or args.relations is not None:
        print(PREFIXE + "usage : --migration et --relations vont avec --role-lecture", file=sys.stderr)
        return 2
    try:
        contenu = convertir(args.revue, args.arbre, args.repo)
        if role:
            if contenu["verdict"] != "vert":
                raise Refus("verdict")
            ecrire(args.sortie, texte_role)
            print(PREFIXE + "vert (rôle de lecture)")
            return 0
        ecrire(args.sortie, contenu)
    except Refus as refus:
        print(PREFIXE + "refus : " + refus.cause, file=sys.stderr)
        return 6
    except Exception:
        # Une exception inattendue est un refus (code 6, rien d'écrit par ecrire au-delà de son nettoyage), jamais le code 1 du rouge.
        print(PREFIXE + "refus : interne", file=sys.stderr)
        return 6
    if contenu["verdict"] == "vert":
        print(PREFIXE + "vert")
        return 0
    print(PREFIXE + "rouge (" + str(len(contenu["constats"])) + " constats)")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
