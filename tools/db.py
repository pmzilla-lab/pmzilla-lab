# /// script
# requires-python = ">=3.11"
# dependencies = ["psycopg[binary]", "pyyaml"]
# ///
"""
PMZilla Lab : couche d'accès unique à la base PostgreSQL et exécuteur de migrations (lot 1, docs/pmzilla/application.md, sections 4 et 7).

    uv run tools/db.py migrate [--dry-run]    applique les migrations en attente (ou les liste avec --dry-run)
    uv run tools/db.py role-password ROLE     génère le mot de passe d'un rôle qui se connecte (rien à saisir), le pose (empreinte
                                              SCRAM-SHA-256 calculée côté client), le range dans le Trousseau, relit l'entrée et la
                                              compare avant de valider, puis ouvre une session d'essai sous le rôle ; seuls
                                              pmzilla_flow_views (lot 6),
                                              pmzilla_knowledge_ro (lot 4), pmzilla_cases_ro et pmzilla_cases (lot 2) et
                                              pmzilla_flow (rôle d'import de flow, export Jira) et
                                              pmzilla_quality_views (change story-quality-audit) et
                                              pmzilla_mothra (stockage propre de Mothra, ADR 0006) et
                                              pmzilla_mothra_views (lecture des vues de Mothra seules, A-80) sont acceptés
    uv run tools/db.py status                 migrations, rôles qui se connectent et version de pg_search, sans rien modifier
                                              (détail : état de chaque rôle de la liste par une session d'essai, rôles hors
                                              liste qui pourraient se connecter, version de pg_search comparée à celle de
                                              l'image de docker-compose.yml ; code 0 sans problème, 3 s'il y en a, 1 si la
                                              commande ne peut pas tourner)

Connexion : l'adresse vient de PMZILLA_LAB_DB_URL (défaut postgresql://postgres@127.0.0.1:<PMZILLA_LAB_DB_PORT ou 5432>/pmzilla).
Elle ne contient jamais de mot de passe : une adresse qui en contient un est refusée, sans l'afficher. Le mot de passe est lu au
moment de la connexion, d'abord dans le Trousseau macOS (service pmzilla-lab-db, commande `security`, sortie capturée), à défaut
dans la variable PMZILLA_LAB_DB_PASSWORD. Il est passé à psycopg hors de l'adresse ; il n'est ni affiché, ni journalisé, ni écrit,
et les erreurs de connexion sont réécrites sans lui. PMZILLA_LAB_DB_SECURITY_BIN remplace la commande `security` pour la seule lecture (appelants jetables) ; défaut : /usr/bin/security. L'écriture et sa relecture de vérification passent toujours par /usr/bin/security (ou le paramètre des tests).

Rôle limité (lot 6) : connect(role="pmzilla_flow_views") se connecte sous ce rôle, dont le mot de passe est lu dans le Trousseau
(service pmzilla-lab-db-pmzilla_flow_views) ou dans PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW_VIEWS ; ce rôle ne lit que les vues
agrégées de flow. Même procédé pour pmzilla_knowledge_ro (lot 4, service pmzilla-lab-db-pmzilla_knowledge_ro) : lecture seule du
schéma knowledge, utilisé par la recherche de la bibliothèque. Même procédé pour les rôles des cas (lot 2) : pmzilla_cases_ro (service pmzilla-lab-db-pmzilla_cases_ro, variable
PMZILLA_LAB_DB_PASSWORD_PMZILLA_CASES_RO) lit le schéma cases ; pmzilla_cases (service pmzilla-lab-db-pmzilla_cases, variable
PMZILLA_LAB_DB_PASSWORD_PMZILLA_CASES) y lit et y écrit, sans DDL. Même procédé pour le rôle d'import de flow pmzilla_flow
(service pmzilla-lab-db-pmzilla_flow, variable PMZILLA_LAB_DB_PASSWORD_PMZILLA_FLOW) : lecture et écriture dans le schéma flow
seulement, aucun droit ailleurs ; l'export Jira s'y connecte pour écrire la couche brute. Même procédé pour pmzilla_quality_views
(change story-quality-audit, service pmzilla-lab-db-pmzilla_quality_views) : il ne lit que les trois vues agrégées du schéma quality ;
les rôles de lecture-écriture et de lecture seule de ce schéma (pmzilla_quality, pmzilla_quality_ro) ne reçoivent jamais de mot de
passe. Même procédé pour pmzilla_mothra (mothra-slices tâche 16.1, ADR 0006, service pmzilla-lab-db-pmzilla_mothra) : le rôle d'écriture
limité au schéma mothra, seul rôle de ce schéma. Même procédé pour pmzilla_mothra_views (audit #629 A-80, service
pmzilla-lab-db-pmzilla_mothra_views, variable PMZILLA_LAB_DB_PASSWORD_PMZILLA_MOTHRA_VIEWS) : le rôle sous lequel le serveur de Mothra lit les
sept vues du contrat commun de Mothra et elles seules ; pmzilla_flow_views reste le rôle de tools/flow_views.py. Le mot de passe d'un rôle n'est
jamais celui du superutilisateur.

Migrations : db/migrations/NNNN_description.sql (quatre chiffres, suite continue à partir de 0001), appliquées dans l'ordre, une
transaction par migration, suivies dans public.schema_migrations (numéro, nom, empreinte sha256, date). L'exécuteur s'arrête, sans
rien appliquer, si l'empreinte d'un fichier déjà appliqué a changé ou si un fichier appliqué a disparu. Un verrou consultatif
empêche deux exécuteurs simultanés. Chaque fichier indique en tête (commentaire) le schéma qu'il touche.
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import hmac
import os
import re
import secrets
import string
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

try:
    import psycopg
    import psycopg.sql
except ImportError:  # les fonctions sans base (noms, empreintes, adresse) restent utilisables
    psycopg = None

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_MIGRATIONS = RACINE / "db" / "migrations"
SERVICE_TROUSSEAU = "pmzilla-lab-db"
VARIABLE_MOT_DE_PASSE = "PMZILLA_LAB_DB_PASSWORD"
VARIABLE_URL = "PMZILLA_LAB_DB_URL"
VARIABLE_SECURITY = "PMZILLA_LAB_DB_SECURITY_BIN"   # lue par la seule lecture du mot de passe (appelants jetables), jamais par l'écriture
SECURITY_FIXE = "/usr/bin/security"                  # chemin fixe : défaut de la lecture, seul lanceur de l'écriture et de sa vérification
CLE_VERROU = 7_262_024_001  # identifiant du verrou consultatif des migrations
MODELE_NOM = re.compile(r"^(\d{4})_([a-z0-9]+(?:_[a-z0-9]+)*)\.sql$")
DELAI_CONNEXION = 5
DELAI_ESSAI = 3            # session d'essai sous un rôle (status)
FICHIER_COMPOSE = RACINE / "docker-compose.yml"
ALPHABET_MOT_DE_PASSE = string.ascii_letters + string.digits + "-_"    # aucun caractère à protéger ; les deux derniers ne commencent jamais le mot de passe
LONGUEUR_MOT_DE_PASSE = 40
ROLES_AVEC_MOT_DE_PASSE = ("pmzilla_flow_views", "pmzilla_knowledge_ro", "pmzilla_cases_ro", "pmzilla_cases",
                           "pmzilla_flow", "pmzilla_quality_views", "pmzilla_mothra", "pmzilla_mothra_views", "pmzilla_releve_ro")    # rôles qui peuvent se connecter (vues de flow ; bibliothèque en lecture seule, lot 4 ; cas en lecture, puis en lecture-écriture, lot 2 ; rôle d'import de flow, jira-data-architecture D13 ; vues qualité, story-quality-audit ; stockage propre de Mothra, mothra-slices tâche 16.1, ADR 0006 ; vues de Mothra, rôle propre à Mothra, audit #629 A-80, R-20261107-26 décision 3 (a) ; relevé de forme en lecture seule, guard-delegation-colima-pinned-shape D6, migration 0057)
ROLES_SANS_MOT_DE_PASSE = ("pmzilla_owner", "pmzilla_knowledge", "pmzilla_flow_ro", "pmzilla_quality", "pmzilla_quality_ro")    # rôles d'application des migrations qui ne reçoivent jamais de mot de passe (propriétaire, écriture de knowledge, lecture seule de flow, écriture et lecture seule de quality)


SUFFIXE_VUES_APPLICATION = "_flow_app_views.sql"   # migration qui crée le schéma flow_app (change masking-optional, D2)
SUFFIXE_VERROU = "_forbidden_project_lock.sql"       # migration du verrou des vues (change jira-flow-forbidden-project-lock, D4)
CODE_LISTE_INTERDITE = 6                             # même code que le refus du périmètre : une seule cause


class ErreurBase(Exception):
    """Erreur d'accès ou de migration ; le message ne contient jamais le mot de passe. `mot_de_passe_refuse` : le serveur a
    refusé l'authentification (contrôle des rôles de status)."""

    def __init__(self, message: str = "", *, mot_de_passe_refuse: bool = False):
        super().__init__(message)
        self.mot_de_passe_refuse = mot_de_passe_refuse


