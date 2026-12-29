"""Lignes du projet interdit fictif SUPX plantées dans le jeu synthétique de Mothra (change jira-flow-forbidden-project-lock, tâche 1.8 ;
spec mothra-server « No row of a forbidden project reaches the API »).

    uv run --with "psycopg[binary]" python tests/mothra_donnees/supx.py

À lancer APRÈS tests/mothra_donnees/jeu_synthetique.py (ou tranche1.py) sur la base jetable : le chargeur du jeu refuse une base qui porte une clé
hors SYN-%, donc ces lignes ne sont jamais écrites par lui. Même garde que lui (DBTEST_PORT posé par tools/dbtest.sh, base jetable reconnue,
sinon code 2 et « jeu synthétique : base jetable absente », sans connexion). Écrit sous le rôle d'import (pmzilla_flow, une transaction) :
douze tickets SUPX-n dans l'équipe de la première ligne du jeu, leurs transitions, des liens entre eux, un lien d'un ticket du jeu vers
SUPX-4 et un ticket du jeu dont le parent est SUPX-2. Les lignes de chaque ticket SUPX reprennent l'équipe, le type et le statut d'un ticket du
jeu : une fuite changerait des comptes et leur masquage.
Puis une équipe fictive « Équipe SUPX » et douze autres tickets SUPX qu'elle seule porte, sans transition ni lien (change
jira-flow-team-list-filter, R-833) : elle ne doit apparaître nulle part. `planter` rend le total des deux plantations. Aucune donnée réelle.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
MESSAGE_REFUS = "jeu synthétique : base jetable absente"
ROLE_IMPORT = "pmzilla_flow"
PROJET = "SUPX"
EQUIPE_INTERDITE = "Équipe SUPX"      # fictive : ses seuls tickets sont des SUPX (change jira-flow-team-list-filter, R-833)
TICKETS_EQUIPE_INTERDITE = 12


def planter(conn) -> int:
    """Écrit les lignes SUPX en une transaction (connexion hors autocommit) ; rend le nombre de tickets SUPX."""
    with conn.transaction():
        conn.execute(f"SET LOCAL ROLE {ROLE_IMPORT}")
        modeles = conn.execute(
            "SELECT type, status, status_category, created_at, resolved_at, resolution, status_category_changed_at, story_points, updated_at, "
            "team_id FROM flow.issues WHERE key LIKE 'SYN-%' ORDER BY key LIMIT 12").fetchall()
        for i, (typ, statut, categorie, cree, resolu, resolution, debut, points, maj, equipe) in enumerate(modeles, start=1):
            cle = f"{PROJET}-{i}"
            conn.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, resolved_at, resolution, "
                         "status_category_changed_at, story_points, updated_at, team_id, parent_key) VALUES (" + ", ".join(["%s"] * 12) + ", %s)",
                         (cle, PROJET, typ, statut, categorie, cree, resolu, resolution, debut, points, maj, equipe, f"{PROJET}-2"))
            if equipe is not None:
                conn.execute("INSERT INTO flow.issue_teams (issue_key, team_id, position) VALUES (%s, %s, 1)", (cle, equipe))
            conn.execute("INSERT INTO flow.transitions (issue_key, transitioned_at, from_status, to_status) VALUES (%s, %s, 'Open', %s)",
                         (cle, cree, statut))
        conn.execute("INSERT INTO flow.links (source_key, target_key, link_type, direction) VALUES "
                     "(%s, %s, 'Blocks', 'outward'), ('SYN-1', %s, 'Blocks', 'outward'), (%s, 'SYN-2', 'Blocks', 'outward')",
                     (f"{PROJET}-5", f"{PROJET}-6", f"{PROJET}-4", f"{PROJET}-7"))
        conn.execute("UPDATE flow.issues SET parent_key = %s WHERE key = 'SYN-3'", (f"{PROJET}-2",))
        interdite = conn.execute("INSERT INTO flow.teams (name) VALUES (%s) RETURNING id", (EQUIPE_INTERDITE,)).fetchone()[0]
        for i in range(len(modeles) + 1, len(modeles) + TICKETS_EQUIPE_INTERDITE + 1):
            cle = f"{PROJET}-{i}"
            conn.execute("INSERT INTO flow.issues (key, project, type, status, status_category, created_at, updated_at, team_id) "
                         "VALUES (%s, %s, 'Story', 'Open', 'To Do', now(), now(), %s)", (cle, PROJET, interdite))
            conn.execute("INSERT INTO flow.issue_teams (issue_key, team_id, position) VALUES (%s, %s, 1)", (cle, interdite))
    return len(modeles) + TICKETS_EQUIPE_INTERDITE


def main(argv: list[str] | None = None, env=None, connecter=None) -> int:
    env = os.environ if env is None else env
    if not env.get("DBTEST_PORT"):
        print(MESSAGE_REFUS, file=sys.stderr)
        return 2
    sys.path.insert(0, str(RACINE / "tests" / "db"))
    import garde_base_jetable as garde  # noqa: E402
    db = garde.db
    connecter = db.connect if connecter is None else connecter
    if not garde.base_jetable_disponible(env, connecter):
        print(MESSAGE_REFUS, file=sys.stderr)
        return 2
    port = env["DBTEST_PORT"]
    adresse = env.get(db.VARIABLE_URL) or f"postgresql://postgres@127.0.0.1:{port}/pmzilla"
    conn = connecter(adresse, password=env.get(db.VARIABLE_MOT_DE_PASSE))
    try:
        nombre = planter(conn)
    finally:
        conn.close()
    print(f"projet interdit fictif : {nombre} tickets plantés (base jetable, port {port})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
