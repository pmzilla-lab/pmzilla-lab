#!/usr/bin/env python3
"""PMZilla Lab : le registre des décisions en deux fichiers et l'archive mensuelle du dossier des décisions (change reduire-gestes-auteur-registre, design D1 ; R-20261205-42).

Le dossier des décisions du lab (hors du dépôt, sous le dossier des étapes du lab) porte registre.md (les lignes en vigueur) et registre-archive.md (les lignes remplacées, closes, levées ou
portées, mêmes identifiants, même entête de tableau). Un seul lecteur : `lignes_registre(env)`, qui lit registre.md puis registre-archive.md (absente : vide) ; `tools/finish_checks.py` lit le
registre par elle.

    python3 -I tools/registre.py ranger                      déplace vers l'archive les lignes dont le statut commence par « remplacée », « close », « levée » ou « portée » (jamais « déléguée » ni un autre statut) ; aucune ligne perdue, renumérotée ou réécrite
    python3 -I tools/registre.py prochain-id [--jour AAAAMMJJ]    imprime R-<jour>-<n>, n étant un de plus que le plus haut numéro du jour dans les deux fichiers (jour : aujourd'hui, heure de Paris)
    python3 -I tools/registre.py dernier                     imprime le chemin du fichier le plus récent de la racine du dossier des décisions (sous-dossiers et fichiers du registre exclus)
    python3 -I tools/registre.py archiver --mois AAAA-MM     déplace les fichiers et dossiers datés de ce mois clos vers archive/AAAA-MM/ de ce dossier (git mv si suivi, mv sinon),
                                                             réécrit dans la même exécution chaque chemin du dossier des décisions qui nomme un fichier déplacé (fichiers du registre, dossier des décisions,
                                                             espace de travail hors dossiers fermés, brouillons)
    python3 -I tools/registre.py verifier-liens              0 quand aucun chemin daté du dossier des décisions ne reste sans fichier, sinon 1 et la liste des chemins

La date d'un fichier ou d'un dossier est la première date AAAA-MM-JJ de son nom ; un nom sans date, le mois courant, les deux fichiers du registre et archive/ restent à la racine. Le mois courant
et un mois futur sont refusés (code 2). Une cible qui existe déjà : code 1, rien n'est déplacé. Un texte du registre n'est jamais imprimé : des comptes et des chemins seulement. Aucun nom de personne
n'est ajouté. Aucune base, aucun réseau, aucun Jira ; les dossiers de contenu fermés (Flux-Lab, bibliothèques, veille, contexte) ne sont jamais parcourus.

Codes de sortie : 0 fait ; 1 refus de contenu (liens non résolus, cible existante, aucun fichier pour « dernier ») ; 2 usage ; 3 déplacement ou écriture impossible ; 4 registre absent ou illisible ;
78 chemins du lab introuvables.

Remplace : la lecture du registre entier, le rangement et le calcul de l'identifiant suivant à la main par la session. Retrait : si le registre revient à un seul fichier, par décision de l'auteur.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_paths  # noqa: E402

PREFIXE = "registre : "
REGISTRE = "registre.md"
ARCHIVE = "registre-archive.md"
ENTETE_PAR_DEFAUT = "| id | date | règle | source | statut |\n|---|---|---|---|---|\n"
STATUTS_RANGEABLES = ("remplacée", "close", "levée", "portée")   # R-20261206-75 : seuls ces débuts de statut partent à l'archive
DOSSIERS_FERMES = {".git", "node_modules", ".venv", "__pycache__", "Flux-Lab", "Watch-Lab", "Watch-Excluded", "contexte", "Bibliotheque-Lab", "Bibliotheque-MD", "Bibliotheque-Images"}
SUFFIXES_TEXTE = {".md", ".txt", ".yaml", ".yml", ".json", ".tsv", ".sh", ".py", ".toml", ".log", ".csv", ".ts", ".tsx", ".js", ".mjs"}
TAILLE_MAX = 5_000_000
_DATE = re.compile(r"(?<!\d)(\d{4}-\d{2})-\d{2}(?!\d)")
_MOIS = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_JOUR = re.compile(r"^\d{8}$")
_ED = "etapes" + "/decisions/"   # en deux morceaux : un fichier publié ne nomme pas le dossier privé
_LIEN = re.compile(re.escape(_ED) + r"(20\d{2}-\d{2}[^\s`'\"()\[\]|,;]*)")


class Echec(Exception):
    def __init__(self, code: int, phrase: str):
        super().__init__(phrase)
        self.code = code
        self.phrase = phrase


def decisions_dir(env=None) -> Path:
    return lab_paths.lab_folder(lab_paths.content_root(env)).joinpath("etapes", "decisions")


def lignes_du_texte(texte: str) -> list[list[str]]:
    """Les lignes `| R-…` d'un texte, une liste de cellules (blancs retirés) chacune."""
    lignes = []
    for ligne in texte.splitlines():
        if not ligne.startswith("| R-"):
            continue
        interieur = ligne.strip()
        interieur = interieur[1:-1] if interieur.endswith("|") else interieur[1:]
        lignes.append([cellule.strip() for cellule in interieur.split("|")])
    return lignes