class ErreurNomRefuse(ErreurBase):
    """`migrate --une <nom>` : le nom n'est pas celui de la prochaine migration en attente (change guard-delegation-migrations-envelope, D7) ; code 2, rien d'appliqué."""


class ErreurListeInterdite(ErreurBase):
    """Liste des projets interdits absente, vide ou illisible quand la migration du verrou est en attente : le message est la phrase de D2
    (aucune valeur du réglage) ; l'exécuteur s'arrête avec le code 6, avant d'appliquer la migration."""


@dataclass(frozen=True)
class Migration:
    numero: int
    nom: str        # nom du fichier
    chemin: Path
    empreinte: str  # sha256 du contenu


def url_par_defaut() -> str:
    port = os.environ.get("PMZILLA_LAB_DB_PORT") or "5432"
    return f"postgresql://postgres@127.0.0.1:{port}/pmzilla"


HOTES_LOCAUX = frozenset({"127.0.0.1", "::1", "localhost"})


SCHEMAS_URL = ("postgresql://", "postgres://")
PARAMETRES_URL_PERMIS = frozenset({"sslmode", "connect_timeout", "application_name",
                                   "host", "hostaddr"})    # liste blanche (R-20261117-13) ; host et hostaddr : déjà jugés par _hote_distant (garde #629), gardés pour ne rien affaiblir
VARIABLES_HOTE_REFUSEES = ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")    # libpq les lit pour choisir l'hôte ou y renvoyer par un fichier de service


def _hote_distant(url: str) -> bool:
    """Vrai si l'adresse vise un hôte autre que la boucle locale (hôtes de l'autorité, `host`, `hostaddr`, ou PGHOST à défaut).
    Un dossier de socket (chemin absolu) est local. Garde de l'audit #629 (A-54, complétée par la revue du commit f8cb0ee4) : le mot de
    passe du rôle, lu dans le Trousseau, ne part jamais vers un hôte distant. Remplace : rien. Retrait : permanent tant que la base est
    celle du Mac (127.0.0.1)."""
    morceaux = urlsplit(url)
    if morceaux.netloc.count("@") > 1:     # deux arobases : libpq et urlsplit peuvent lire un hôte différent
        return True
    hotes = (morceaux.hostname or "").split(",")
    for cle, valeur in parse_qsl(morceaux.query, keep_blank_values=True):
        if cle.lower() in ("host", "hostaddr"):
            hotes.extend(valeur.split(","))
    if not any(hotes):
        hotes = os.environ.get("PGHOST", "").split(",")
    return any(h and not h.startswith("/") and h.lower() not in HOTES_LOCAUX for h in hotes)


def adresse_ambigue(url: str) -> bool:
    """Vrai si l'adresse peut être lue autrement par libpq que par urlsplit (R-20261117-13, revue B1 et B2) : un `#` (libpq ne connaît pas
    les fragments, `?port=` placé après lui lui reste visible) ou une `@` hors de l'autorité (libpq cherche l'arobase des identifiants
    jusqu'au premier `/`, pas jusqu'au `?`) ou une `,` dans l'autorité (plusieurs hôtes : le port n'est donné qu'au dernier, libpq prend 5432
    pour le premier, revue B4). Source unique : verifier_url et tests/db/garde_base_jetable.py l'appellent.
    Remplace : rien. Retrait : permanent tant que la garde lit l'adresse avec urlsplit et que libpq l'analyse à sa façon."""
    netloc = urlsplit(url).netloc
    return "#" in url or url.count("@") != netloc.count("@") or "," in netloc


def verifier_url(url: str) -> str:
    """Refuse, sans jamais afficher la valeur : une adresse qui n'est pas une URL postgresql:// ou postgres:// (la forme clé=valeur
    échappe au contrôle), qui porte un mot de passe (autorité, `password`, `passfile`), un paramètre `service`, un hôte autre que la
    boucle locale (autorité, `host`, `hostaddr`), ou quand PGHOSTADDR, PGSERVICE ou PGSERVICEFILE sont posées (la variable est nommée,
    jamais sa valeur), un paramètre de requête hors de la liste blanche PARAMETRES_URL_PERMIS (dont `port`, R-20261117-13), ou une adresse
    ambiguë pour libpq (`#`, `@` hors de l'autorité : adresse_ambigue). Garde de
    l'audit #629 (A-54), complétée par la revue du commit f8cb0ee4. Remplace : rien. Retrait : permanent
    tant que la base est celle du Mac et que psycopg lit l'hôte dans l'adresse ou l'environnement."""
    if not url.lower().startswith(SCHEMAS_URL):
        raise ErreurBase(f"{VARIABLE_URL} doit être une URL postgresql:// ou postgres:// (la forme clé=valeur est refusée ; valeur non affichée).")
    for variable in VARIABLES_HOTE_REFUSEES:
        if os.environ.get(variable):
            raise ErreurBase(f"La variable d'environnement {variable} est posée : elle peut rediriger la connexion hors de la boucle locale. "
                             "Retirez-la avant de lancer la commande (valeur non affichée).")
    try:
        morceaux = urlsplit(url)
        parametres = [cle.lower() for cle, _ in parse_qsl(morceaux.query, keep_blank_values=True)]
        a_mot_de_passe = morceaux.password is not None or "password" in parametres or "passfile" in parametres
        a_service = "service" in parametres
        hors_liste = sorted({cle for cle in parametres if cle not in PARAMETRES_URL_PERMIS})
        distant = _hote_distant(url)
        ambigue = adresse_ambigue(url)
    except ValueError:
        raise ErreurBase("Adresse de connexion illisible (valeur non affichée).") from None
    if ambigue:
        raise ErreurBase(f"{VARIABLE_URL} ne doit contenir ni `#`, ni `@` hors de l'autorité, ni `,` dans l'autorité (plusieurs hôtes) : libpq la lirait autrement que la garde (valeur non affichée).")
    if a_service:
        raise ErreurBase(f"{VARIABLE_URL} ne doit pas porter de paramètre service : il renvoie à un fichier de connexion hors de contrôle.")
    if distant:
        raise ErreurBase(f"{VARIABLE_URL} doit viser la boucle locale (127.0.0.1, ::1 ou localhost) : la base est celle du Mac.")
    if a_mot_de_passe:
        raise ErreurBase(f"{VARIABLE_URL} ne doit pas contenir de mot de passe : il est lu dans le Trousseau "
                         f"(service {SERVICE_TROUSSEAU}) ou dans {VARIABLE_MOT_DE_PASSE}. Retirez-le de l'adresse.")
    if hors_liste:
        # libpq applique les paramètres de requête après l'autorité : `?port=` changerait la base visée sans que la garde des ports le voie
        raise ErreurBase(f"{VARIABLE_URL} ne doit porter que les paramètres {', '.join(sorted(PARAMETRES_URL_PERMIS))} "
                         f"(refusés ici : {len(hors_liste)} ; noms et valeurs non affichés).")
    return url


PORT_STANDARD = 5432


