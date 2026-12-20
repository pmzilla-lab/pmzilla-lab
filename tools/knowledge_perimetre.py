"""Périmètre d'un rôle de lecture seule de knowledge : la liste de ses droits hors de ce périmètre (design A10 du change
posture-evals-session-pass, R-20261118-35).

Pour une connexion et un rôle, `droits_hors_perimetre` interroge le catalogue avec les fonctions has_*_privilege de PostgreSQL, qui
comptent les droits de PUBLIC et ceux hérités, et rend la liste des droits hors périmètre, vide si le rôle est dans son périmètre :

- tout droit sur une relation (table, vue, séquence, colonne) des schémas flow, quality, mothra et cases, et sur une fonction qui
  n'appartient à aucune extension (hors schémas système et knowledge) ;
- USAGE sur un schéma autre que knowledge et les schémas d'extension (public, pdb, paradedb) ; CREATE sur un schéma ;
- CREATE ou TEMPORARY sur la base ;
- écriture (INSERT, UPDATE, DELETE, TRUNCATE, MAINTAIN, USAGE ou UPDATE de séquence) dans knowledge ;
- appartenance à un autre rôle, superutilisateur, createdb, createrole, replication, bypassrls.

Chaque élément de la liste est un libellé de type (catégorie, schéma du projet ou « autre », droit) : jamais le nom d'un objet. Le
module n'écrit rien et n'imprime rien ; l'appelant n'affiche que le compte (A9).
"""
from __future__ import annotations

SCHEMAS_INTERDITS = ("flow", "quality", "mothra", "cases")
SCHEMA_PERMIS = "knowledge"
SCHEMAS_USAGE_PERMIS = frozenset({SCHEMA_PERMIS, "public", "pdb", "paradedb"})
SCHEMAS_DU_PROJET = frozenset(SCHEMAS_INTERDITS) | {SCHEMA_PERMIS}

DROITS_TABLE = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN")
DROITS_SEQUENCE = ("USAGE", "SELECT", "UPDATE")
DROITS_COLONNE = ("SELECT", "INSERT", "UPDATE", "REFERENCES")
ECRITURE_TABLE = ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "MAINTAIN")
ECRITURE_SEQUENCE = ("USAGE", "UPDATE")
ECRITURE_COLONNE = ("INSERT", "UPDATE")
ATTRIBUTS = ("rolsuper", "rolcreatedb", "rolcreaterole", "rolreplication", "rolbypassrls")

_TABLES = "('r', 'p', 'v', 'm', 'f')"
_NON_SYSTEME = "left(n.nspname, 3) <> 'pg_' AND n.nspname <> 'information_schema'"


def _schema_affichable(schema: str) -> str:
    """Un schéma du projet porte son nom ; tout autre est écrit « autre » (aucun nom d'un autre schéma)."""
    return schema if schema in SCHEMAS_DU_PROJET else "autre"


def _relations(conn, role, schemas, genre, fonction, droits, colonnes=False):
    """Libellés (genre, schéma, droit) des droits de `role` sur les relations des `schemas` ; jamais le nom de la relation."""
    sortie = set()
    if colonnes:
        requete = (f"SELECT DISTINCT n.nspname, p.priv FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                   f"CROSS JOIN unnest(%s::text[]) AS p(priv) WHERE n.nspname = ANY(%s) AND c.relkind IN {_TABLES} "
                   f"AND has_any_column_privilege(%s::name, c.oid, p.priv) AND NOT has_table_privilege(%s::name, c.oid, p.priv)")
        parametres = (list(droits), list(schemas), role, role)
    else:
        types = _TABLES if fonction == "has_table_privilege" else "('S')"
        requete = (f"SELECT DISTINCT n.nspname, p.priv FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                   f"CROSS JOIN unnest(%s::text[]) AS p(priv) WHERE n.nspname = ANY(%s) AND c.relkind IN {types} "
                   f"AND {fonction}(%s::name, c.oid, p.priv)")
        parametres = (list(droits), list(schemas), role)
    for schema, droit in conn.execute(requete, parametres).fetchall():
        sortie.add(f"{genre} {_schema_affichable(schema)} {droit}")
    return sortie


def droits_hors_perimetre(conn, role: str) -> list[str]:
    """Liste triée des droits de `role` hors du périmètre de lecture de knowledge ; vide si le rôle n'en a aucun.

    `conn` est une connexion psycopg qui lit le catalogue (pg_roles, pg_class, pg_proc, pg_namespace, pg_auth_members). Lève
    ValueError si le rôle n'existe pas."""
    attributs = conn.execute("SELECT oid, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls FROM pg_roles "
                             "WHERE rolname = %s", (role,)).fetchone()
    if attributs is None:
        raise ValueError("rôle inconnu")
    oid_role = attributs[0]
    rendu: set[str] = set()

    for nom, valeur in zip(ATTRIBUTS, attributs[1:]):
        if valeur:
            rendu.add(f"attribut {nom}")
    if conn.execute("SELECT count(*) FROM pg_auth_members WHERE member = %s", (oid_role,)).fetchone()[0]:
        rendu.add("appartenance a un autre role")

    # Objets des schémas interdits : tout droit.
    rendu |= _relations(conn, role, SCHEMAS_INTERDITS, "relation", "has_table_privilege", DROITS_TABLE)
    rendu |= _relations(conn, role, SCHEMAS_INTERDITS, "sequence", "has_sequence_privilege", DROITS_SEQUENCE)
    rendu |= _relations(conn, role, SCHEMAS_INTERDITS, "colonne", "has_table_privilege", DROITS_COLONNE, colonnes=True)

    # Dans knowledge : l'écriture seulement.
    rendu |= _relations(conn, role, (SCHEMA_PERMIS,), "ecriture", "has_table_privilege", ECRITURE_TABLE)
    rendu |= _relations(conn, role, (SCHEMA_PERMIS,), "ecriture sequence", "has_sequence_privilege", ECRITURE_SEQUENCE)
    rendu |= _relations(conn, role, (SCHEMA_PERMIS,), "ecriture colonne", "has_table_privilege", ECRITURE_COLONNE, colonnes=True)

    # Fonctions qui n'appartiennent à aucune extension, hors schémas système et knowledge.
    for (schema,) in conn.execute(
            f"SELECT DISTINCT n.nspname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            f"WHERE {_NON_SYSTEME} AND n.nspname <> %s "
            f"AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_proc'::regclass AND d.objid = p.oid AND d.deptype = 'e') "
            f"AND has_function_privilege(%s::name, p.oid, 'EXECUTE')", (SCHEMA_PERMIS, role)).fetchall():
        rendu.add(f"fonction {_schema_affichable(schema)} EXECUTE")

    # Schémas : USAGE au-delà de knowledge et des schémas d'extension, CREATE nulle part.
    for schema, droit in conn.execute(
            f"SELECT n.nspname, p.priv FROM pg_namespace n CROSS JOIN unnest(ARRAY['USAGE', 'CREATE']) AS p(priv) "
            f"WHERE {_NON_SYSTEME} AND has_schema_privilege(%s::name, n.oid, p.priv)", (role,)).fetchall():
        if droit == "CREATE" or schema not in SCHEMAS_USAGE_PERMIS:
            rendu.add(f"schema {_schema_affichable(schema)} {droit}")

    # Base : ni CREATE ni TEMPORARY.
    for droit in ("CREATE", "TEMPORARY"):
        if conn.execute("SELECT has_database_privilege(%s::name, current_database()::text, %s::text)", (role, droit)).fetchone()[0]:
            rendu.add(f"base {droit}")

    return sorted(rendu)