def lignes_registre(env=None) -> list[list[str]]:
    """Les lignes du registre des décisions : registre.md puis registre-archive.md (absente : vide). Un registre.md absent ou illisible lève OSError ou UnicodeError ; jamais une lecture d'un seul fichier."""
    dossier = decisions_dir(env)
    lignes = lignes_du_texte((dossier / REGISTRE).read_text(encoding="utf-8"))
    try:
        archive = (dossier / ARCHIVE).read_text(encoding="utf-8")
    except FileNotFoundError:
        archive = ""
    return lignes + lignes_du_texte(archive)


def _ecrire(chemin: Path, texte: str) -> None:
    """Écriture atomique : un fichier temporaire frère, renommé en entier ; le mode du fichier remplacé est gardé."""
    fd, nom = tempfile.mkstemp(dir=str(chemin.parent), prefix=".registre-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(texte)
        if chemin.exists():
            shutil.copymode(str(chemin), nom)
        os.replace(nom, str(chemin))
    except BaseException:
        try:
            os.unlink(nom)
        except OSError:
            pass
        raise


def _lire_registre(dossier: Path) -> str:
    try:
        return (dossier / REGISTRE).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise Echec(4, "registre des décisions absent ou illisible")


def _entete_de_tableau(texte: str) -> str:
    lignes = texte.splitlines(keepends=True)
    premiere = next((i for i, l in enumerate(lignes) if l.startswith("| R-")), None)
    if premiere is None:
        return ENTETE_PAR_DEFAUT
    debut = premiere
    while debut > 0 and lignes[debut - 1].startswith("|"):
        debut -= 1
    entete = "".join(lignes[debut:premiere])
    return entete if entete else ENTETE_PAR_DEFAUT


def _a_ranger(cellules: list[str]) -> bool:
    """Vrai seulement quand le statut commence par un des quatre débuts de STATUTS_RANGEABLES ; le doute garde la ligne au registre."""
    if len(cellules) < 5:
        return False
    return " | ".join(cellules[4:]).casefold().startswith(STATUTS_RANGEABLES)


def ranger(env=None) -> int:
    dossier = decisions_dir(env)
    texte = _lire_registre(dossier)
    gardees, deplacees = [], []
    for ligne in texte.splitlines(keepends=True):
        if ligne.startswith("| R-") and _a_ranger(lignes_du_texte(ligne)[0]):
            deplacees.append(ligne if ligne.endswith("\n") else ligne + "\n")
        else:
            gardees.append(ligne)
    if not deplacees:
        print(PREFIXE + "aucune ligne à ranger")
        return 0
    try:
        archive = (dossier / ARCHIVE).read_text(encoding="utf-8")
    except FileNotFoundError:
        archive = "# Registre des décisions, archive\n\n" + _entete_de_tableau(texte)
    except (OSError, UnicodeError):
        raise Echec(4, "archive du registre illisible")
    if not archive.endswith("\n"):
        archive += "\n"
    try:
        _ecrire(dossier / ARCHIVE, archive + "".join(deplacees))   # l'archive d'abord : une interruption ne perd aucune ligne
        _ecrire(dossier / REGISTRE, "".join(gardees))
    except OSError:
        raise Echec(3, "écriture impossible")
    print(PREFIXE + f"{len(deplacees)} ligne(s) rangée(s) dans {ARCHIVE}")
    return 0


def _paris_aujourdhui() -> datetime.date:
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("Europe/Paris")).date()
    except Exception:
        return datetime.date.today()