def port_decimal_simple(texte) -> int | None:
    """Forme décimale simple seulement (chiffres ASCII, sans signe, sans espace, sans zéro en tête, de 1 à 65535), rendue comme nombre ;
    toute autre forme rend None. Même règle que la garde du lancement (tests/run_all.sh)."""
    if texte is None or re.fullmatch(r"[1-9][0-9]{0,4}", texte, re.ASCII) is None:
        return None
    nombre = int(texte)
    return nombre if nombre <= 65535 else None


# Marque de la base jetable (change test-strategy-test-database-mark, D1) : un réglage de la base, lu dans le catalogue, posé seulement par les scripts qui démarrent une base jetable.
REGLAGE_MARQUE_JETABLE = "pmzilla_lab.base_jetable=oui"
DELAI_LECTURE_MARQUE = 2
REQUETE_MARQUE_JETABLE = ("SELECT 1 FROM pg_catalog.pg_db_role_setting s JOIN pg_catalog.pg_database d ON d.oid = s.setdatabase "
                          "WHERE d.datname = pg_catalog.current_database() AND s.setrole = 0 AND '" + REGLAGE_MARQUE_JETABLE + "' = ANY (s.setconfig)")


def marque_jetable_lue(env, role: str | None = None, connecter=None) -> bool:
    """Vrai seulement si la base visée porte la marque de la base jetable (D2) : une connexion, sous le rôle de l'appelant et avec le mot de passe de ce rôle pris dans
    `env` seul (jamais le Trousseau ; sans mot de passe, aucune connexion), une transaction en lecture seule, une requête du catalogue, exactement une ligne attendue.
    `connecter` : le connecteur qui ouvre la connexion de lecture (par défaut connect ; les tests injectent une doublure). Toute erreur rend faux. Remplace : rien. Retrait : permanent tant que la règle de la base jetable lit une marque."""
    secret = env.get(variable_du_role(role))
    if not secret:
        return False
    adresse = env.get(VARIABLE_URL) or f"postgresql://postgres@127.0.0.1:{env.get('PMZILLA_LAB_DB_PORT') or '5432'}/pmzilla"
    try:
        with (connecter or connect)(adresse, password=secret, role=role, autocommit=True, timeout=DELAI_LECTURE_MARQUE) as conn:
            conn.execute("BEGIN READ ONLY")
            return len(conn.execute(REQUETE_MARQUE_JETABLE).fetchall()) == 1
    except Exception:    # noqa: BLE001 : toute panne ferme la garde, jamais une ouverture sur un doute
        return False


def base_jetable_refusee(env, role: str | None = None, connecter=None) -> bool:
    """Vrai tant que la base visée n'est pas la jetable (source unique, audit Q1 et DN1) : `DBTEST_PORT` (le repère) de forme décimale simple et
    différent de 5432, `PMZILLA_LAB_DB_PORT` égal à lui, `PMZILLA_LAB_DB_URL`, si elle est posée, acceptée par verifier_url (aucun `?port=`,
    aucun hôte distant, aucune forme ambiguë) et sur ce même port, puis, en dernier, la marque lue dans la base (marque_jetable_lue, avec le rôle de l'appelant ;
    S6). Toute erreur ferme : jamais une ouverture sur un doute.
    Remplace : la règle de port seul de tools/mothra_accounts.py. Retrait : permanent tant qu'une garde juge la base visée."""
    repere = port_decimal_simple(env.get("DBTEST_PORT"))
    if repere is None or repere == PORT_STANDARD or port_decimal_simple(env.get("PMZILLA_LAB_DB_PORT")) != repere:
        return True
    adresse = env.get(VARIABLE_URL)
    if adresse:
        try:
            verifier_url(adresse)
            port_adresse = urlsplit(adresse).port
        except (ErreurBase, ValueError):
            return True
        if port_adresse is None or port_adresse != repere:
            return True
        # S5 : host et hostaddr dans la requête font changer l'hôte visé malgré l'adresse ; le lanceur les refusait déjà, la règle unique aussi
        try:
            if {cle.lower() for cle, _ in parse_qsl(urlsplit(adresse).query, keep_blank_values=True)} & {"host", "hostaddr"}:
                return True
        except ValueError:
            return True
    return not marque_jetable_lue(env, role, connecter)


def service_du_role(role: str | None) -> str:
    return f"{SERVICE_TROUSSEAU}-{role}" if role else SERVICE_TROUSSEAU


def variable_du_role(role: str | None) -> str:
    return f"{VARIABLE_MOT_DE_PASSE}_{role.upper()}" if role else VARIABLE_MOT_DE_PASSE


def mot_de_passe_trousseau(security: str | None = None, role: str | None = None) -> str | None:
    """Mot de passe du Trousseau macOS (stdout capturé), ou None s'il est absent ou si `security` est indisponible."""
    commande = security or os.environ.get(VARIABLE_SECURITY) or SECURITY_FIXE
    try:
        fait = subprocess.run([commande, "find-generic-password", "-s", service_du_role(role), "-w"],
                              capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    valeur = fait.stdout.rstrip("\n")
    return valeur if fait.returncode == 0 and valeur else None


def lire_mot_de_passe(security: str | None = None, role: str | None = None) -> str | None:
    """Trousseau d'abord, puis la variable d'environnement ; None si aucun des deux."""
    return mot_de_passe_trousseau(security, role) or os.environ.get(variable_du_role(role)) or None


def _masquer(texte: str, secret: str | None) -> str:
    return texte.replace(secret, "***") if secret else texte


def require_copy_address(url: str | None) -> None:
    """Refuse, sans afficher la valeur, tout ce qui n'est pas une adresse explicite d'une copie : adresse absente, sans port, sur 5432 ou sur le
    port configuré de la vraie base (PMZILLA_LAB_DB_PORT), port configuré illisible. La vraie base n'est jamais la cible par défaut."""
    refusal = ErreurBase(f"Refus : {VARIABLE_URL} doit donner l'adresse d'une copie, avec son port, qui n'est pas celui de la vraie base (valeur non affichée).")
    configured = os.environ.get("PMZILLA_LAB_DB_PORT")
    real_port = port_decimal_simple(configured) if configured else PORT_STANDARD
    if not url or real_port is None:
        raise refusal
    try:
        port = urlsplit(verifier_url(url)).port
    except ValueError:
        raise refusal from None
    if port is None or port in (PORT_STANDARD, real_port):
        raise refusal


def connect(url: str | None = None, *, password: str | None = None, security: str | None = None, dbname: str | None = None,
            autocommit: bool = False, timeout: int = DELAI_CONNEXION, role: str | None = None, copy_only: bool = False):
    """Connexion psycopg. Le mot de passe est lu ici (argument, Trousseau, variable) et passé hors de l'adresse.

    `dbname` remplace la base de l'adresse (bases jetables des tests). `role` se connecte sous ce rôle de lecture limitée (son
    propre mot de passe, jamais celui du superutilisateur). Toute erreur est réécrite en ErreurBase sans le mot de passe.
    copy_only : refuse, avant toute lecture du mot de passe et toute connexion, ce qui n'est pas une adresse de copie explicite (require_copy_address).
    """
    if psycopg is None:
        raise ErreurBase("psycopg est absent : lancer avec uv run (dépendance psycopg[binary]).")
    if copy_only:
        require_copy_address(url or os.environ.get(VARIABLE_URL))
    adresse = verifier_url(url or os.environ.get(VARIABLE_URL) or url_par_defaut())
    if role is not None and role not in ROLES_AVEC_MOT_DE_PASSE:
        raise ErreurBase(f"Rôle non autorisé à se connecter par mot de passe : {role}.")
    secret = password if password is not None else lire_mot_de_passe(security, role)
    # Garde de l'audit #629 (A-54) : le serveur doit prouver qu'il authentifie par SCRAM, sinon le client refuse d'envoyer le mot de passe.
    # Remplace : rien. Retrait : si le geste `uv run tools/db.py status` après la fusion de O4 échoue en authentification (R-20261107-33, 3) ; sinon permanent tant que les rôles et le superutilisateur sont en SCRAM-SHA-256 (verifieur_scram, base en scram).
    options = {"require_auth": "scram-sha-256"}
    if dbname:
        options["dbname"] = dbname
    if role:
        options["user"] = role
    try:
        return psycopg.connect(adresse, password=secret, connect_timeout=timeout, autocommit=autocommit, **options)
    except psycopg.Error as erreur:
        message = " ".join(_masquer(str(erreur), secret).split())
        indice = "" if secret else (f" Aucun mot de passe trouvé (Trousseau {service_du_role(role)}, "
                                    f"puis {variable_du_role(role)}).")
        refus = getattr(erreur, "sqlstate", None) == "28P01" or "password authentication failed" in message.lower()
        raise ErreurBase(f"Connexion à la base impossible : {message}.{indice}", mot_de_passe_refuse=refus) from None


def generer_mot_de_passe() -> str:
    """Mot de passe aléatoire (source sécurisée du système), sans caractère à protéger ; commence par une lettre ou un chiffre."""
    return secrets.choice(ALPHABET_MOT_DE_PASSE[:-2]) + "".join(
        secrets.choice(ALPHABET_MOT_DE_PASSE) for _ in range(LONGUEUR_MOT_DE_PASSE - 1))


def verifieur_scram(conn, role: str, mot_de_passe: str) -> str:
    """Empreinte SCRAM-SHA-256 calculée côté client par la bibliothèque de connexion : le serveur ne reçoit pas le mot de passe."""
    try:
        return conn.pgconn.encrypt_password(mot_de_passe.encode(), role.encode(), b"scram-sha-256").decode()
    except Exception:    # la bibliothèque, ou son absence de support : aucun détail, il pourrait porter le mot de passe
        raise ErreurBase("chiffrement du mot de passe impossible côté client ; rien n'a été modifié.") from None


def definir_mot_de_passe(conn, role: str, mot_de_passe: str, autorises: tuple[str, ...] = ROLES_AVEC_MOT_DE_PASSE,
                         *, valider: bool = True) -> None:
    """Pose le mot de passe d'un rôle de lecture limitée et l'autorise à se connecter. Le serveur reçoit une empreinte SCRAM-SHA-256
    et jamais le mot de passe en clair. `valider=False` laisse la transaction ouverte : l'appelant valide ou annule."""
    if role not in autorises:
        raise ErreurBase(f"Rôle non autorisé : {role} (acceptés : {', '.join(autorises)}).")
    if len(mot_de_passe) < 12:
        raise ErreurBase("Mot de passe trop court (12 caractères au moins).")
    verifieur = verifieur_scram(conn, role, mot_de_passe)
    conn.execute(psycopg.sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
        psycopg.sql.Identifier(role), psycopg.sql.Literal(verifieur)))
    if valider:
        conn.commit()


