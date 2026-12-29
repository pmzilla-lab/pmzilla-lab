# /// script
# requires-python = ">=3.11"
# dependencies = ["psycopg[binary]", "pyyaml"]
# ///
"""
PMZilla Lab : amorçage du premier administrateur de Mothra (décision L9, comptes locaux).

    uv run tools/mothra_accounts.py bootstrap-admin <identifiant> [--role <rôle>]… [--language fr|en]
    uv run tools/mothra_accounts.py bootstrap-admin admin-a --role author

Écrit, en une transaction sous le rôle de stockage de Mothra, l'utilisateur et sa ligne `admin`, plus les rôles donnés par `--role`.
C'est la seule sous-commande : l'administrateur crée ensuite les comptes des Agile Leads par l'écran des comptes, jamais par cet outil.
Limite : contrairement à l'écran des comptes, cet outil ne vérifie pas qu'aucune fiche ni contestation ne cite déjà l'identifiant ; sur une base qui
porte des fiches, choisis un identifiant jamais utilisé (un compte supprimé laisse le sien dans ses fiches, et le recréer lui rendrait leurs droits).

Refus, tous avant la moindre connexion sauf ceux de la base, sans jamais écrire l'identifiant :
  - `--role management`, le seul rôle refusé dans Hydra (condition de L13, comme les routes des comptes) : code 5, avant tout autre refus sauf une erreur d'usage
    et sans rien écrire ; `agile_lead`, `author`, `reviewer` et `admin` sont acceptés ;
  - sous-commande inconnue, option inconnue, identifiant manquant : le mode d'emploi d'`argparse`, code 2 ;
  - identifiant hors du motif de `mothra.users.id`, de la forme d'un courriel ou d'une clé de ticket, ou jugé un nom par la source unique
    des noms (`load_judged_names` de `tools/sensitive_names.py`, extrait des équipes compris) : code 2 ;
  - session Claude Code sans base jetable (`DBTEST_PORT` simple et différent de 5432, `PMZILLA_LAB_DB_PORT` égal, adresse éventuelle sur ce
    port : sinon, ou marque de la base jetable absente) : code 4 ; port et adresse refusés avant toute connexion, la marque est lue par une
    connexion en lecture seule (mot de passe de l'environnement), avant toute écriture ;
  - un administrateur existe déjà : code 3, rien n'est changé ; panne de base : code 1, sans détail.
Succès : code 0.

Langue (décision K3 de R-20261115-78, tâche 10.3) : les phrases viennent du catalogue `tools/mothra_accounts_messages.py`, lu par `tools/messages.py` ;
`--language fr|en` (français par défaut, avant ou après la sous-commande) change les phrases seulement, jamais un code de sortie ni ce qui est écrit.

Identifiant, noms et mots de passe ne sont jamais écrits sur une sortie. La connexion passe par `tools/db.py` (le mot de passe du rôle vient
du Trousseau, jamais d'ici).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import sensitive_names  # noqa: E402
from messages import LANGUAGES, Messages, add_language_option  # noqa: E402
from mothra_accounts_messages import CATALOGS  # noqa: E402

PROG = "mothra_accounts"
SOUS_COMMANDE = "bootstrap-admin"
ROLE_STOCKAGE = "pmzilla_mothra"
ROLES = ("agile_lead", "management", "author", "reviewer", "admin")

# Le motif de mothra.users.id (migration 0024) : minuscules, chiffres, tiret et tiret bas, de 1 à 64 caractères.
MOTIF_IDENTIFIANT = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
# Les formes que le contrat de texte refuse déjà (mothra/contract/src/texte.ts : COURRIEL et CLE), lues sur un identifiant en minuscules.
FORME_COURRIEL = re.compile(r"[^\s@]+@[^\s@]+")
FORME_CLE = re.compile(rf"(?<![{sensitive_names.MOT}])[A-Za-z][A-Za-z0-9_]*-[0-9]+")

EXIT_OK, EXIT_DATABASE, EXIT_USAGE, EXIT_EXISTS, EXIT_SESSION, EXIT_ROLE = 0, 1, 2, 3, 4, 5
# Le seul rôle refusé dans Hydra (L13, R-20261115-78 K1) : `management` reste un rôle du contrat, la condition seule le refuse.
ROLE_REFUSE_DANS_HYDRA = "management"


class Analyseur(argparse.ArgumentParser):
    """Le mode d'emploi seul sur une erreur d'usage : `argparse` répéterait la valeur refusée, qui peut être l'identifiant."""

    def error(self, message):
        self.print_usage(sys.stderr)
        raise SystemExit(EXIT_USAGE)