def prochain_id(env=None, jour: str | None = None) -> str:
    if jour is None:
        jour = _paris_aujourdhui().strftime("%Y%m%d")
    dossier = decisions_dir(env)
    _lire_registre(dossier)   # registre.md absent : code 4
    motif = re.compile(rf"^R-{jour}-(\d+)$")
    plus_haut = 0
    for cellules in lignes_registre(env):
        m = motif.match(cellules[0])
        if m:
            plus_haut = max(plus_haut, int(m.group(1)))
    return f"R-{jour}-{plus_haut + 1}"


def dernier(env=None) -> int:
    dossier = decisions_dir(env)
    candidats = []
    try:
        for entree in dossier.iterdir():
            if entree.name in (REGISTRE, ARCHIVE) or entree.name.startswith(".") or entree.is_symlink() or not entree.is_file():
                continue
            candidats.append((entree.stat().st_mtime_ns, entree.name))
    except OSError:
        raise Echec(4, "dossier des décisions illisible")
    if not candidats:
        print(PREFIXE + "aucun fichier à la racine des décisions", file=sys.stderr)
        return 1
    print(dossier / max(candidats)[1])
    return 0


def _fichiers_de_texte(racines: list[Path]):
    """Les fichiers de texte sous les racines données, sans suivre un lien symbolique ni entrer dans un dossier fermé, chacun une fois."""
    vus = set()
    for racine in racines:
        if not racine.is_dir():
            continue
        for courant, noms, fichiers in os.walk(racine, followlinks=False):
            noms[:] = sorted(n for n in noms if n not in DOSSIERS_FERMES and not os.path.islink(os.path.join(courant, n)))
            for nom in sorted(fichiers):
                chemin = Path(courant) / nom
                if chemin.suffix not in SUFFIXES_TEXTE or chemin.is_symlink() or chemin in vus:
                    continue
                try:
                    if chemin.stat().st_size > TAILLE_MAX:
                        continue
                except OSError:
                    continue
                vus.add(chemin)
                yield chemin


def _racines_de_liens(env, dossier: Path) -> list[Path]:
    contenu = lab_paths.content_root(env)
    return [dossier, contenu.parent / "brouillons", contenu]


