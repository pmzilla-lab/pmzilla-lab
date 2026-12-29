#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "psycopg[binary]"]
# ///
"""
PMZilla Lab : relevé de forme de la base réelle (change guard-delegation-colima-pinned-shape, tâche 2.3, design D6).

    uv run tools/releve_forme.py forme-exemple       forme du manuel (le nom est celui d'un relevé de tools/releves_forme.txt) ; lancé par gestes.sh releve-forme depuis la copie épinglée, jamais en direct par une session

Pour chaque table ou vue d'un relevé nommé de tools/releves_forme.txt : son nom, les noms et types de ses champs et un compte des lignes masqué sous 5 (« masqué »), jamais une
valeur ni une ligne. Chaque compte exclut les lignes des projets interdits par le chemin de filtre de la table (colonne de projet, ou jointure vers une table qui en porte une) ; une
table sans chemin de filtre est refusée. Une table lue par une vue de la base, directement ou par une autre vue, n'a aucun compte (masquage complémentaire : « compte non publié :
table lue par une vue ») ; la dépendance est lue dans le catalogue au moment du relevé, et une dépendance illisible compte comme présente.

La connexion passe par tools/db.py (`connect` : l'adresse, ses contrôles de boucle locale, la lecture du mot de passe dans le Trousseau) sous le rôle pmzilla_releve_ro, qui n'a que
SELECT sur les relations de la liste (migration 0057). La transaction est en lecture seule : seconde couche, le rôle est la garantie. Les projets interdits viennent des réglages de flux.

Codes : 0 fait ; 20 liste des projets interdits illisible (absente, vide ou illisible) ; 21 table sans filtre du projet interdit ; 22 connexion, requête ou relevé en échec ; 2 usage.
Rien n'est imprimé sur la sortie standard quand le code n'est pas 0. Aucune ligne ne reprend un mot de passe, une adresse ou une valeur lue.
Remplace : rien. Retrait : avec le relevé de forme.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import db
import flux_config

ROLE = "pmzilla_releve_ro"
SEUIL = 5
BORNE_LISTE_INTERDITS = "liste des projets interdits illisible"
BORNE_SANS_FILTRE = "table sans filtre du projet interdit"
CODE_LISTE_INTERDITS, CODE_SANS_FILTRE, CODE_ECHEC, CODE_USAGE = 20, 21, 22, 2
IDENTIFIANT = re.compile(r"[a-z_][a-z0-9_]*")
NOM = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FILTRE_COLONNE = re.compile(r"colonne:([a-z_][a-z0-9_]*)")
FILTRE_JOINTURE = re.compile(r"jointure:([a-z_][a-z0-9_]*)=([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*):([a-z_][a-z0-9_]*)")
TEXTE_VUE = "compte non publié : table lue par une vue"
TEXTE_MASQUE = "masqué"


class Refus(Exception):
    """Le relevé est refusé ; `borne` est le mot de la table D2b. Aucune ligne n'est rendue."""

    def __init__(self, borne: str):
        super().__init__(borne)
        self.borne = borne


def lignes_du_releve(liste: str, nom: str) -> list[tuple[str, str, str]]:
    """(schéma, table, filtre) des lignes du relevé nommé. Les champs sont séparés par des tabulations ; une ligne mal formée est une erreur (code 22)."""
    trouvees = []
    for ligne in liste.splitlines():
        if not ligne.strip() or ligne.startswith("#"):
            continue
        champs = ligne.split("\t")
        if len(champs) != 5:
            raise ValueError("ligne de la liste mal formée")
        if champs[0] == nom:
            trouvees.append((champs[2], champs[3], champs[4]))
    if not trouvees:
        raise ValueError("relevé absent de la liste")
    return trouvees


def _identifiant(valeur: str) -> str:
    if not IDENTIFIANT.fullmatch(valeur):
        raise ValueError("identifiant refusé")
    return valeur


def _filtre(texte: str):
    """('colonne', col) ou ('jointure', col, table, cle, col_projet) ; Refus quand la table n'a pas de chemin de filtre."""
    m = FILTRE_COLONNE.fullmatch(texte)
    if m:
        return ("colonne", m.group(1))
    m = FILTRE_JOINTURE.fullmatch(texte)
    if m:
        return ("jointure",) + m.groups()
    raise Refus(BORNE_SANS_FILTRE)


def _interdits(interdits) -> list[str]:
    propres = [p.strip().casefold() for p in (interdits or ()) if isinstance(p, str) and p.strip()]
    if not propres:
        raise Refus(BORNE_LISTE_INTERDITS)
    return propres


def _champs(conn, schema: str, table: str) -> list[tuple[str, str]]:
    lignes = conn.execute(
        "SELECT a.attname, format_type(a.atttypid, a.atttypmod) FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relname = %s AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum",
        (schema, table)).fetchall()
    if not lignes:
        raise ValueError("relation absente")
    return [(str(nom), str(genre)) for nom, genre in lignes]