def parser() -> argparse.ArgumentParser:
    p = Analyseur(prog=PROG, description="Amorce le premier administrateur de Mothra (seule sous-commande : bootstrap-admin).")
    add_language_option(p)
    sous = p.add_subparsers(dest="commande", required=True, metavar=SOUS_COMMANDE)
    b = sous.add_parser(SOUS_COMMANDE, help="écrit l'administrateur et ses rôles")
    b.add_argument("identifiant", metavar="identifiant")
    b.add_argument("--role", action="append", choices=ROLES, default=[], metavar="rôle", help="rôle à donner en plus de admin (répétable)")
    # La langue se donne avant ou après la sous-commande ; sans valeur donnée ici, celle du parseur principal (fr par défaut) reste.
    b.add_argument("--language", choices=LANGUAGES, default=argparse.SUPPRESS, help="langue des phrases (fr par défaut)")
    return p


def identifiant_hors_forme(identifiant: str) -> bool:
    """Hors du motif de l'identifiant, ou de la forme d'un courriel ou d'une clé de ticket."""
    return (MOTIF_IDENTIFIANT.fullmatch(identifiant) is None or FORME_COURRIEL.search(identifiant) is not None
            or FORME_CLE.search(identifiant) is not None)


def identifiant_nomme(identifiant: str, noms) -> bool:
    """Le texte tient un des noms jugés, au sens de la source unique (`patterns` et `line_matches` de `tools/sensitive_names.py`)."""
    return sensitive_names.line_matches(sensitive_names.patterns(noms), identifiant)


def identifiant_refuse(identifiant: str, noms) -> bool:
    """Le juge d'identifiant : la forme, puis les noms jugés par la source unique."""
    return identifiant_hors_forme(identifiant) or identifiant_nomme(identifiant, noms)


def session_sans_base_jetable(env) -> bool:
    """Hors session, jamais refusé. En session, refusé tant que la base visée n'est pas la jetable : la règle unique de
    tools/db.py (base_jetable_refusee) refuse le port et l'adresse avant toute connexion, puis lit la marque par une seule connexion
    en lecture seule, avec le mot de passe de l'environnement (jamais le Trousseau), avant toute écriture."""
    if not env.get("CLAUDECODE"):
        return False
    return db.base_jetable_refusee(env, role=ROLE_STOCKAGE)


class AdministrateurExiste(Exception):
    """Un administrateur est déjà écrit : la transaction est annulée, rien n'est changé."""


def ecrire(conn, identifiant: str, roles: list[str]) -> None:
    """Une transaction : écrit l'utilisateur et ses rôles, ou lève `AdministrateurExiste` (annulée) si un administrateur existe déjà."""
    with conn.transaction():
        if conn.execute("SELECT 1 FROM mothra.user_roles WHERE role = 'admin'").fetchone() is not None:
            raise AdministrateurExiste()
        conn.execute("INSERT INTO mothra.users (id) VALUES (%s) ON CONFLICT (id) DO NOTHING", (identifiant,))
        for role in dict.fromkeys(["admin", *roles]):
            conn.execute("INSERT INTO mothra.user_roles (user_id, role) VALUES (%s, %s) ON CONFLICT (user_id, role) DO NOTHING",
                         (identifiant, role))


def main(argv=None, env=None, connecter=None, noms=None) -> int:
    env = os.environ if env is None else env
    args = parser().parse_args(argv)
    t = Messages(CATALOGS, args.language)       # la langue change les phrases seulement, jamais un code de sortie ni ce qui est écrit
    # Le rôle refusé d'abord, comme les routes (le refus du rôle précède celui de l'identifiant) : avant toute lecture de noms et toute connexion.
    if ROLE_REFUSE_DANS_HYDRA in args.role:
        print(t("role_refused_in_hydra"), file=sys.stderr)
        return EXIT_ROLE
    # Ni l'identifiant ni la liste des noms ne sortent d'ici : un refus dit sa phrase, jamais sa raison.
    try:
        juges = sensitive_names.load_judged_names() if noms is None else noms
    except sensitive_names.SensitiveNamesUnavailable:
        print(t("identifier_refused"), file=sys.stderr)      # liste indisponible : refus fermé, jamais un identifiant non jugé
        return EXIT_USAGE
    if identifiant_refuse(args.identifiant, juges):
        print(t("identifier_refused"), file=sys.stderr)
        return EXIT_USAGE
    if session_sans_base_jetable(env):
        print(t("session_without_throwaway_database"), file=sys.stderr)
        return EXIT_SESSION
    connecter = db.connect if connecter is None else connecter
    conn = None
    existe = False
    try:
        conn = connecter(role=ROLE_STOCKAGE)
        ecrire(conn, args.identifiant, args.role)
    except AdministrateurExiste:
        existe = True
    except Exception as erreur:        # noqa: BLE001 : aucune panne ne se détaille (elle peut porter l'identifiant ou un secret)
        if db.psycopg is not None and isinstance(erreur, db.psycopg.errors.UniqueViolation):
            existe = True             # course perdue contre un autre amorçage : l'index de l'administrateur unique a refusé
        else:
            print(t("database_unavailable"), file=sys.stderr)
            return EXIT_DATABASE
    finally:
        if conn is not None:
            conn.close()
    if existe:
        print(t("administrator_exists"), file=sys.stderr)
        return EXIT_EXISTS
    print(t("bootstrapped"))
    print(t("reminder"))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