def _suivi_par_git(dossier: Path, nom: str) -> bool:
    try:
        r = subprocess.run(["git", "-C", str(dossier), "ls-files", "--", nom], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and bool(r.stdout.strip())


def archiver(env, mois: str) -> int:
    if not _MOIS.match(mois) or mois >= _paris_aujourdhui().strftime("%Y-%m"):
        print(PREFIXE + "usage : archiver --mois AAAA-MM, un mois clos (jamais le mois courant ni un mois futur)", file=sys.stderr)
        return 2
    dossier = decisions_dir(env)
    try:
        entrees = sorted(p.name for p in dossier.iterdir())
    except OSError:
        raise Echec(4, "dossier des décisions illisible")
    a_deplacer = []
    for nom in entrees:
        if nom in (REGISTRE, ARCHIVE, "archive"):
            continue
        m = _DATE.search(nom)
        if m and m.group(1) == mois:
            a_deplacer.append(nom)
    cible = dossier / "archive" / mois
    existantes = [n for n in a_deplacer if (cible / n).exists()]
    if existantes:
        print(PREFIXE + "cible déjà présente, rien n'est déplacé : " + ", ".join(existantes), file=sys.stderr)
        return 1
    if not a_deplacer:
        print(PREFIXE + f"aucun fichier daté de {mois} à la racine")
        return 0
    try:
        cible.mkdir(parents=True, exist_ok=True)
        for nom in a_deplacer:
            if _suivi_par_git(dossier, nom):
                r = subprocess.run(["git", "-C", str(dossier), "mv", "--", nom, str(cible / nom)], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
                if r.returncode != 0:
                    raise Echec(3, f"git mv impossible pour {nom}")
            else:
                shutil.move(str(dossier / nom), str(cible / nom))
    except (OSError, subprocess.SubprocessError):
        raise Echec(3, "déplacement impossible")
    # chemins réécrits dans la même exécution : les noms les plus longs d'abord, jamais deux fois le même chemin
    noms = sorted(a_deplacer, key=len, reverse=True)
    motif = re.compile(re.escape(_ED) + "(" + "|".join(re.escape(n) for n in noms) + r")(?![\w-])")
    remplacement = f"{_ED}archive/{mois}/" + r"\1"
    reecrits = 0
    for chemin in _fichiers_de_texte(_racines_de_liens(env, dossier)):
        try:
            texte = chemin.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        nouveau = motif.sub(remplacement, texte)
        if nouveau != texte:
            try:
                _ecrire(chemin, nouveau)
            except OSError:
                raise Echec(3, "écriture impossible")
            reecrits += 1
    print(PREFIXE + f"{len(a_deplacer)} élément(s) déplacé(s) vers archive/{mois}, {reecrits} fichier(s) de liens réécrit(s)")
    return 0


def verifier_liens(env) -> int:
    dossier = decisions_dir(env)
    manquants = set()
    for chemin in _fichiers_de_texte(_racines_de_liens(env, dossier)):
        try:
            texte = chemin.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        for m in _LIEN.finditer(texte):
            jeton = m.group(1).split("#")[0].rstrip(".:")
            if not jeton or any(c in jeton for c in "*{}<>…") or ".." in jeton.split("/"):
                continue
            if not (dossier / jeton).exists():
                manquants.add(_ED + jeton)
    for lien in sorted(manquants):
        print(lien)
    if manquants:
        print(PREFIXE + f"{len(manquants)} chemin(s) sans fichier", file=sys.stderr)
        return 1
    return 0


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="registre.py", description="registre des décisions en deux fichiers et archive mensuelle")
    sous = p.add_subparsers(dest="commande", required=True)
    sous.add_parser("ranger")
    s = sous.add_parser("prochain-id")
    s.add_argument("--jour")
    sous.add_parser("dernier")
    s = sous.add_parser("archiver")
    s.add_argument("--mois", required=True)
    sous.add_parser("verifier-liens")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)   # une erreur d'usage sort avec le code 2
    env = os.environ
    try:
        if args.commande == "ranger":
            return ranger(env)
        if args.commande == "prochain-id":
            if args.jour is not None:
                try:
                    if not _JOUR.match(args.jour):
                        raise ValueError
                    datetime.datetime.strptime(args.jour, "%Y%m%d")
                except ValueError:
                    print(PREFIXE + "usage : --jour AAAAMMJJ", file=sys.stderr)
                    return 2
            print(prochain_id(env, args.jour))
            return 0
        if args.commande == "dernier":
            return dernier(env)
        if args.commande == "archiver":
            return archiver(env, args.mois)
        return verifier_liens(env)
    except lab_paths.LabPathsError as e:
        print(PREFIXE + str(e), file=sys.stderr)
        return lab_paths.EXIT_CONFIG
    except Echec as e:
        print(PREFIXE + e.phrase, file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