def _lue_par_une_vue(conn, schema: str, table: str) -> bool:
    """Vrai quand une vue (ou une vue matérialisée) lit la relation, ou quand la dépendance ne se lit pas (elle compte alors comme présente). Une vue qui en lit une autre lit,
    au bas de la chaîne, la table : la lecture directe suffit à la voir."""
    try:
        ligne = conn.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_depend d JOIN pg_rewrite r ON r.oid = d.objid JOIN pg_class v ON v.oid = r.ev_class "
            "JOIN pg_class t ON t.oid = d.refobjid JOIN pg_namespace n ON n.oid = t.relnamespace "
            "WHERE d.classid = 'pg_rewrite'::regclass AND d.refclassid = 'pg_class'::regclass AND n.nspname = %s AND t.relname = %s "
            "AND v.oid <> t.oid AND v.relkind IN ('v', 'm'))", (schema, table)).fetchone()
        return bool(ligne[0])
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        return True


def _colonne_existe(champs: list[tuple[str, str]], colonne: str) -> bool:
    return any(nom == colonne for nom, _ in champs)


def _compte(conn, schema: str, table: str, filtre, champs, interdits: list[str]) -> int:
    sql = db.psycopg.sql
    cible = sql.SQL("{}.{}").format(sql.Identifier(schema), sql.Identifier(table))
    if filtre[0] == "colonne":
        if not _colonne_existe(champs, filtre[1]):
            raise Refus(BORNE_SANS_FILTRE)       # la colonne de projet déclarée n'existe pas : pas de filtre réel, jamais un compte non filtré
        requete = sql.SQL("SELECT count(*) FROM {} AS t WHERE lower(btrim(t.{}::text)) <> ALL (%s)").format(cible, sql.Identifier(filtre[1]))
    else:
        _, colonne, table_pere, cle, colonne_projet = filtre
        champs_pere = _champs(conn, schema, table_pere)
        if not (_colonne_existe(champs, colonne) and _colonne_existe(champs_pere, cle) and _colonne_existe(champs_pere, colonne_projet)):
            raise Refus(BORNE_SANS_FILTRE)
        pere = sql.SQL("{}.{}").format(sql.Identifier(schema), sql.Identifier(table_pere))
        requete = sql.SQL("SELECT count(*) FROM {} AS t JOIN {} AS p ON p.{} = t.{} WHERE lower(btrim(p.{}::text)) <> ALL (%s)").format(
            cible, pere, sql.Identifier(cle), sql.Identifier(colonne), sql.Identifier(colonne_projet))
    return int(conn.execute(requete, (interdits,)).fetchone()[0])


def relever(conn, nom: str, liste: str, interdits) -> list[str]:
    """Les lignes imprimables du relevé nommé (noms, champs, types, compte masqué) ; Refus (attribut borne) sans aucune ligne quand un chemin de filtre manque ou quand la liste des
    projets interdits est absente, vide ou illisible. Un projet NULL n'est jamais compté : le filtre est fermé. Ni valeur ni ligne n'est lue."""
    elements = lignes_du_releve(liste, nom)
    bas = _interdits(interdits)
    filtres = [_filtre(f) for _, _, f in elements]          # tous les chemins sont jugés avant la première requête
    lignes = []
    for (schema, table, _), filtre in zip(elements, filtres):
        schema, table = _identifiant(schema), _identifiant(table)
        champs = _champs(conn, schema, table)
        decrit = ", ".join(f"{n}:{t}" for n, t in champs)
        if _lue_par_une_vue(conn, schema, table):
            compte = TEXTE_VUE
        else:
            n = _compte(conn, schema, table, filtre, champs, bas)
            compte = f"compte {n}" if n >= SEUIL else f"compte {TEXTE_MASQUE}"
        lignes.append(f"table {schema}.{table} : champs {decrit} ; {compte}")
    return lignes


def _url_du_role() -> str:
    """L'adresse par défaut de tools/db.py, sous le rôle de lecture : le mot de passe n'est jamais dans l'adresse (verifier_url le refuse)."""
    adresse = db.url_par_defaut()
    return adresse.replace("//postgres@", f"//{ROLE}@", 1)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or not NOM.fullmatch(argv[0]):
        return CODE_USAGE
    nom = argv[0]
    try:
        liste = (Path(__file__).resolve().parent / "releves_forme.txt").read_text(encoding="utf-8")
        interdits = flux_config.forbidden_from_file(flux_config.settings_path())
        if not interdits:
            return CODE_LISTE_INTERDITS
        lignes_du_releve(liste, nom)
        conn = db.connect(_url_du_role(), password=db.lire_mot_de_passe(None, ROLE))
        try:
            conn.read_only = True
            lignes = relever(conn, nom, liste, interdits)
        finally:
            conn.close()
    except Refus as refus:
        return CODE_LISTE_INTERDITS if refus.borne == BORNE_LISTE_INTERDITS else CODE_SANS_FILTRE
    except BaseException:                                   # aucun détail : il pourrait porter une adresse ou un mot de passe
        return CODE_ECHEC
    print("\n".join(lignes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