def ranger_dans_trousseau(role: str, mot_de_passe: str, security: str | None = None) -> None:
    """Écrit le mot de passe dans l'entrée du rôle (remplace l'existante). `security` est lancé en mode interactif et la commande
    d'ajout passe par son entrée standard : le mot de passe n'est dans aucun argument de processus."""
    commande = security or SECURITY_FIXE    # jamais la variable d'environnement : elle règle le lanceur d'un secret
    refus = ErreurBase(f"le Trousseau a refusé l'écriture (service {service_du_role(role)}) ; aucun mot de passe n'a été posé.")
    instruction = f"add-generic-password -U -s {service_du_role(role)} -a {getpass.getuser()} -w {mot_de_passe}\n"
    try:
        fait = subprocess.run([commande, "-i"], input=instruction, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        raise refus from None
    if fait.returncode != 0:
        raise refus


def verifier_entree_du_trousseau(role: str, secret: str, security: str | None = None) -> None:
    """Relit l'entrée du rôle par la recherche normale du Trousseau (sans la variable d'environnement) et la compare au mot de
    passe généré, en mémoire. Une différence ou un échec de relecture lève une ErreurBase dont la phrase ne porte jamais de secret :
    on ne dépend pas du code de sortie de `security -i`."""
    refus = ErreurBase(f"le Trousseau n'a pas rendu le mot de passe écrit (service {service_du_role(role)}) ; "
                       "aucun mot de passe n'a été posé.")
    try:
        relu = mot_de_passe_trousseau(security or SECURITY_FIXE, role)    # argument explicite : la variable n'est pas lue
    except Exception:
        raise refus from None
    if relu is None or not hmac.compare_digest(relu.encode(), secret.encode()):
        raise refus


def essai_de_connexion(role: str, secret: str) -> None:
    """Session d'essai sous le rôle, avec le mot de passe relu par la recherche normale (Trousseau d'abord). ErreurBase sans secret."""
    try:
        session = connect(role=role)
    except ErreurBase as erreur:
        raise ErreurBase(_masquer(str(erreur), secret)) from None
    try:
        utilisateur = session.execute("SELECT current_user").fetchone()[0]
    except Exception:
        raise ErreurBase("la session s'est ouverte mais n'a pas répondu.") from None
    finally:
        session.close()
    if utilisateur != role:
        raise ErreurBase(f"la session s'est ouverte sous un autre rôle ({utilisateur}).")


def generer_poser_ranger(role: str, autorises: tuple[str, ...] = ROLES_AVEC_MOT_DE_PASSE) -> None:
    """role-password : génère, pose (transaction), range dans le Trousseau, valide, puis teste. Rien n'est affiché ni renvoyé."""
    secret = generer_mot_de_passe()
    conn = connect()
    try:
        try:
            definir_mot_de_passe(conn, role, secret, autorises, valider=False)
            ranger_dans_trousseau(role, secret)
            verifier_entree_du_trousseau(role, secret)
        except ErreurBase:
            conn.rollback()
            raise
        conn.commit()
    finally:
        conn.close()
    try:
        essai_de_connexion(role, secret)
    except ErreurBase as erreur:
        raise ErreurBase(f"mot de passe posé et rangé, mais la connexion d'essai sous {role} a échoué : {str(erreur).rstrip('.')}.") from None


# --- Contrôles de status : rôles et pg_search -----------------------------------------------------------------------

@dataclass(frozen=True)
class EtatRole:
    role: str
    niveau: str        # ok, non_configure, probleme
    raison: str        # ok, non_configure, absent, sans_mot_de_passe, connexion_interdite, mot_de_passe_refuse, connexion_impossible, connexion_permise
    detail: str = ""   # message masqué de la session d'essai (connexion_impossible)


@dataclass(frozen=True)
class EtatExtension:
    niveau: str        # ok, probleme
    raison: str        # ok, absente, version_differente
    installee: str = ""
    attendue: str = ""


def etat_des_roles(conn, *, security: str | None = None, connecter=None, roles: tuple[str, ...] = ROLES_AVEC_MOT_DE_PASSE,
                   hors_liste: tuple[str, ...] = ROLES_SANS_MOT_DE_PASSE) -> list[EtatRole]:
    """État de chaque rôle de la liste (lecture du catalogue, mot de passe cherché, session d'essai courte) puis des rôles d'application
    hors liste qui peuvent se connecter. Ne modifie rien ; aucun mot de passe n'est renvoyé ni affiché ; aucune session sous un rôle dont
    le mot de passe manque ou dont la connexion est interdite."""
    connecter = connecter or connect
    lignes = conn.execute("SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname = ANY(%s)", (list(roles) + list(hors_liste),)).fetchall()
    connexion = {nom: bool(peut) for nom, peut in lignes}
    etats: list[EtatRole] = []
    for role in roles:
        if role not in connexion:
            etats.append(EtatRole(role, "probleme", "absent"))
            continue
        secret = lire_mot_de_passe(security, role)
        if not connexion[role]:
            etats.append(EtatRole(role, "non_configure", "non_configure") if secret is None
                         else EtatRole(role, "probleme", "connexion_interdite"))
        elif secret is None:
            etats.append(EtatRole(role, "probleme", "sans_mot_de_passe"))
        else:
            try:
                connecter(role=role, password=secret, timeout=DELAI_ESSAI).close()
                etats.append(EtatRole(role, "ok", "ok"))
            except ErreurBase as erreur:
                if erreur.mot_de_passe_refuse:
                    etats.append(EtatRole(role, "probleme", "mot_de_passe_refuse"))
                else:
                    etats.append(EtatRole(role, "probleme", "connexion_impossible", _masquer(str(erreur), secret)))
    for role in hors_liste:
        if connexion.get(role):
            etats.append(EtatRole(role, "probleme", "connexion_permise"))
    return etats


def version_attendue_pg_search(fichier_compose: Path = FICHIER_COMPOSE) -> str:
    """Version de pg_search attendue : la partie version du tag de l'image du service `db` de docker-compose.yml, sans le suffixe
    PostgreSQL (0.26.2-pg18 donne 0.26.2). ErreurBase si le tag est illisible."""
    illisible = ErreurBase("version attendue de pg_search illisible dans docker-compose.yml.")
    try:
        lignes = Path(fichier_compose).read_text(encoding="utf-8").splitlines()
    except OSError:
        raise illisible from None
    dans_db = False
    for ligne in lignes:
        if re.match(r"^  \S", ligne):
            dans_db = ligne.strip() == "db:"
        elif dans_db and (trouve := re.match(r"^\s+image:\s*(\S+)\s*$", ligne)):
            tag = re.match(r"^[^@:]+:(\d+(?:\.\d+)+)(?:-pg\d+)?(?:@sha256:[0-9a-f]{64})?$", trouve.group(1))
            if tag:
                return tag.group(1)
            break
    raise illisible


def etat_pg_search(conn, attendue: str) -> EtatExtension:
    """Compare la version installée de pg_search (catalogue) à l'attendue. Ne modifie rien."""
    ligne = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'pg_search'").fetchone()
    if ligne is None:
        return EtatExtension("probleme", "absente", attendue=attendue)
    if ligne[0] != attendue:
        return EtatExtension("probleme", "version_differente", ligne[0], attendue)
    return EtatExtension("ok", "ok", ligne[0], attendue)


def lignes_roles(etats: list[EtatRole]) -> list[str]:
    """Lignes de status des rôles (design D6)."""
    lignes = []
    for e in etats:
        debut = f"Rôle {e.role} : "
        if e.raison == "ok":
            lignes.append(debut + "ok")
        elif e.raison == "non_configure":
            lignes.append(debut + "non configuré")
        elif e.raison == "absent":
            lignes.append(debut + "problème : absent de la base")
        elif e.raison == "sans_mot_de_passe":
            lignes.append(debut + "problème : connexion permise mais aucun mot de passe rangé "
                          f"(Trousseau {service_du_role(e.role)}, variable {variable_du_role(e.role)})")
        elif e.raison == "connexion_interdite":
            lignes.append(debut + "problème : mot de passe rangé mais connexion interdite")
        elif e.raison == "mot_de_passe_refuse":
            lignes.append(debut + f"problème : mot de passe refusé par la base (relancer : uv run tools/db.py role-password {e.role})")
        elif e.raison == "connexion_impossible":
            lignes.append(debut + f"problème : connexion impossible : {e.detail}")
        else:
            lignes.append(debut + "problème : connexion permise alors qu'il ne reçoit jamais de mot de passe")
    return lignes


def ligne_extension(e: EtatExtension) -> str:
    if e.raison == "ok":
        return f"pg_search : ok ({e.installee})"
    if e.raison == "absente":
        return "pg_search : problème : extension absente"
    return f"pg_search : problème : version {e.installee} installée, {e.attendue} attendue (image de la base)"


# --- Migrations ---------------------------------------------------------------------------------------------------

def empreinte_fichier(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def lister_migrations(dossier: Path = DOSSIER_MIGRATIONS) -> list[Migration]:
    """Migrations du dossier, triées. Refuse un nom mal formé, un numéro en double ou un trou dans la suite."""
    if not dossier.is_dir():
        raise ErreurBase(f"Dossier de migrations introuvable : {dossier}")
    migrations: list[Migration] = []
    for chemin in sorted(dossier.iterdir()):
        if not chemin.is_file() or chemin.suffix != ".sql":
            continue
        trouve = MODELE_NOM.match(chemin.name)
        if not trouve:
            raise ErreurBase(f"Nom de migration mal formé : {chemin.name} (attendu NNNN_description.sql, quatre chiffres, "
                             "minuscules, chiffres et tirets bas).")
        migrations.append(Migration(int(trouve.group(1)), chemin.name, chemin, empreinte_fichier(chemin)))
    migrations.sort(key=lambda m: m.numero)
    for precedente, courante in zip(migrations, migrations[1:]):
        if courante.numero == precedente.numero:
            raise ErreurBase(f"Numéro de migration en double : {precedente.nom} et {courante.nom}.")
    for attendu, migration in enumerate(migrations, start=1):
        if migration.numero != attendu:
            raise ErreurBase(f"Trou dans la suite des migrations : {attendu:04d} manque avant {migration.nom}.")
    return migrations


@dataclass
class Etat:
    appliquees: list[Migration]
    en_attente: list[Migration]


def _appliquees_en_base(conn) -> dict[int, tuple[str, str]]:
    existe = conn.execute("SELECT to_regclass('public.schema_migrations') IS NOT NULL").fetchone()[0]
    if not existe:
        return {}
    lignes = conn.execute("SELECT numero, nom, empreinte FROM public.schema_migrations ORDER BY numero").fetchall()
    return {numero: (nom, empreinte) for numero, nom, empreinte in lignes}


def calculer_etat(conn, migrations: list[Migration]) -> Etat:
    """Compare les fichiers au suivi en base ; ErreurBase si un fichier appliqué a changé ou disparu."""
    en_base = _appliquees_en_base(conn)
    par_numero = {m.numero: m for m in migrations}
    for numero, (nom, empreinte) in sorted(en_base.items()):
        fichier = par_numero.get(numero)
        if fichier is None or fichier.nom != nom:
            raise ErreurBase(f"La migration {numero:04d} ({nom}) est appliquée mais son fichier manque ou a changé de nom. "
                             "Aucune migration n'a été appliquée.")
        if fichier.empreinte != empreinte:
            raise ErreurBase(f"Le fichier {nom} a été modifié depuis son application (empreinte différente). Une migration "
                             "appliquée ne se modifie jamais : écrire une nouvelle migration. Aucune migration n'a été appliquée.")
    return Etat([m for m in migrations if m.numero in en_base], [m for m in migrations if m.numero not in en_base])


def lire_liste_interdite(repli_par_defaut: bool = False) -> tuple[str, ...]:
    """Liste `forbidden_projects` des réglages de flux, lue par le lecteur commun de flux_config. Chemin : la variable PMZILLA_LAB_FLOW_CONFIG ;
    sans elle, Flux-Lab/flux.yaml seulement si `repli_par_defaut` (posé par la seule commande `migrate` de la ligne de commande, lancée par l'auteur) :
    un appel de bibliothèque ne lit jamais le fichier de l'auteur. Absente, vide ou illisible : ErreurListeInterdite avec la phrase de D2, sans valeur."""
    import os
    import flux_config
    chemin = None
    if repli_par_defaut or os.environ.get(flux_config.VARIABLE_REGLAGES):
        try:
            chemin = flux_config.settings_path()
        except (Exception, SystemExit):
            chemin = None
    liste = flux_config.forbidden_from_file(chemin) if chemin is not None else None
    if liste is None:
        raise ErreurListeInterdite(flux_config.forbidden_missing_phrase("fr"))
    return liste


def remplir_listes_interdites(conn, liste: tuple[str, ...]) -> None:
    """Remplit les listes de flow et de quality dans la transaction en cours (celle de la migration du verrou), sans rien afficher."""
    for schema in ("flow", "quality"):
        for projet in liste:
            conn.execute(psycopg.sql.SQL("INSERT INTO {}.forbidden_projects (project) VALUES (%s) ON CONFLICT DO NOTHING")
                         .format(psycopg.sql.Identifier(schema)), (projet,))


def check_forbidden_lists(conn, expected: tuple[str, ...]) -> list[tuple[str, int, int, bool]]:
    """Compare, en lecture seule, les listes de flow et de quality au réglage : (schéma, lignes, lignes attendues, identique). Des comptes seulement, jamais un nom."""
    wanted: dict[str, str] = {}
    for project in expected:
        wanted.setdefault(project.strip(" ").lower(), project)          # même repli que l'index unique de la 0055 : la première graphie est celle qui est insérée
    conn.execute("SET TRANSACTION READ ONLY")
    results = []
    for schema in ("flow", "quality"):
        rows = [row[0] for row in conn.execute(psycopg.sql.SQL("SELECT project FROM {}.forbidden_projects")
                                               .format(psycopg.sql.Identifier(schema))).fetchall()]
        results.append((schema, len(rows), len(wanted), sorted(rows) == sorted(wanted.values())))
    return results


def migrer(conn, migrations: list[Migration], *, dry_run: bool = False, sortie=None, exiger_liste: bool = False, seulement: str | None = None) -> Etat:
    """Applique les migrations en attente, une transaction chacune ; renvoie l'état d'avant. `conn` : connexion hors autocommit.
    La migration du verrou du projet interdit est refusée, avec le code 6 (ErreurListeInterdite), quand la liste des réglages est absente, vide ou illisible,
    sans appliquer ni enregistrer aucune migration. `exiger_liste` (posé par la ligne de commande) autorise la lecture de Flux-Lab/flux.yaml à défaut de la
    variable PMZILLA_LAB_FLOW_CONFIG ; en appel de bibliothèque, seule la variable est lue.
    `seulement` (D7 de guard-delegation-migrations-envelope) : le nom de la seule migration à appliquer, qui doit être la prochaine en attente ; sinon ErreurNomRefuse, rien d'appliqué."""
    def dire(texte: str) -> None:
        if sortie is not None:
            print(texte, file=sortie)

    conn.commit()
    if not conn.execute("SELECT pg_try_advisory_lock(%s)", (CLE_VERROU,)).fetchone()[0]:
        conn.commit()
        raise ErreurBase("Un autre exécuteur de migrations est en cours sur cette base. Réessayer plus tard.")
    try:
        etat = calculer_etat(conn, migrations)
        conn.commit()
        a_appliquer = etat.en_attente
        if seulement is not None:
            if not etat.en_attente or etat.en_attente[0].nom != seulement:
                raise ErreurNomRefuse("Le nom donné n'est pas celui de la prochaine migration en attente. Aucune migration n'a été appliquée.")
            a_appliquer = etat.en_attente[:1]
        if dry_run:
            for m in etat.en_attente:
                dire(f"En attente : {m.nom}")
            if not etat.en_attente:
                dire("Rien à appliquer.")
            return etat
        with conn.transaction():
            conn.execute("CREATE TABLE IF NOT EXISTS public.schema_migrations ("
                         "numero integer PRIMARY KEY, nom text NOT NULL UNIQUE, empreinte text NOT NULL, "
                         "appliquee_le timestamptz NOT NULL DEFAULT now())")
        conn.commit()
        liste_interdite = ()
        if any(m.nom.endswith(SUFFIXE_VERROU) for m in a_appliquer):          # avant toute migration en attente
            liste_interdite = lire_liste_interdite(repli_par_defaut=exiger_liste)          # le repli sur le fichier par défaut : la ligne de commande seule ; refus sinon (code 6)
        for m in a_appliquer:
            try:
                with conn.transaction():
                    conn.execute(m.chemin.read_text(encoding="utf-8"))
                    if m.nom.endswith(SUFFIXE_VERROU):
                        remplir_listes_interdites(conn, liste_interdite)          # dans la transaction du verrou : rien n'est affiché
                    conn.execute("INSERT INTO public.schema_migrations (numero, nom, empreinte) VALUES (%s, %s, %s)",
                                 (m.numero, m.nom, m.empreinte))
            except psycopg.Error as erreur:
                detail = " ".join(str(erreur).split())
                raise ErreurBase(f"La migration {m.nom} a échoué et a été annulée : {detail}") from None
            conn.commit()
            dire(f"Appliquée : {m.nom}")
        if not a_appliquer:
            dire("Rien à appliquer.")
        return etat
    finally:
        conn.rollback()
        conn.execute("SELECT pg_advisory_unlock(%s)", (CLE_VERROU,))
        conn.commit()


# --- Relevés et restauration pour l'enveloppe migrer.sh (change guard-delegation-migrations-envelope, D5 et D7) ---------------------------------------
# Lancés par l'enveloppe figée seule (la garde de session les refuse à une session). Aucune ne lit une table hors public.schema_migrations et le catalogue ; aucune n'imprime une valeur de table.

SCHEMAS_SAUVEGARDES = ("knowledge", "cases", "flow", "flow_app", "mothra")   # le périmètre de db_backup.sh (H-4) : un fichier <schéma>.dump par schéma ; quality n'y a pas son texte
CONTENEUR_BASE = "pmzilla-lab-db-1"
BASE_REELLE = "pmzilla"
ROLE_ADMIN_BASE = "postgres"
MODELE_ROLE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
REQUETES_CATALOGUE = (
    "SELECT nspname, nspowner::regrole::text, nspacl::text FROM pg_namespace WHERE nspname NOT LIKE 'pg\\_%' AND nspname <> 'information_schema' ORDER BY 1",
    "SELECT n.nspname, c.relname, c.relkind::text, c.relowner::regrole::text, c.relacl::text, c.reloptions::text FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema' ORDER BY 1, 2",
    "SELECT n.nspname, c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull::text, pg_get_expr(d.adbin, d.adrelid) FROM pg_attribute a "
    "JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
    "WHERE a.attnum > 0 AND NOT a.attisdropped AND n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema' ORDER BY 1, 2, 3",
    "SELECT n.nspname, r.conname, r.contype::text, pg_get_constraintdef(r.oid) FROM pg_constraint r JOIN pg_namespace n ON n.oid = r.connamespace "
    "WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema' ORDER BY 1, 2",
    "SELECT schemaname, tablename, indexname, indexdef FROM pg_indexes WHERE schemaname NOT LIKE 'pg\\_%' AND schemaname <> 'information_schema' ORDER BY 1, 2, 3",
    "SELECT n.nspname, p.proname, pg_get_function_identity_arguments(p.oid), md5(p.prosrc), p.proacl::text FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
    "WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema' ORDER BY 1, 2, 3",
    "SELECT schemaname, viewname, md5(definition) FROM pg_views WHERE schemaname NOT LIKE 'pg\\_%' AND schemaname <> 'information_schema' ORDER BY 1, 2",
    "SELECT tgrelid::regclass::text, tgname, md5(pg_get_triggerdef(oid)) FROM pg_trigger WHERE NOT tgisinternal ORDER BY 1, 2",
    "SELECT schemaname, tablename, policyname, md5(coalesce(qual, '') || coalesce(with_check, '')) FROM pg_policies ORDER BY 1, 2, 3",
    "SELECT defaclrole::regrole::text, defaclnamespace::regnamespace::text, defaclobjtype::text, defaclacl::text FROM pg_default_acl ORDER BY 1, 2, 3",
    "SELECT rolname, rolsuper::text, rolinherit::text, rolcreaterole::text, rolcreatedb::text, rolcanlogin::text, rolreplication::text, rolbypassrls::text "
    "FROM pg_roles WHERE rolname NOT LIKE 'pg\\_%' ORDER BY 1",
    "SELECT datacl::text FROM pg_database WHERE datname = current_database()",
)


def empreinte_catalogue(conn) -> str:
    """Un condensé SHA-256 du catalogue (schémas, relations, colonnes, contraintes, index, fonctions, vues, déclencheurs, politiques, droits par défaut, rôles, droits de la base),
    sans une ligne de table ni un compte : la preuve de la restauration (D5). Lecture seule du catalogue."""
    condense = hashlib.sha256()
    for requete in REQUETES_CATALOGUE:
        for ligne in conn.execute(requete).fetchall():
            condense.update(repr(tuple("" if v is None else str(v) for v in ligne)).encode("utf-8"))
            condense.update(b"\n")
        condense.update(b"--\n")
    return condense.hexdigest()


def appliquees_avec_empreintes(conn) -> list[tuple[str, str]]:
    """(nom, empreinte) de public.schema_migrations, dans l'ordre des numéros ; rien quand la table n'existe pas encore."""
    return [(nom, empreinte) for _, (nom, empreinte) in sorted(_appliquees_en_base(conn).items())]


def droits_du_role(conn, role: str) -> list[str]:
    """Les relations (schéma.nom, hors catalogues) sur lesquelles le rôle a un droit de table (SELECT, écriture, TRUNCATE, REFERENCES, TRIGGER) ou de séquence, sans lire une ligne. Rôle absent : ErreurBase."""
    if not MODELE_ROLE.match(role):
        raise ErreurBase("Nom de rôle refusé.")
    if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
        raise ErreurBase("Rôle absent.")
    lignes = conn.execute(
        "SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname NOT LIKE 'pg\\_%%' AND n.nspname <> 'information_schema' AND ("
        "(c.relkind IN ('r', 'v', 'm', 'p', 'f') AND has_table_privilege(%s, c.oid, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')) "
        "OR (c.relkind = 'S' AND has_sequence_privilege(%s, c.oid, 'USAGE,SELECT,UPDATE'))) ORDER BY 1", (role, role)).fetchall()
    return [ligne[0] for ligne in lignes]


def role_existe(conn, role: str) -> bool:
    """Vrai si le rôle existe (pg_roles), sans rien écrire. Nom hors modèle : ErreurBase."""
    if not MODELE_ROLE.match(role):
        raise ErreurBase("Nom de rôle refusé.")
    return conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone() is not None


def _requete_dependances(schemas: list[str]) -> str:
    """Le relevé (pg_depend) des objets HORS des schémas donnés qui dépendent (deptype n ou a) d'une relation, d'un type ou d'une fonction d'un de ces schémas. Les schémas sont
    ceux de la liste de sauvegarde seulement (jamais quality) : le texte est alors sans entrée libre."""
    if not schemas or any(s not in SCHEMAS_SAUVEGARDES for s in schemas):
        raise ErreurBase("Schéma refusé.")
    liste = "ARRAY[" + ", ".join("'" + s + "'" for s in schemas) + "]::name[]"
    return (
        "WITH cible AS (SELECT oid FROM pg_catalog.pg_namespace WHERE nspname = ANY(" + liste + ")), "
        "ref AS ("
        "SELECT 'pg_catalog.pg_class'::regclass::oid AS cls, c.oid AS id FROM pg_catalog.pg_class c WHERE c.relnamespace IN (SELECT oid FROM cible) "
        "UNION ALL SELECT 'pg_catalog.pg_type'::regclass::oid, t.oid FROM pg_catalog.pg_type t WHERE t.typnamespace IN (SELECT oid FROM cible) "
        "UNION ALL SELECT 'pg_catalog.pg_proc'::regclass::oid, p.oid FROM pg_catalog.pg_proc p WHERE p.pronamespace IN (SELECT oid FROM cible)), "
        "dedans AS ("
        "SELECT cls, id FROM ref "
        "UNION ALL SELECT 'pg_catalog.pg_rewrite'::regclass::oid, r.oid FROM pg_catalog.pg_rewrite r JOIN ref ON ref.cls = 'pg_catalog.pg_class'::regclass::oid AND ref.id = r.ev_class "
        "UNION ALL SELECT 'pg_catalog.pg_trigger'::regclass::oid, g.oid FROM pg_catalog.pg_trigger g JOIN ref ON ref.cls = 'pg_catalog.pg_class'::regclass::oid AND ref.id = g.tgrelid "
        "UNION ALL SELECT 'pg_catalog.pg_attrdef'::regclass::oid, a.oid FROM pg_catalog.pg_attrdef a JOIN ref ON ref.cls = 'pg_catalog.pg_class'::regclass::oid AND ref.id = a.adrelid "
        "UNION ALL SELECT 'pg_catalog.pg_policy'::regclass::oid, y.oid FROM pg_catalog.pg_policy y JOIN ref ON ref.cls = 'pg_catalog.pg_class'::regclass::oid AND ref.id = y.polrelid "
        "UNION ALL SELECT 'pg_catalog.pg_constraint'::regclass::oid, k.oid FROM pg_catalog.pg_constraint k WHERE k.connamespace IN (SELECT oid FROM cible)) "
        "SELECT count(*) FROM pg_catalog.pg_depend d JOIN ref ON d.refclassid = ref.cls AND d.refobjid = ref.id "
        "WHERE d.deptype IN ('n', 'a') AND NOT EXISTS (SELECT 1 FROM dedans WHERE dedans.cls = d.classid AND dedans.id = d.objid)")


def dependances_externes(conn, schemas: list[str]) -> int:
    """Nombre d'objets hors des schémas donnés qui dépendent d'un objet de ces schémas ; 0 : aucun. Lecture seule."""
    return int(conn.execute(_requete_dependances(schemas)).fetchone()[0])


def _sortie_base(arguments: list[str]) -> str | None:
    """Une commande dans le conteneur de la base réelle dont seule la sortie courte (un nombre) est lue ; None au moindre échec."""
    resultat = subprocess.run(["docker", "exec", "-i", CONTENEUR_BASE, *arguments], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    return resultat.stdout.strip() if resultat.returncode == 0 else None


def _docker_base(arguments: list[str], entree=None) -> int:
    """Une commande dans le conteneur de la base réelle, par son socket (comme db_backup.sh) ; sortie jetée, jamais lue : le code seul est rendu."""
    resultat = subprocess.run(["docker", "exec", "-i", CONTENEUR_BASE, *arguments], stdin=entree, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return resultat.returncode


def restaurer(dossier: Path, schemas: list[str], migrations: list[str], roles: list[str]) -> None:
    """D5 : remet la base réelle dans l'état de la sauvegarde du dossier pour ce qu'un appel de migrate --une a touché : chaque schéma nommé (vidé puis restauré depuis <schéma>.dump),
    les rôles créés par l'appel (DROP OWNED puis DROP ROLE, seulement si le rôle existe), les lignes de public.schema_migrations qu'il a écrites. Liste dédoublonnée ; deux phases : le relevé de
    dépendances hors des schémas restaurés est relu une fois et doit être vide (sinon ErreurBase, rien n'est supprimé), puis tous les schémas sont supprimés (DROP SCHEMA ... CASCADE), puis tous restaurés. Refuse (ErreurBase) un nom hors liste ou un dump absent, avant d'écrire ;
    le premier échec d'une commande s'arrête là (l'enveloppe lit alors un état non prouvé : 99). Seul un nombre est lu des sorties d'outil, rien n'est gardé."""
    if not dossier.is_dir():
        raise ErreurBase("Dossier de sauvegarde absent.")
    if any(s not in SCHEMAS_SAUVEGARDES for s in schemas) or any(not MODELE_NOM.match(n) for n in migrations) or any(not MODELE_ROLE.match(r) for r in roles):
        raise ErreurBase("Argument de restauration refusé.")
    schemas = list(dict.fromkeys(schemas))   # chaque schéma une seule fois : jamais de suppression après une restauration
    # flow_app ne porte que des vues sur flow : il suit flow (le CASCADE les emporte). Sauvegarde antérieure à sa migration (flow_app.absent, sans dump) :
    # il est supprimé et rien n'est restauré à sa place ; la migration qui le crée, défaite, le supprime aussi.
    sans_vues_app = (dossier / "flow_app.absent").is_file() and not (dossier / "flow_app.dump").is_file()
    defait_vues_app = any(n.endswith(SUFFIXE_VUES_APPLICATION) for n in migrations)
    if "flow_app" in schemas or ("flow" in schemas and ((dossier / "flow_app.dump").is_file() or sans_vues_app)) or (sans_vues_app and defait_vues_app):
        schemas = [s for s in schemas if s != "flow_app"]
        schemas.insert(schemas.index("flow") + 1 if "flow" in schemas else len(schemas), "flow_app")
    dumps = {s: dossier / f"{s}.dump" for s in schemas if not (s == "flow_app" and sans_vues_app)}
    if any(not d.is_file() for d in dumps.values()):
        raise ErreurBase("Dump absent du dossier de sauvegarde.")
    psql = ["psql", "-U", ROLE_ADMIN_BASE, "-d", BASE_REELLE, "-v", "ON_ERROR_STOP=1", "-q", "-c"]
    if schemas and _sortie_base(["psql", "-U", ROLE_ADMIN_BASE, "-d", BASE_REELLE, "-v", "ON_ERROR_STOP=1", "-q", "-t", "-A", "-c", _requete_dependances(schemas)]) != "0":
        raise ErreurBase("Restauration en échec.")
    for schema in schemas:
        if _docker_base([*psql, f"DROP SCHEMA IF EXISTS {schema} CASCADE"]) != 0:
            raise ErreurBase("Restauration en échec.")
    for schema in dumps:
        with open(dumps[schema], "rb") as flux:
            if _docker_base(["env", "PGOPTIONS=-c max_parallel_maintenance_workers=0", "pg_restore", "-U", ROLE_ADMIN_BASE, "-d", BASE_REELLE, "--exit-on-error"], entree=flux) != 0:
                raise ErreurBase("Restauration en échec.")
    for role in roles:
        present = _sortie_base(["psql", "-U", ROLE_ADMIN_BASE, "-d", BASE_REELLE, "-v", "ON_ERROR_STOP=1", "-q", "-t", "-A", "-c", f"SELECT count(*) FROM pg_roles WHERE rolname = '{role}'"])
        if present is None:
            raise ErreurBase("Restauration en échec.")
        if present == "0":
            continue
        if _docker_base([*psql, f"DROP OWNED BY {role}; DROP ROLE {role}"]) != 0:
            raise ErreurBase("Restauration en échec.")
    if migrations:
        noms = ", ".join("'" + n + "'" for n in migrations)
        if _docker_base([*psql, f"DELETE FROM public.schema_migrations WHERE nom IN ({noms})"]) != 0:
            raise ErreurBase("Restauration en échec.")


# --- Ligne de commande --------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None, dossier: Path = DOSSIER_MIGRATIONS, compose: Path = FICHIER_COMPOSE) -> int:
    analyseur = argparse.ArgumentParser(description="Accès à la base PMZilla Lab et migrations.")
    sous = analyseur.add_subparsers(dest="commande", required=True)
    migrer_p = sous.add_parser("migrate", help="applique les migrations en attente")
    migrer_p.add_argument("--dry-run", action="store_true")
    migrer_p.add_argument("--une", metavar="NOM", help="applique la seule migration NOM, qui doit être la prochaine en attente (code 2 sinon)")
    sous.add_parser("pending", help="liste les migrations en attente, en lecture seule (aucun rôle lu, rien écrit)")
    sous.add_parser("applied", help="liste « nom empreinte » des migrations appliquées, en lecture seule")
    sous.add_parser("empreinte-catalogue", help="imprime le condensé du catalogue de la base, en lecture seule")
    sous.add_parser("droits-role", help="liste les relations sur lesquelles un rôle a un droit, en lecture seule").add_argument("role")
    sous.add_parser("role-existe", help="dit oui ou non selon que le rôle existe, en lecture seule").add_argument("role")
    dependances_p = sous.add_parser("dependances-externes", help="imprime le nombre d'objets hors des schémas nommés qui dépendent d'un de ces schémas, en lecture seule")
    dependances_p.add_argument("--schema", action="append", default=[])
    restaurer_p = sous.add_parser("restaurer", help="restaure ce qu'un appel de migrate --une a touché depuis un dossier de sauvegarde")
    restaurer_p.add_argument("dossier")
    restaurer_p.add_argument("--schema", action="append", default=[])
    restaurer_p.add_argument("--migration", action="append", default=[])
    restaurer_p.add_argument("--role-cree", action="append", default=[])
    sous.add_parser("verifier-liste-interdite", help="dit si les listes des projets interdits d'une copie de la base (adresse explicite, jamais la vraie base) sont identiques au réglage, en lecture seule (comptes seulement ; code 1 sinon)")
    sous.add_parser("status", help="migrations, rôles qui se connectent, rôles hors liste et version de pg_search ; code 3 si un problème")
    sous.add_parser("role-password", help="génère, pose, range dans le Trousseau et teste le mot de passe d'un rôle limité").add_argument(
        "role", choices=ROLES_AVEC_MOT_DE_PASSE)
    args = analyseur.parse_args(argv)
    try:
        if args.commande == "role-password":
            generer_poser_ranger(args.role)
            print(f"Mot de passe de {args.role} généré, posé et rangé dans le Trousseau (service {service_du_role(args.role)}) ; "
                  "connexion d'essai réussie.")
            return 0
        if args.commande == "restaurer":
            restaurer(Path(args.dossier), args.schema, args.migration, args.role_cree)
            return 0
        if args.commande in ("applied", "empreinte-catalogue", "droits-role", "role-existe", "dependances-externes"):
            conn = connect()
            try:
                if args.commande == "applied":
                    for nom, empreinte in appliquees_avec_empreintes(conn):
                        print(f"{nom} {empreinte}")
                elif args.commande == "empreinte-catalogue":
                    print(empreinte_catalogue(conn))
                elif args.commande == "role-existe":
                    print("oui" if role_existe(conn, args.role) else "non")
                elif args.commande == "dependances-externes":
                    print(dependances_externes(conn, args.schema))
                else:
                    for relation in droits_du_role(conn, args.role):
                        print(relation)
            finally:
                conn.close()
            return 0
        if args.commande == "verifier-liste-interdite":
            expected = lire_liste_interdite(repli_par_defaut=True)
            conn = connect(copy_only=True)
            try:
                results = check_forbidden_lists(conn, expected)
            except psycopg.Error:
                raise ErreurBase("Listes des projets interdits illisibles dans la base.") from None
            finally:
                conn.close()
            for schema, found, wanted, identical in results:
                print(f"{schema}.forbidden_projects : {found} ligne(s), {wanted} au réglage, {'identique' if identical else 'différente'}")
            return 0 if all(identical for *_, identical in results) else 1
        migrations = lister_migrations(dossier)
        conn = connect()
        try:
            if args.commande == "pending":
                for m in calculer_etat(conn, migrations).en_attente:
                    print(f"En attente : {m.nom}")
            elif args.commande == "migrate":
                migrer(conn, migrations, dry_run=args.dry_run, sortie=sys.stdout, exiger_liste=True, seulement=args.une)
            else:
                etat = calculer_etat(conn, migrations)
                for m in etat.appliquees:
                    print(f"Appliquée  : {m.nom}")
                for m in etat.en_attente:
                    print(f"En attente : {m.nom}")
                if not migrations:
                    print("Aucune migration.")
                attendue = version_attendue_pg_search(compose)
                roles = etat_des_roles(conn)
                extension = etat_pg_search(conn, attendue)
                for ligne in lignes_roles(roles):
                    print(ligne)
                print(ligne_extension(extension))
                problemes = sum(e.niveau == "probleme" for e in roles) + (extension.niveau == "probleme")
                print("État : aucun problème." if not problemes else f"État : {problemes} problème(s).")
                if problemes:
                    return 3
        finally:
            conn.close()
    except ErreurListeInterdite as erreur:
        print(erreur, file=sys.stderr)
        return CODE_LISTE_INTERDITE
    except ErreurNomRefuse as erreur:
        print(f"Erreur : {erreur}", file=sys.stderr)
        return 2
    except ErreurBase as erreur:
        if getattr(args, "une", None):
            raise                      # D7 : l'échec d'une migration nommée remonte tel quel (jamais confondu avec un refus de nom, code 2)
        print(f"Erreur : {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
