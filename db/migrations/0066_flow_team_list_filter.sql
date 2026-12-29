-- Schéma touché : flow (une vue redéfinie). Change jira-flow-team-list-filter (R-833). Aucune donnée écrite, aucun droit changé.
--
-- flow.v_teams (dernière définition : 0055_forbidden_project_lock.sql) ne liste plus que les équipes portant au moins un ticket stocké hors des
-- projets interdits, sorti de l'export ou non. Seul le bloc « comptes » change : la jointure garde le filtre complet du verrou mais ne retire plus
-- les tickets sortis de l'export, le compte le fait (FILTER), et HAVING écarte les équipes sans ticket conservé. Colonnes, comptes et masquage
-- (D5-a, D5-b, A1e) inchangés. Retour arrière : une migration qui reprend la définition de 0055.

SET LOCAL ROLE pmzilla_owner;

CREATE OR REPLACE VIEW flow.v_teams AS
WITH comptes AS (
    SELECT t.id, t.name, t.team_type, count(i.key) FILTER (WHERE i.out_of_export_at IS NULL) AS n
    FROM (SELECT * FROM flow.teams z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects)) t
    LEFT JOIN (SELECT * FROM flow.issue_teams z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) it ON it.team_id = t.id
    LEFT JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.key = it.issue_key
    GROUP BY t.id, t.name, t.team_type
    HAVING count(i.key) >= 1
),
statuts AS (       -- D5-a : les cellules de flow.v_team_status de chaque équipe (première équipe du ticket)
    SELECT g.team_id, count(*) FILTER (WHERE g.c < 5) AS k, coalesce(sum(g.c) FILTER (WHERE g.c >= 5), 0) AS visibles
    FROM (SELECT i.team_id, i.type, i.status_category, i.status, count(*) AS c
          FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
          WHERE i.out_of_export_at IS NULL AND i.team_id IS NOT NULL
          GROUP BY 1, 2, 3, 4) g
    GROUP BY g.team_id
),
ids_bruts AS (
    SELECT e.element ->> 'name' AS team, e.element ->> 'jira_team_id' AS jira_team_id, count(DISTINCT dernier.issue_key) AS n
    FROM (
        SELECT DISTINCT ON (s.issue_key) s.issue_key, s.teams
        FROM (SELECT * FROM flow.raw_issue_snapshots z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) s
        JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.key = s.issue_key AND i.out_of_export_at IS NULL
        ORDER BY s.issue_key, s.run_id DESC
    ) dernier
    CROSS JOIN LATERAL jsonb_array_elements(dernier.teams) AS e(element)
    WHERE e.element ->> 'jira_team_id' IS NOT NULL
    GROUP BY 1, 2
),
famille AS (       -- D5-b et A1e : les identifiants du même nom, avec le compte brut du nom ; k0 identifiants masqués, v visibles
    SELECT c.name AS team, c.n AS total,
           count(*) FILTER (WHERE b.n < 5) AS k0,
           count(*) FILTER (WHERE b.n >= 5) AS v,
           coalesce(sum(b.n) FILTER (WHERE b.n >= 5), 0) AS visibles
    FROM comptes c
    JOIN ids_bruts b ON b.team = c.name
    GROUP BY c.name, c.n
)
SELECT c.name AS team, c.team_type,
       CASE WHEN c.n < 5 THEN NULL
            WHEN s.k >= 1 AND c.n - s.visibles <= s.k THEN NULL                                    -- D5-a : une cellule de statut serait épinglée
            WHEN f.k0 = 0 AND abs(f.visibles - c.n) BETWEEN 1 AND 4 THEN NULL                        -- D5-b : écart de 1 à 4 avec les identifiants
            WHEN f.team IS NOT NULL AND c.n - (f.k0 + f.v) < 5 THEN NULL                             -- A1e : le compte moins la somme des bornes basses (1 par identifiant) sous 5
            ELSE c.n END AS tickets
FROM comptes c
LEFT JOIN statuts s ON s.team_id = c.id
LEFT JOIN famille f ON f.team = c.name;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
