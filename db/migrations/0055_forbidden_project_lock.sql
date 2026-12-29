-- Schéma touché : flow et quality (deux tables de listes, droits, vues redéfinies). Change jira-flow-forbidden-project-lock, conception D3, D4 et D5 ;
-- constat H-04 (R-20261207-86 à -99). Aucune donnée écrite par ce fichier : il ne contient ni DELETE, ni UPDATE, ni TRUNCATE, ni INSERT, ni valeur de liste.
--
-- Les listes (une colonne `project`) sont remplies par l'exécuteur de migrations (tools/db.py) dans la transaction de cette migration, à partir du réglage
-- forbidden_projects des réglages de flux, puis remplacées en entier par l'import (flow) et par la collecte de la qualité (quality) dans la transaction de leur
-- passage. Une liste absente, vide ou illisible arrête l'exécuteur (code 6) avant que cette migration soit appliquée.
--
-- Vues : chaque vue lue par un rôle de vues (flow : pmzilla_flow_views et pmzilla_mothra_views ; quality : pmzilla_quality_views), sauf celles qui lisent les
-- agrégats stockés (flow.v_version_quality_photo, hors du verrou : conception, Non-Goals), est redéfinie par CREATE OR REPLACE VIEW avec le texte de sa dernière
-- définition, lu tel quel : seuls changent (1) chaque lecture d'une table qui porte une clé ou un projet de ticket, remplacée par la même table privée des lignes
-- d'un projet interdit (la règle de D1 : le projet, ou le préfixe de la clé avant le dernier « - » et ses chiffres, égale une clé de la liste, casse ignorée ; un lien
-- est écarté dès qu'un de ses deux bouts est interdit) et (2) la condition EXISTS sur la liste, dans chacune de ces tables privées, qui rend zéro ligne quand la liste est vide (échec fermé, D4). Le masquage de chaque vue
-- (seuils, masquage complémentaire, fonctions de masquage, déclarations BORNES des migrations 0016, 0022, 0029, 0030, 0035 à 0050) est celui de sa dernière définition,
-- inchangé : aucune fonction n'est touchée ; seuls les tests de contrat des vues et de l'année sans fuite lisent la dernière définition de chaque vue (donc celle d'ici) ;
-- les autres tests statiques du masquage retrouvent leur migration par suffixe et lisent les définitions antérieures.
-- Aucune vue n'expose une clé de parent : l'étiquette neutre « out-of-scope » de D10 n'a pas de colonne où s'écrire pour l'instant.
--
-- Droits : CREATE OR REPLACE VIEW conserve les droits SELECT des vues. Les listes : retirés d'abord (les droits par défaut des schémas s'appliquent à toute nouvelle
-- table), puis SELECT, INSERT et DELETE au seul rôle d'écriture du schéma ; aucun rôle des vues, aucun rôle en lecture seule, PUBLIC non plus (les vues lisent la
-- liste sous les droits de leur propriétaire).
-- Remplace : rien (listes neuves) ; les définitions des vues ci-dessous, reprises à l'identique hors les deux changements dits. Retrait : permanent tant qu'une vue
-- lit des lignes de tickets ; la dernière définition de chaque vue reste ici tant qu'aucune migration ne la remplace.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE flow.forbidden_projects (
    project text PRIMARY KEY CHECK (btrim(project) <> '')
);
CREATE UNIQUE INDEX forbidden_projects_folded ON flow.forbidden_projects (lower(btrim(project)));

CREATE TABLE quality.forbidden_projects (
    project text PRIMARY KEY CHECK (btrim(project) <> '')
);
CREATE UNIQUE INDEX quality_forbidden_projects_folded ON quality.forbidden_projects (lower(btrim(project)));

-- flow.v_team_status (dernière définition : 0008_flow_gdpr.sql)
CREATE OR REPLACE VIEW flow.v_team_status AS
SELECT coalesce(t.name, '(sans équipe)') AS team, i.type, i.status_category, i.status,
       flow.mask_count(count(*)) AS tickets
FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i LEFT JOIN flow.teams t ON t.id = i.team_id
WHERE i.out_of_export_at IS NULL
GROUP BY 1, 2, 3, 4;

-- flow.v_team_weekly_resolved (dernière définition : 0030_flow_t3_withheld.sql)
CREATE OR REPLACE VIEW flow.v_team_weekly_resolved AS
SELECT coalesce(t.name, '(sans équipe)') AS team, i.type,
       (date_trunc('week', i.resolved_at AT TIME ZONE 'UTC'))::date AS week_start,
       flow.mask_count(count(*)) AS tickets
FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i LEFT JOIN flow.teams t ON t.id = i.team_id
WHERE i.resolved_at IS NOT NULL AND i.out_of_export_at IS NULL
  AND NOT (lower(i.type) IN ('story', 'task')            -- règle (a) : les lignes Story et Task d'un trimestre retiré sont absentes
           AND EXISTS (SELECT 1 FROM flow.v_t3_withheld w
                       WHERE w.team = t.name
                         AND (date_trunc('week', i.resolved_at AT TIME ZONE 'UTC'))::date + 7 > w.quarter_start
                         AND (date_trunc('week', i.resolved_at AT TIME ZONE 'UTC'))::date < (w.quarter_start + interval '3 months')::date))
GROUP BY 1, 2, 3;

-- flow.v_team_open_age (dernière définition : 0008_flow_gdpr.sql)
CREATE OR REPLACE VIEW flow.v_team_open_age AS
SELECT team, status_category, age_bucket, flow.mask_count(count(*)) AS tickets
FROM (
    SELECT coalesce(t.name, '(sans équipe)') AS team, i.status_category,
           CASE WHEN now() - i.created_at < interval '8 days'  THEN '0-7 j'
                WHEN now() - i.created_at < interval '31 days' THEN '8-30 j'
                WHEN now() - i.created_at < interval '91 days' THEN '31-90 j'
                ELSE '91 j et plus' END AS age_bucket
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i LEFT JOIN flow.teams t ON t.id = i.team_id
    WHERE i.resolved_at IS NULL AND i.out_of_export_at IS NULL
) ouverts
GROUP BY 1, 2, 3;

-- flow.v_team_dependencies (dernière définition : 0008_flow_gdpr.sql)
CREATE OR REPLACE VIEW flow.v_team_dependencies AS
SELECT coalesce(ts.name, '(sans équipe)') AS source_team, coalesce(tt.name, '(sans équipe)') AS target_team,
       l.link_type, flow.mask_count(count(*)) AS links
FROM (SELECT * FROM flow.links z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.source_key, '-[0-9]+$', '')), lower(regexp_replace(z.target_key, '-[0-9]+$', ''))))) l
JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) s ON s.key = l.source_key AND s.out_of_export_at IS NULL
LEFT JOIN flow.teams ts ON ts.id = s.team_id
LEFT JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) d ON d.key = l.target_key AND d.out_of_export_at IS NULL
LEFT JOIN flow.teams tt ON tt.id = d.team_id
GROUP BY 1, 2, 3;

-- flow.v_team_tickets_seen (dernière définition : 0013_flow_team_tickets_seen.sql)
CREATE OR REPLACE VIEW flow.v_team_tickets_seen AS
SELECT t.id AS team_id, t.name AS team_name, count(*) AS tickets
FROM (SELECT * FROM flow.issue_teams z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) it
JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.key = it.issue_key AND i.out_of_export_at IS NULL
JOIN flow.teams t ON t.id = it.team_id
GROUP BY t.id, t.name;

-- flow.v_teams (dernière définition : 0044_flow_masquage_d2_a1n.sql)
CREATE OR REPLACE VIEW flow.v_teams AS
WITH comptes AS (
    SELECT t.id, t.name, t.team_type, count(i.key) AS n
    FROM (SELECT * FROM flow.teams z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects)) t
    LEFT JOIN (SELECT * FROM flow.issue_teams z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) it ON it.team_id = t.id
    LEFT JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.key = it.issue_key AND i.out_of_export_at IS NULL
    GROUP BY t.id, t.name, t.team_type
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

-- flow.v_team_jira_ids (dernière définition : 0044_flow_masquage_d2_a1n.sql)
CREATE OR REPLACE VIEW flow.v_team_jira_ids AS
WITH ids_bruts AS (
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
famille AS (
    SELECT b.team,
           count(*) FILTER (WHERE b.n < 5) AS k0,
           count(*) FILTER (WHERE b.n >= 5) AS v,
           coalesce(sum(b.n) FILTER (WHERE b.n >= 5), 0) AS visibles
    FROM ids_bruts b
    GROUP BY b.team
),
noms_visibles AS ( -- les noms dont la vue des noms publie le compte (celle-ci applique D5-a, D5-b, A1e et le compte sous 5) ; les autres sont masqués
    SELECT vt.team, vt.tickets AS total FROM flow.v_teams vt WHERE vt.tickets IS NOT NULL
),
decision AS (      -- A1 sur « compte = somme des identifiants » : k0 termes masqués (bornes [1, 4]), les identifiants publiés pesant leur somme ; relation impossible : rien de plus
    SELECT f.team,
           CASE WHEN f.k0 >= 1 AND nv.total - f.visibles BETWEEN f.k0 AND 4 * f.k0
                THEN NOT (flow.d2_a1n(nv.total, ARRAY[f.visibles::bigint] || array_fill(NULL::bigint, ARRAY[f.k0::integer]),
                                      ARRAY[true] || array_fill(false, ARRAY[f.k0::integer]),
                                      ARRAY[0::bigint] || array_fill(1::bigint, ARRAY[f.k0::integer]),
                                      ARRAY[NULL::bigint] || array_fill(4::bigint, ARRAY[f.k0::integer]), 5))[1]
                ELSE false END AS tout_masque
    FROM famille f
    JOIN noms_visibles nv ON nv.team = f.team
),
lignes AS (
    SELECT b.team, b.jira_team_id, b.n,
           (nv.team IS NULL) AS masque_avant,         -- m1, 5.11 option A élargie : le compte du nom est masqué, TOUS ses identifiants visibles le sont aussi
           coalesce(d.tout_masque, false) AS tout_masque
    FROM ids_bruts b
    LEFT JOIN noms_visibles nv ON nv.team = b.team
    LEFT JOIN decision d ON d.team = b.team
)
SELECT x.team, x.jira_team_id,
       CASE WHEN x.n < 5 THEN NULL
            WHEN x.masque_avant THEN NULL
            WHEN x.tout_masque THEN NULL                -- A1 : le contrôle échoue, tous les identifiants publiés du nom sont masqués
            ELSE x.n END AS tickets
FROM lignes x;

-- flow.v_team_fix_version_share (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_team_fix_version_share AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
retenus AS (
    SELECT coalesce(t.name, '(sans équipe)') AS team,
           (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_versions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) v WHERE v.issue_key = i.key AND v.kind = 'fix') AS has_fix
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    LEFT JOIN flow.teams t ON t.id = i.team_id
    WHERE i.resolved_at IS NOT NULL
      AND i.out_of_export_at IS NULL
      AND lower(i.type) <> 'epic'
),
dans_la_fenetre AS (
    SELECT r.* FROM retenus r JOIN trimestres q ON q.quarter_start = r.quarter_start
),
par_equipe AS (
    SELECT team, quarter_start, count(*) AS n,
           count(*) FILTER (WHERE has_fix) AS f,
           count(*) FILTER (WHERE NOT has_fix) AS g
    FROM dans_la_fenetre
    GROUP BY team, quarter_start
),
equipes AS (
    -- Items visibles : au moins 5, et pas le cas X10 (5 items sans aucun avec fix version : borne absente, donc « avec = 0 » se lirait).
    SELECT p.*, (p.n >= 5 AND NOT (p.n = 5 AND p.f = 0)) AS items_ok
    FROM par_equipe p
),
equipes_vis AS (
    SELECT e.*, (e.items_ok AND e.f >= 5 AND e.g >= 5) AS detail_ok, (e.items_ok AND e.g < 5) AS borne_ok
    FROM equipes e
),
produit AS (
    SELECT quarter_start, count(*) AS n,
           count(*) FILTER (WHERE has_fix) AS f,
           count(*) FILTER (WHERE NOT has_fix) AS g
    FROM dans_la_fenetre
    GROUP BY quarter_start
),
colonnes AS (       -- D3 : une cellule du produit exige toutes les cellules d'équipe de sa colonne (une ligne sans équipe en est une)
    SELECT quarter_start, bool_and(items_ok) AS tout_items, bool_and(detail_ok) AS tout_detail
    FROM equipes_vis
    GROUP BY quarter_start
)
SELECT e.team, e.quarter_start,
       CASE WHEN e.items_ok THEN e.n END AS items,
       CASE WHEN e.detail_ok THEN e.f END AS with_fix_version,
       CASE WHEN e.detail_ok THEN round(100.0 * e.f / e.n, 1) END AS share_percent,
       CASE WHEN e.borne_ok THEN e.n - 4 END AS with_fix_version_min
FROM equipes_vis e
UNION ALL
SELECT '(produit)'::text AS team, p.quarter_start,
       CASE WHEN p.n >= 5 AND u.tout_items THEN p.n END AS items,
       CASE WHEN p.n >= 5 AND p.f >= 5 AND p.g >= 5 AND u.tout_items AND u.tout_detail THEN p.f END AS with_fix_version,
       CASE WHEN p.n >= 5 AND p.f >= 5 AND p.g >= 5 AND u.tout_items AND u.tout_detail THEN round(100.0 * p.f / p.n, 1) END AS share_percent,
       NULL::bigint AS with_fix_version_min       -- jamais de borne pour le produit
FROM produit p
JOIN colonnes u ON u.quarter_start = p.quarter_start;

-- flow.v_team_fix_version_lag (dernière définition : 0044_flow_masquage_d2_a1n.sql)
CREATE OR REPLACE VIEW flow.v_team_fix_version_lag AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
items AS (
    SELECT coalesce(t.name, '(sans équipe)') AS team,
           (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start,
           CASE WHEN p.premiere IS NULL THEN 5                                       -- sans historique
                WHEN p.premiere <= i.resolved_at THEN 1                              -- avant ou à la résolution
                WHEN p.premiere <= i.resolved_at + interval '7 days' THEN 2
                WHEN p.premiere <= i.resolved_at + interval '30 days' THEN 3
                ELSE 4 END AS seau
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    LEFT JOIN flow.teams t ON t.id = i.team_id
    LEFT JOIN LATERAL (SELECT min(pv.added_at) AS premiere FROM (SELECT * FROM flow.issue_version_periods z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) pv WHERE pv.issue_key = i.key) p ON true
    WHERE i.resolved_at IS NOT NULL
      AND i.out_of_export_at IS NULL
      AND lower(i.type) <> 'epic'
      AND EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_versions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) v WHERE v.issue_key = i.key AND v.kind = 'fix')
),
dans_la_fenetre AS (
    SELECT r.* FROM items r JOIN trimestres q ON q.quarter_start = r.quarter_start
),
par_equipe AS (
    SELECT team, quarter_start, count(*) AS n,
           count(*) FILTER (WHERE seau = 1) AS b1, count(*) FILTER (WHERE seau = 2) AS b2, count(*) FILTER (WHERE seau = 3) AS b3,
           count(*) FILTER (WHERE seau = 4) AS b4, count(*) FILTER (WHERE seau = 5) AS b5
    FROM dans_la_fenetre
    GROUP BY team, quarter_start
),
part_equipe AS (
    -- Décision 1(a) du 2026-10-23 : une ligne d'équipe et de trimestre n'est montrée que si le détail de la part est visible pour la même équipe
    -- et le même trimestre, lu dans la vue de la part (D5-c au plancher) : with_fix_version est nul quand le détail est masqué.
    SELECT team, quarter_start FROM flow.v_team_fix_version_share WHERE team <> '(produit)' AND with_fix_version IS NOT NULL
),
part_produit AS (
    SELECT quarter_start FROM flow.v_team_fix_version_share WHERE team = '(produit)' AND with_fix_version IS NOT NULL
),
equipe_brut AS (
    SELECT e.team, e.quarter_start, e.n, e.b1, e.b2, e.b3, e.b4, e.b5,
           (s.team IS NOT NULL AND e.n >= 5) AS vn,       -- items visible : la part suit D5-c et le plancher ; D2 ne masque jamais les items
           (s.team IS NULL) AS d5c
    FROM par_equipe e
    LEFT JOIN part_equipe s ON s.team = e.team AND s.quarter_start = e.quarter_start
),
equipe_vis AS (
    SELECT e.team, e.quarter_start, e.n, e.b1, e.b2, e.b3, e.b4, e.b5, e.vn, e.d5c,
           r.v[1] AS v1, r.v[2] AS v2, r.v[3] AS v3, r.v[4] AS v4, r.v[5] AS v5
    FROM equipe_brut e
    CROSS JOIN LATERAL (
        SELECT CASE WHEN e.vn
                    THEN flow.d2_a1n(e.n, ARRAY[e.b1, e.b2, e.b3, e.b4, e.b5], ARRAY[e.b1 >= 5, e.b2 >= 5, e.b3 >= 5, e.b4 >= 5, e.b5 >= 5],
                                     ARRAY[0, 0, 0, 0, 0]::bigint[], ARRAY[4, 4, 4, 4, 4]::bigint[], 5)       -- A1 : tous les termes masqués quand le contrôle échoue
                    ELSE ARRAY[false, false, false, false, false] END AS v) r
),
bornes_equipe AS (       -- intervalle public de chaque cellule d'équipe, lu sur l'image seule (D19, « Scope ») ; hi NULL : sans borne haute
    SELECT e.quarter_start, c.col,
           CASE WHEN x.v THEN x.b
                WHEN e.vn AND x.k < 5 THEN greatest(0, x.s - 4 * (x.k - 1))
                ELSE 0 END AS lo,
           CASE WHEN x.v THEN x.b
                WHEN e.vn THEN CASE WHEN x.k < 5 THEN least(4, x.s) END
                WHEN e.d5c THEN NULL
                ELSE 4 END AS hi
    FROM equipe_vis e
    CROSS JOIN generate_series(1, 5) AS c(col)
    CROSS JOIN LATERAL (
        SELECT (ARRAY[e.v1, e.v2, e.v3, e.v4, e.v5])[c.col] AS v,
               (ARRAY[e.b1, e.b2, e.b3, e.b4, e.b5])[c.col] AS b,
               5 - (e.v1::integer + e.v2::integer + e.v3::integer + e.v4::integer + e.v5::integer) AS k,
               e.n - (CASE WHEN e.v1 THEN e.b1 ELSE 0 END + CASE WHEN e.v2 THEN e.b2 ELSE 0 END + CASE WHEN e.v3 THEN e.b3 ELSE 0 END
                      + CASE WHEN e.v4 THEN e.b4 ELSE 0 END + CASE WHEN e.v5 THEN e.b5 ELSE 0 END) AS s) x
),
bornes AS (
    SELECT g.quarter_start, array_agg(g.lo ORDER BY g.col) AS lo, array_agg(g.hi ORDER BY g.col) AS hi
    FROM (SELECT b.quarter_start, b.col, sum(b.lo)::bigint AS lo,
                 CASE WHEN bool_or(b.hi IS NULL) THEN NULL ELSE sum(b.hi)::bigint END AS hi       -- une équipe sans borne : la somme n'en a pas
          FROM bornes_equipe b
          GROUP BY b.quarter_start, b.col) g
    GROUP BY g.quarter_start
),
produit AS (
    SELECT quarter_start, sum(n)::bigint AS n, sum(b1)::bigint AS b1, sum(b2)::bigint AS b2, sum(b3)::bigint AS b3,
           sum(b4)::bigint AS b4, sum(b5)::bigint AS b5,
           bool_and(vn) AS tn, bool_and(v1) AS t1, bool_and(v2) AS t2, bool_and(v3) AS t3, bool_and(v4) AS t4, bool_and(v5) AS t5   -- toutes les équipes visibles
    FROM equipe_vis
    GROUP BY quarter_start
),
produit_vis AS (
    -- Décision 1(b) du 2026-10-23 (D3) : une cellule du produit n'est montrée que si la ligne du produit est visible dans la vue de la part et que
    -- TOUTES les cellules d'équipe de la même colonne le sont ; puis A1 sur les intervalles publics (colonne d'équipe toute publiée : [0, 4] ; sinon la somme des
    -- intervalles d'équipe, la borne haute bornée par les items du produit moins ses tranches publiées).
    SELECT p.quarter_start, p.n, p.b1, p.b2, p.b3, p.b4, p.b5, (g.ok AND p.tn) AS vn,
           r.v[1] AS v1, r.v[2] AS v2, r.v[3] AS v3, r.v[4] AS v4, r.v[5] AS v5
    FROM produit p
    JOIN bornes bo ON bo.quarter_start = p.quarter_start
    CROSS JOIN LATERAL (SELECT EXISTS (SELECT 1 FROM part_produit pp WHERE pp.quarter_start = p.quarter_start) AS ok) g
    CROSS JOIN LATERAL (SELECT ARRAY[p.b1 >= 5 AND p.t1, p.b2 >= 5 AND p.t2, p.b3 >= 5 AND p.t3, p.b4 >= 5 AND p.t4, p.b5 >= 5 AND p.t5] AS av) a
    CROSS JOIN LATERAL (SELECT (CASE WHEN a.av[1] THEN p.b1 ELSE 0 END + CASE WHEN a.av[2] THEN p.b2 ELSE 0 END + CASE WHEN a.av[3] THEN p.b3 ELSE 0 END
                                + CASE WHEN a.av[4] THEN p.b4 ELSE 0 END + CASE WHEN a.av[5] THEN p.b5 ELSE 0 END) AS pub) q
    CROSS JOIN LATERAL (
        SELECT CASE WHEN g.ok AND p.tn
                    THEN flow.d2_a1n(p.n, ARRAY[p.b1, p.b2, p.b3, p.b4, p.b5], a.av,
                                     ARRAY[CASE WHEN p.t1 THEN 0 ELSE bo.lo[1] END, CASE WHEN p.t2 THEN 0 ELSE bo.lo[2] END, CASE WHEN p.t3 THEN 0 ELSE bo.lo[3] END,
                                           CASE WHEN p.t4 THEN 0 ELSE bo.lo[4] END, CASE WHEN p.t5 THEN 0 ELSE bo.lo[5] END]::bigint[],
                                     ARRAY[CASE WHEN p.t1 THEN 4 WHEN bo.hi[1] IS NULL THEN p.n - q.pub ELSE least(bo.hi[1], p.n - q.pub) END,
                                           CASE WHEN p.t2 THEN 4 WHEN bo.hi[2] IS NULL THEN p.n - q.pub ELSE least(bo.hi[2], p.n - q.pub) END,
                                           CASE WHEN p.t3 THEN 4 WHEN bo.hi[3] IS NULL THEN p.n - q.pub ELSE least(bo.hi[3], p.n - q.pub) END,
                                           CASE WHEN p.t4 THEN 4 WHEN bo.hi[4] IS NULL THEN p.n - q.pub ELSE least(bo.hi[4], p.n - q.pub) END,
                                           CASE WHEN p.t5 THEN 4 WHEN bo.hi[5] IS NULL THEN p.n - q.pub ELSE least(bo.hi[5], p.n - q.pub) END]::bigint[], 5)
                    ELSE ARRAY[false, false, false, false, false] END AS v) r
)
SELECT e.team, e.quarter_start,
       CASE WHEN e.vn THEN e.n END AS items,
       CASE WHEN e.v1 THEN e.b1 END AS before_or_at_resolution,
       CASE WHEN e.v2 THEN e.b2 END AS within_7_days,
       CASE WHEN e.v3 THEN e.b3 END AS within_30_days,
       CASE WHEN e.v4 THEN e.b4 END AS later,
       CASE WHEN e.v5 THEN e.b5 END AS no_history
FROM equipe_vis e
UNION ALL
SELECT '(produit)'::text AS team, p.quarter_start,
       CASE WHEN p.vn THEN p.n END, CASE WHEN p.v1 THEN p.b1 END, CASE WHEN p.v2 THEN p.b2 END, CASE WHEN p.v3 THEN p.b3 END,
       CASE WHEN p.v4 THEN p.b4 END, CASE WHEN p.v5 THEN p.b5 END
FROM produit_vis p;

-- flow.v_team_lead_time_throughput (dernière définition : 0050_flow_annee_depuis_trimestres.sql)
CREATE OR REPLACE VIEW flow.v_team_lead_time_throughput AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
termines AS (
    SELECT i.key, t.name AS team,
           (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start,
           i.created_at, i.resolved_at,
           (SELECT min(x.transitioned_at)
              FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
              JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
             WHERE x.issue_key = i.key) AS engage_le
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN flow.teams t ON t.id = i.team_id          -- rattachement par l'équipe du ticket seulement : jamais par lien, parent ou épic
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) IN ('story', 'task')
),
mesures AS (
    SELECT d.team, d.quarter_start,
           CASE WHEN d.resolved_at >= d.created_at THEN extract(epoch FROM (d.resolved_at - d.created_at)) / 86400.0 END AS lead_days,
           CASE WHEN d.engage_le IS NOT NULL AND d.resolved_at >= d.engage_le
                THEN extract(epoch FROM (d.resolved_at - d.engage_le)) / 86400.0 END AS cycle_days,
           (d.engage_le IS NOT NULL AND d.resolved_at >= d.engage_le AND d.created_at < d.engage_le - interval '1 year') AS ancien
    FROM termines d JOIN trimestres q ON q.quarter_start = d.quarter_start
),
par_trimestre AS (
    SELECT team, quarter_start, count(*) AS n, count(lead_days) AS m, count(cycle_days) AS c,
           count(*) - count(cycle_days) AS g, count(*) FILTER (WHERE ancien) AS o,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE ancien IS NOT TRUE) AS lt_med_sans_anc,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE ancien IS NOT TRUE) AS lt_p85_sans_anc,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE ancien IS NOT TRUE) AS ct_med_sans_anc,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE ancien IS NOT TRUE) AS ct_p85_sans_anc,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days) AS lt_med, percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days) AS lt_p85,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days) AS ct_med, percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days) AS ct_p85
    FROM mesures
    GROUP BY team, quarter_start
),
affiche_1 AS (       -- cellules trimestrielles affichées, dans l'ordre de dépendance : le débit (relation T3 comprise) et le lead time d'abord
    SELECT p.*, (p.n >= 5 AND w.team IS NULL) AS d_n,
           (p.n >= 5 AND w.team IS NULL AND p.m >= 5 AND (p.n - p.m = 0 OR p.n - p.m >= 5)) AS d_m
    FROM par_trimestre p
    LEFT JOIN flow.v_t3_withheld w ON w.team = p.team AND w.quarter_start = p.quarter_start      -- débit masqué par la règle (a) ou (b) de D17
),
affiche_2 AS (       -- le cycle time : règle des paires avec le débit (g) et avec le lead time (m, c : items_ct est une partie de items_lt, T6)
    SELECT a.*, (a.d_n AND a.c >= 5 AND (a.g = 0 OR a.g >= 5) AND (NOT a.d_m OR abs(a.m - a.c) = 0 OR abs(a.m - a.c) >= 5)) AS d_c
    FROM affiche_1 a
),
affiche AS (         -- les anciens et les sans-engagement ne s'affichent que si items_ct l'est (un reste ne se montre que si la partie l'est)
    SELECT a.*,
           ((a.d_c AND (a.g >= 5 OR (a.g = 0 AND a.d_n)))
            OR (a.c = 0 AND a.g >= 5 AND a.d_n)) AS d_g,       -- sans aucun cycle time (c = 0), le débit visible donne g = n : le zéro de c se déduit, il n'a rien de petit
           (a.d_c AND (a.o = 0 OR (a.o >= 5 AND (a.c - a.o = 0 OR a.c - a.o >= 5)))) AS d_o      -- R-20261106-39 : le zéro d'items_old est montré quand items_ct l'est
    FROM affiche_2 a
),
fuites AS (       -- R-20261126-111 : un trimestre masqué d'une série masque l'année de cette série (comme le lecteur), sur les cellules affichées
    SELECT team,
           bool_or(NOT d_n) AS f_n, bool_or(NOT d_m) AS f_m,
           bool_or(NOT d_c) AS f_c, bool_or(NOT d_g) AS f_g,
           flow.fuite_serie(array_agg(o), array_agg(NOT d_o)) AS f_o,
           bool_or(NOT d_n AND n >= 5) AS f_t3,         -- revue de T3, B1 : un trimestre retiré par D17 masque toute l'année (fuite_serie n'est pas monotone)
           bool_or(NOT d_o) AS q_o                      -- R-20261106-39 : un items_old trimestriel masqué masque l'année, comme le lecteur Python et la copie TypeScript
    FROM affiche
    GROUP BY team
),
annee AS (
    SELECT team, count(*) AS n, count(lead_days) AS m, count(cycle_days) AS c, count(*) - count(cycle_days) AS g,
           count(*) FILTER (WHERE ancien) AS o,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE ancien IS NOT TRUE) AS lt_med_sans_anc,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE ancien IS NOT TRUE) AS lt_p85_sans_anc,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE ancien IS NOT TRUE) AS ct_med_sans_anc,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE ancien IS NOT TRUE) AS ct_p85_sans_anc,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days) AS lt_med, percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days) AS lt_p85,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days) AS ct_med, percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days) AS ct_p85
    FROM mesures
    GROUP BY team
)
SELECT p.team, 'quarter'::text AS period, p.quarter_start,
       flow.mask_count(CASE WHEN p.d_n THEN p.n END) AS throughput,
       flow.mask_count(CASE WHEN p.d_m THEN p.m END) AS items_lt,
       CASE WHEN p.m >= 5 THEN round(p.lt_med::numeric, 1) END AS lead_median_days,
       CASE WHEN p.m >= 5 THEN round(p.lt_p85::numeric, 1) END AS lead_p85_days,
       flow.mask_count(CASE WHEN p.d_c THEN p.c END) AS items_ct,
       CASE WHEN p.c >= 5 THEN round(p.ct_med::numeric, 1) END AS cycle_median_days,
       CASE WHEN p.c >= 5 THEN round(p.ct_p85::numeric, 1) END AS cycle_p85_days,
       flow.mask_count_zero(CASE WHEN p.d_o THEN p.o END) AS items_old,
       flow.mask_count_zero(CASE WHEN p.d_g THEN p.g END) AS items_without_commitment,
       CASE WHEN p.d_m AND p.d_o AND p.m - p.o >= 5 THEN round(p.lt_med_sans_anc::numeric, 1) END AS lead_median_days_excl_old,
       CASE WHEN p.d_m AND p.d_o AND p.m - p.o >= 5 THEN round(p.lt_p85_sans_anc::numeric, 1) END AS lead_p85_days_excl_old,
       CASE WHEN p.d_c AND p.d_o AND p.c - p.o >= 5 THEN round(p.ct_med_sans_anc::numeric, 1) END AS cycle_median_days_excl_old,
       CASE WHEN p.d_c AND p.d_o AND p.c - p.o >= 5 THEN round(p.ct_p85_sans_anc::numeric, 1) END AS cycle_p85_days_excl_old
FROM affiche p
UNION ALL
SELECT y.team, 'pooled_year'::text, NULL::date,
       CASE WHEN y.d_n THEN y.n END,
       CASE WHEN y.d_m THEN y.m END,
       CASE WHEN y.m >= 5 THEN round(y.lt_med::numeric, 1) END,
       CASE WHEN y.m >= 5 THEN round(y.lt_p85::numeric, 1) END,
       CASE WHEN y.d_c THEN y.c END,
       CASE WHEN y.c >= 5 THEN round(y.ct_med::numeric, 1) END,
       CASE WHEN y.c >= 5 THEN round(y.ct_p85::numeric, 1) END,
       CASE WHEN y.d_o THEN y.o END,
       CASE WHEN y.d_g THEN y.g END,
       CASE WHEN y.d_m AND y.d_o AND y.m - y.o >= 5 THEN round(y.lt_med_sans_anc::numeric, 1) END,
       CASE WHEN y.d_m AND y.d_o AND y.m - y.o >= 5 THEN round(y.lt_p85_sans_anc::numeric, 1) END,
       CASE WHEN y.d_c AND y.d_o AND y.c - y.o >= 5 THEN round(y.ct_med_sans_anc::numeric, 1) END,
       CASE WHEN y.d_c AND y.d_o AND y.c - y.o >= 5 THEN round(y.ct_p85_sans_anc::numeric, 1) END
FROM (
    -- année groupée (les trois trimestres montrés) : mêmes règles que les trimestres, plus l'absence de fuite par différence avec les trimestres masqués ; items_ct et les restes
    -- (g, o) exigent aussi l'absence de fuite des séries dont ils se déduisent (c = débit - g)
    SELECT a.*,
           (a.n >= 5 AND NOT f.f_n AND NOT f.f_t3) AS d_n,
           (a.m >= 5 AND NOT f.f_t3 AND NOT f.f_n AND NOT f.f_m AND (a.n - a.m = 0 OR a.n - a.m >= 5)) AS d_m,
           (a.c >= 5 AND NOT f.f_t3 AND NOT f.f_n AND NOT f.f_c AND NOT f.f_g AND (a.g = 0 OR a.g >= 5)
            AND NOT (a.m >= 5 AND NOT f.f_n AND NOT f.f_m AND (a.n - a.m = 0 OR a.n - a.m >= 5)
                     AND abs(a.m - a.c) BETWEEN 1 AND 4)) AS d_c,
           (NOT f.f_t3 AND ((a.c >= 5 AND NOT f.f_n AND NOT f.f_c AND NOT f.f_g AND (a.g = 0 OR a.g >= 5)
             AND NOT (a.m >= 5 AND NOT f.f_n AND NOT f.f_m AND (a.n - a.m = 0 OR a.n - a.m >= 5)
                      AND abs(a.m - a.c) BETWEEN 1 AND 4)
             AND (a.g >= 5 OR (a.g = 0 AND a.n >= 5 AND NOT f.f_n)))
            OR (a.c = 0 AND a.g >= 5 AND a.n >= 5 AND NOT f.f_n AND NOT f.f_g))) AS d_g,
           (a.c >= 5 AND NOT f.f_t3 AND NOT f.f_n AND NOT f.f_c AND NOT f.f_g AND (a.g = 0 OR a.g >= 5)
            AND NOT (a.m >= 5 AND NOT f.f_n AND NOT f.f_m AND (a.n - a.m = 0 OR a.n - a.m >= 5)
                     AND abs(a.m - a.c) BETWEEN 1 AND 4)
            AND NOT f.f_o AND NOT f.q_o AND (a.o = 0 OR (a.o >= 5 AND (a.c - a.o = 0 OR a.c - a.o >= 5)))) AS d_o
    FROM annee a
    JOIN fuites f ON f.team = a.team
) y;

-- flow.v_task_without_team_share (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_task_without_team_share AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
taches AS (
    SELECT (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start, (i.team_id IS NULL) AS sans_equipe
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) = 'task'
),
par_trimestre AS (
    SELECT q.quarter_start, count(*) AS n, count(*) FILTER (WHERE x.sans_equipe) AS sans, count(*) FILTER (WHERE NOT x.sans_equipe) AS avec
    FROM taches x JOIN trimestres q ON q.quarter_start = x.quarter_start
    GROUP BY q.quarter_start
)
SELECT p.quarter_start,
       flow.mask_count(p.n) AS tasks_done,
       flow.mask_count(CASE WHEN p.avec >= 5 THEN p.sans END) AS tasks_without_team,
       CASE WHEN p.sans >= 5 AND p.avec >= 5 THEN round(100.0 * p.sans / p.n, 1) END AS share_percent
FROM par_trimestre p;

-- flow.v_team_ready_queue (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_team_ready_queue AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
file_prete AS (       -- statut à la fin du trimestre : le dernier passage avant le début du trimestre suivant
    SELECT t.name AS team, q.quarter_start
    FROM trimestres q
    JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.created_at < (q.quarter_start + interval '3 months') AT TIME ZONE 'UTC'
                      AND (i.resolved_at IS NULL OR i.resolved_at >= (q.quarter_start + interval '3 months') AT TIME ZONE 'UTC')
    JOIN flow.teams t ON t.id = i.team_id
    CROSS JOIN LATERAL (
        SELECT x.to_status
        FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
        WHERE x.issue_key = i.key AND x.transitioned_at < (q.quarter_start + interval '3 months') AT TIME ZONE 'UTC'
        ORDER BY x.transitioned_at DESC
        LIMIT 1
    ) dernier
    JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(dernier.to_status)) AND s.is_ready_queue
    WHERE i.out_of_export_at IS NULL AND lower(i.type) IN ('story', 'task')
)
SELECT team, quarter_start, flow.mask_count(count(*)) AS ready
FROM file_prete
GROUP BY team, quarter_start;

-- flow.v_team_blocked_share (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_team_blocked_share AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
termines AS (
    SELECT i.key, i.team_id, t.name AS team, q.quarter_start
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN flow.teams t ON t.id = i.team_id
    JOIN trimestres q ON q.quarter_start = (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) IN ('story', 'task')
),
marques AS (
    SELECT d.team, d.quarter_start,
           EXISTS (
               SELECT 1
               FROM (SELECT * FROM flow.links z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.source_key, '-[0-9]+$', '')), lower(regexp_replace(z.target_key, '-[0-9]+$', ''))))) l
               JOIN flow.ref_blocking_link_types b ON lower(btrim(b.type)) = lower(btrim(l.link_type))
               JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) autre ON autre.out_of_export_at IS NULL AND autre.team_id IS NOT NULL AND autre.team_id <> d.team_id
                                     AND autre.key = CASE WHEN l.source_key = d.key THEN l.target_key ELSE l.source_key END
               WHERE (l.source_key = d.key OR l.target_key = d.key)
                 AND ((b.direction = 'blocks'    AND ((l.source_key = autre.key AND l.direction = 'outward')
                                                      OR (l.source_key = d.key AND l.direction = 'inward')))
                   OR (b.direction = 'waits_for' AND ((l.source_key = d.key AND l.direction = 'outward')
                                                      OR (l.source_key = autre.key AND l.direction = 'inward'))))
           ) AS bloque
    FROM termines d
),
par_trimestre AS (
    SELECT team, quarter_start, count(*) AS n, count(*) FILTER (WHERE bloque) AS b, count(*) FILTER (WHERE NOT bloque) AS r
    FROM marques
    GROUP BY team, quarter_start
)
SELECT p.team, p.quarter_start,
       flow.mask_count(p.n) AS blocked_n,
       flow.mask_count(CASE WHEN p.r >= 5 THEN p.b END) AS blocked,
       CASE WHEN p.b >= 5 AND p.r >= 5 THEN round(100.0 * p.b / p.n, 1) END AS share_percent
FROM par_trimestre p;

-- flow.v_unplanned_share (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_unplanned_share AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
termines AS (
    SELECT q.quarter_start,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))) AS non_planifie
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN trimestres q ON q.quarter_start = (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND (lower(i.type) IN ('story', 'task')
           OR EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))))
),
par_trimestre AS (
    SELECT quarter_start, count(*) AS n, count(*) FILTER (WHERE non_planifie) AS u, count(*) FILTER (WHERE NOT non_planifie) AS r
    FROM termines
    GROUP BY quarter_start
)
SELECT p.quarter_start,
       flow.mask_count(p.n) AS unplanned_n,
       flow.mask_count(CASE WHEN p.r >= 5 THEN p.u END) AS unplanned,
       CASE WHEN p.u >= 5 AND p.r >= 5 THEN round(100.0 * p.u / p.n, 1) END AS share_percent
FROM par_trimestre p;

-- flow.v_t3_withheld (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_t3_withheld AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés, comme v_team_lead_time_throughput
),
debit AS (          -- le débit vrai : mêmes tickets que v_team_lead_time_throughput (équipe du ticket, Story et Task terminées)
    SELECT t.name AS team, (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start, count(*) AS n
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN flow.teams t ON t.id = i.team_id
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) IN ('story', 'task')
    GROUP BY 1, 2
),
semaines AS (       -- les lignes de v_team_weekly_resolved pour Story et Task, avec leur vrai compte
    SELECT t.name AS team, i.type, (date_trunc('week', i.resolved_at AT TIME ZONE 'UTC'))::date AS week_start, count(*) AS c
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN flow.teams t ON t.id = i.team_id
    WHERE i.resolved_at IS NOT NULL
      AND i.out_of_export_at IS NULL
      AND lower(i.type) IN ('story', 'task')
    GROUP BY 1, 2, 3
),
lectures AS (       -- une ligne par équipe, trimestre et lecture des deux semaines à cheval (début compté dans le trimestre ou non, fin de même)
    SELECT d.team, d.quarter_start, d.n,
           count(s.c) FILTER (WHERE s.c < 5) AS k,
           coalesce(sum(s.c) FILTER (WHERE s.c >= 5), 0) AS v
    FROM debit d
    JOIN trimestres q ON q.quarter_start = d.quarter_start
    CROSS JOIN (VALUES (false), (true)) AS a(avec_debut)
    CROSS JOIN (VALUES (false), (true)) AS b(avec_fin)
    LEFT JOIN semaines s
           ON s.team = d.team
          AND s.week_start + 7 > d.quarter_start
          AND s.week_start < (d.quarter_start + interval '3 months')::date
          AND ((s.week_start >= d.quarter_start AND s.week_start + 7 <= (d.quarter_start + interval '3 months')::date)      -- semaine dans le trimestre
               OR (s.week_start < d.quarter_start AND a.avec_debut)                                                            -- à cheval sur le début
               OR (s.week_start + 7 > (d.quarter_start + interval '3 months')::date AND b.avec_fin))                          -- à cheval sur la fin
    GROUP BY d.team, d.quarter_start, d.n, a.avec_debut, b.avec_fin
)
SELECT team, quarter_start
FROM lectures
GROUP BY team, quarter_start
HAVING max(n) < 5                                                                       -- règle (a) : débit sous le plancher
    OR bool_or(k >= 1 AND n - v BETWEEN k AND 4 * k                                     -- règle (b) : lecture cohérente avec des lignes masquées
               AND NOT (k >= 2 AND n - v >= 5 AND n - v <> k AND n - v <> 4 * k));

-- flow.v_team_flow_inout (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_team_flow_inout AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
population AS (
    SELECT coalesce(t.name, '(sans équipe)') AS team,
           CASE WHEN lower(i.type) IN ('story', 'task') THEN 'story'
                WHEN EXISTS (SELECT 1 FROM flow.ref_unplanned_types u
                              WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) THEN 'defect'
           END AS type_group,
           i.created_at, i.resolved_at,
           (lower(i.status_category) = 'done' AND i.resolved_at IS NOT NULL) AS termine
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    LEFT JOIN flow.teams t ON t.id = i.team_id          -- rattachement par l'équipe du ticket seulement : jamais par lien, parent ou épic
    WHERE i.out_of_export_at IS NULL
      AND lower(i.type) NOT IN ('epic', 'initiative')   -- types de portefeuille ; les projets exclus : voir l'en-tête de 0031
),
evenements AS (
    SELECT p.team, p.type_group, (date_trunc('quarter', p.created_at AT TIME ZONE 'UTC'))::date AS quarter_start, 1 AS cree, 0 AS fini
    FROM population p
    WHERE p.type_group IS NOT NULL
    UNION ALL
    SELECT p.team, p.type_group, (date_trunc('quarter', p.resolved_at AT TIME ZONE 'UTC'))::date, 0, 1
    FROM population p
    WHERE p.type_group IS NOT NULL AND p.termine
),
par_equipe AS (
    SELECT e.team, e.quarter_start, e.type_group, sum(e.cree)::bigint AS c, sum(e.fini)::bigint AS d
    FROM evenements e
    JOIN trimestres q ON q.quarter_start = e.quarter_start
    GROUP BY e.team, e.quarter_start, e.type_group
),
produit AS (
    SELECT quarter_start, type_group, sum(c)::bigint AS c, sum(d)::bigint AS d, bool_and(c >= 5) AS c_ok, bool_and(d >= 5) AS d_ok
    FROM par_equipe
    GROUP BY quarter_start, type_group
)
SELECT e.team, e.quarter_start, e.type_group,
       flow.mask_count(e.c) AS created,
       flow.mask_count(e.d) AS done
FROM par_equipe e
UNION ALL
SELECT '(produit)'::text, p.quarter_start, p.type_group,
       flow.mask_count(CASE WHEN p.c_ok THEN p.c END),       -- la ligne du produit seulement si chaque cellule d'équipe de sa colonne est visible (D3)
       flow.mask_count(CASE WHEN p.d_ok THEN p.d END)
FROM produit p;

-- flow.v_team_delivery_fields_coverage (dernière définition : 0040_flow_trois_trimestres_clos.sql)
CREATE OR REPLACE VIEW flow.v_team_delivery_fields_coverage AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
retenus AS (
    SELECT coalesce(t.name, '(sans équipe)') AS team,
           (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start,
           CASE WHEN lower(i.type) = 'epic' THEN 'epic' ELSE 'story' END AS item_kind,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_sprints z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) s WHERE s.issue_key = i.key) AS f_sprint,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_asset_versions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) v WHERE v.issue_key = i.key AND v.kind = 'target') AS f_target,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_asset_versions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) v WHERE v.issue_key = i.key AND v.kind = 'resolution') AS f_resolution,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_asset_versions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) v WHERE v.issue_key = i.key AND v.kind = 'epic_a') AS f_epic_a,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_current_asset_versions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) v WHERE v.issue_key = i.key AND v.kind = 'epic_b') AS f_epic_b,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_delivery_options z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) o WHERE o.issue_key = i.key AND o.field = 'category_nature') AS f_nature,
           EXISTS (SELECT 1 FROM (SELECT * FROM flow.issue_delivery_options z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) o WHERE o.issue_key = i.key AND o.field = 'workflow_option') AS f_workflow,
           (d.release_target_id IS NOT NULL) AS f_release_target,                  -- colonnes renommées *_id par 0034, que la vue de 0033 suivait sans être réécrite
           (d.verification_required_id IS NOT NULL) AS f_verification,
           (d.product_safety_id IS NOT NULL) AS f_safety,
           (d.isp_id IS NOT NULL) AS f_isp,
           (d.code_review_status_id IS NOT NULL) AS f_review,
           (d.portfolio_rank IS NOT NULL) AS f_rank,
           coalesce(d.customer_commitment, false) AS f_customer,
           coalesce(d.source_commitment, false) AS f_source,
           coalesce(d.strategic_objective, false) AS f_strategic
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    LEFT JOIN flow.teams t ON t.id = i.team_id
    LEFT JOIN (SELECT * FROM flow.issue_delivery_fields z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) d ON d.issue_key = i.key
    WHERE i.resolved_at IS NOT NULL
      AND i.out_of_export_at IS NULL
),
par_equipe AS (
    SELECT r.team, r.quarter_start, r.item_kind, count(*) AS n,
           count(*) FILTER (WHERE r.f_sprint) AS c_sprint,
           count(*) FILTER (WHERE r.f_target) AS c_target,
           count(*) FILTER (WHERE r.f_resolution) AS c_resolution,
           count(*) FILTER (WHERE r.f_epic_a) AS c_epic_a,
           count(*) FILTER (WHERE r.f_epic_b) AS c_epic_b,
           count(*) FILTER (WHERE r.f_nature) AS c_nature,
           count(*) FILTER (WHERE r.f_workflow) AS c_workflow,
           count(*) FILTER (WHERE r.f_release_target) AS c_release_target,
           count(*) FILTER (WHERE r.f_verification) AS c_verification,
           count(*) FILTER (WHERE r.f_safety) AS c_safety,
           count(*) FILTER (WHERE r.f_isp) AS c_isp,
           count(*) FILTER (WHERE r.f_review) AS c_review,
           count(*) FILTER (WHERE r.f_rank) AS c_rank,
           count(*) FILTER (WHERE r.f_customer) AS c_customer,
           count(*) FILTER (WHERE r.f_source) AS c_source,
           count(*) FILTER (WHERE r.f_strategic) AS c_strategic
    FROM retenus r
    JOIN trimestres q ON q.quarter_start = r.quarter_start
    GROUP BY r.team, r.quarter_start, r.item_kind
)
SELECT p.team, p.quarter_start, p.item_kind,
       flow.mask_count(p.n) AS items,
       CASE WHEN p.c_sprint >= 5 AND p.n - p.c_sprint >= 5 THEN p.c_sprint END AS with_sprint,
       CASE WHEN p.c_target >= 5 AND p.n - p.c_target >= 5 THEN p.c_target END AS with_target_version,
       CASE WHEN p.c_resolution >= 5 AND p.n - p.c_resolution >= 5 THEN p.c_resolution END AS with_resolution_version,
       CASE WHEN p.c_epic_a >= 5 AND p.n - p.c_epic_a >= 5 THEN p.c_epic_a END AS with_epic_version_a,
       CASE WHEN p.c_epic_b >= 5 AND p.n - p.c_epic_b >= 5 THEN p.c_epic_b END AS with_epic_version_b,
       CASE WHEN p.c_nature >= 5 AND p.n - p.c_nature >= 5 THEN p.c_nature END AS with_category_nature,
       CASE WHEN p.c_workflow >= 5 AND p.n - p.c_workflow >= 5 THEN p.c_workflow END AS with_workflow_option,
       CASE WHEN p.c_release_target >= 5 AND p.n - p.c_release_target >= 5 THEN p.c_release_target END AS with_release_target,
       CASE WHEN p.c_verification >= 5 AND p.n - p.c_verification >= 5 THEN p.c_verification END AS with_verification_required,
       CASE WHEN p.c_safety >= 5 AND p.n - p.c_safety >= 5 THEN p.c_safety END AS with_product_safety,
       CASE WHEN p.c_isp >= 5 AND p.n - p.c_isp >= 5 THEN p.c_isp END AS with_isp,
       CASE WHEN p.c_review >= 5 AND p.n - p.c_review >= 5 THEN p.c_review END AS with_code_review_status,
       CASE WHEN p.c_rank >= 5 AND p.n - p.c_rank >= 5 THEN p.c_rank END AS with_portfolio_rank,
       CASE WHEN p.c_customer >= 5 AND p.n - p.c_customer >= 5 THEN p.c_customer END AS with_customer_commitment,
       CASE WHEN p.c_source >= 5 AND p.n - p.c_source >= 5 THEN p.c_source END AS with_source_commitment,
       CASE WHEN p.c_strategic >= 5 AND p.n - p.c_strategic >= 5 THEN p.c_strategic END AS with_strategic_objective
FROM par_equipe p;

-- flow.v_epic_governance_wait (dernière définition : 0049_flow_epic_governance_wait.sql)
CREATE OR REPLACE VIEW flow.v_epic_governance_wait AS
WITH ref AS (
    SELECT (SELECT s.mapping_validated_on IS NOT NULL FROM flow.ref_state s) AS valide,
           (SELECT count(*) FROM flow.ref_dw_columns c WHERE c.is_epic_commitment) AS n_engagement
), ok AS (
    SELECT coalesce(r.valide, false) AND r.n_engagement = 1 AS ok
    FROM ref r
), statuts AS (
    SELECT st.status,
           co.position >= (SELECT c.position FROM flow.ref_dw_columns c WHERE c.is_epic_commitment ORDER BY c.position LIMIT 1) AS engagement,    -- D4 : la colonne d'engagement ou toute colonne postérieure
           st.is_governance AS gouvernance
    FROM flow.ref_dw_statuses st
    JOIN flow.ref_dw_columns co ON co.name = st.column_name
), limite AS (
    SELECT min(t.transitioned_at) AS debut
    FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) t
), historique AS (
    SELECT i.key, i.created_at,
           (array_agg(t.from_status ORDER BY t.transitioned_at, t.id))[1] AS depart,
           array_agg(t.transitioned_at ORDER BY t.transitioned_at, t.id) AS quand,
           array_agg(t.to_status ORDER BY t.transitioned_at, t.id) AS vers
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) t ON t.issue_key = i.key
    WHERE i.type = 'Epic' AND i.out_of_export_at IS NULL AND (SELECT o.ok FROM ok o)
      AND NOT EXISTS (SELECT 1 FROM flow.ref_not_done_resolutions n WHERE lower(btrim(n.resolution)) = lower(btrim(i.resolution)))
    GROUP BY i.key, i.created_at
), dates AS (
    SELECT h.key, h.created_at, h.depart, h.quand, h.vers,
           (h.created_at >= (SELECT l.debut FROM limite l)) AS complet
    FROM historique h
), points AS (
    SELECT d.key, d.created_at, d.depart, d.quand, d.vers, d.complet,
           (SELECT min(x.t)
            FROM (SELECT d.created_at AS t, d.depart AS s WHERE d.complet AND d.depart IS NOT NULL
                  UNION ALL
                  SELECT u.q, u.v FROM unnest(d.quand, d.vers) AS u(q, v)) x
            JOIN statuts g ON g.status = x.s AND g.engagement) AS engagement
    FROM dates d
), sejours AS (
    SELECT p.key, p.complet, date_trunc('quarter', p.engagement AT TIME ZONE 'UTC')::date AS trimestre,
           z.n, z.jours,
           100.0 * z.jours / nullif(extract(epoch FROM p.engagement - p.created_at) / 86400.0, 0) AS part
    FROM points p
    CROSS JOIN LATERAL (
        SELECT count(*) FILTER (WHERE s.stay_days > 0) AS n,      -- un séjour qui commence au point d'engagement n'est pas un séjour d'avant
               sum(s.stay_days) AS jours
        FROM flow.status_stays(p.created_at, CASE WHEN p.complet THEN p.depart END,
                               -- R-20261126-32 (3) : l'historique est coupé au point d'engagement (les transitions avant lui, puis une sortie vers aucun statut à ce point) ;
                               -- un séjour qui le chevauche finit à ce point et sa part d'avant est comptée ; la fonction reste pure
                               (SELECT array_agg(u.q ORDER BY u.n) FROM unnest(p.quand, p.vers) WITH ORDINALITY AS u(q, v, n) WHERE u.q < p.engagement) || p.engagement,
                               (SELECT array_agg(u.v ORDER BY u.n) FROM unnest(p.quand, p.vers) WITH ORDINALITY AS u(q, v, n) WHERE u.q < p.engagement) || NULL::text,
                               ARRAY(SELECT g.status FROM statuts g WHERE g.gouvernance)) s) z
    WHERE p.engagement IS NOT NULL
), trimestres AS (
    SELECT (t.n - 1)::integer AS k, t.q::date AS debut
    FROM unnest(flow.closed_quarter_starts(now())) WITH ORDINALITY AS t(q, n)
), brut AS (
    SELECT q.k, to_char(q.debut, 'YYYY"-Q"Q') AS period,
           count(*) FILTER (WHERE s.complet AND s.n >= 1) AS epics_n,
           count(*) FILTER (WHERE s.complet AND s.n = 0) AS skipped_governance_n,
           count(*) FILTER (WHERE NOT s.complet) AS truncated_history_n,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY s.jours) FILTER (WHERE s.complet AND s.n >= 1) AS median_days,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY s.jours) FILTER (WHERE s.complet AND s.n >= 1) AS p85_days,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY s.part) FILTER (WHERE s.complet AND s.n >= 1) AS median_share_pct,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY s.part) FILTER (WHERE s.complet AND s.n >= 1) AS p85_share_pct
    FROM trimestres q
    LEFT JOIN sejours s ON s.trimestre = q.debut
    GROUP BY q.k, q.debut
  UNION ALL
    SELECT 4, 'pooled_year',
           count(*) FILTER (WHERE s.complet AND s.n >= 1),
           count(*) FILTER (WHERE s.complet AND s.n = 0),
           count(*) FILTER (WHERE NOT s.complet),
           percentile_cont(0.5) WITHIN GROUP (ORDER BY s.jours) FILTER (WHERE s.complet AND s.n >= 1),
           percentile_cont(0.85) WITHIN GROUP (ORDER BY s.jours) FILTER (WHERE s.complet AND s.n >= 1),
           percentile_cont(0.5) WITHIN GROUP (ORDER BY s.part) FILTER (WHERE s.complet AND s.n >= 1),
           percentile_cont(0.85) WITHIN GROUP (ORDER BY s.part) FILTER (WHERE s.complet AND s.n >= 1)
    FROM sejours s
    WHERE s.trimestre IN (SELECT t.debut FROM trimestres t)
), cel AS (
    SELECT b.k AS q, c.n::integer AS c,
           CASE c.n WHEN 1 THEN b.epics_n WHEN 2 THEN b.skipped_governance_n ELSE b.truncated_history_n END AS val,
           b.epics_n + b.skipped_governance_n + b.truncated_history_n AS total
    FROM brut b
    CROSS JOIN LATERAL unnest(ARRAY['epics_n', 'skipped_governance_n', 'truncated_history_n']) WITH ORDINALITY AS c(nom, n)
), p0 AS (
    SELECT l.q, l.c, l.val >= 5 AS v FROM cel l
), r1 AS (
    SELECT x.q, u.c, u.v
    FROM (SELECT l.q, array_agg(l.c ORDER BY l.c) AS cs,
                 flow.d2_a1n(max(l.total), array_agg(l.val ORDER BY l.c), array_agg(pv.v ORDER BY l.c), array_agg(0::bigint ORDER BY l.c),
                             array_agg(CASE WHEN l.val < 5 THEN 4::bigint END ORDER BY l.c), 5) AS res
          FROM cel l JOIN p0 pv ON pv.q = l.q AND pv.c = l.c
          GROUP BY l.q) x
    CROSS JOIN LATERAL unnest(x.cs, x.res) AS u(c, v)
), c1 AS (
    SELECT l.q, l.c, coalesce(w.v, pv.v) AS v
    FROM cel l
    JOIN r1 pv ON pv.q = l.q AND pv.c = l.c
    LEFT JOIN (SELECT y.c, u.q, u.v
               FROM (SELECT l2.c, array_agg(l2.q ORDER BY l2.q) FILTER (WHERE l2.q < 4) AS qs,
                            flow.d2_a1n(max(l2.val) FILTER (WHERE l2.q = 4), array_agg(l2.val ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(p2.v ORDER BY l2.q) FILTER (WHERE l2.q < 4), array_agg(0::bigint ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(CASE WHEN l2.val < 5 THEN 4::bigint END ORDER BY l2.q) FILTER (WHERE l2.q < 4), 5) AS res
                     FROM cel l2 JOIN r1 p2 ON p2.q = l2.q AND p2.c = l2.c
                     GROUP BY l2.c
                     HAVING bool_and(p2.v) FILTER (WHERE l2.q = 4)) y
               CROSS JOIN LATERAL unnest(y.qs, y.res) AS u(q, v)) w ON w.c = l.c AND w.q = l.q
), r2 AS (
    SELECT x.q, u.c, u.v
    FROM (SELECT l.q, array_agg(l.c ORDER BY l.c) AS cs,
                 flow.d2_a1n(max(l.total), array_agg(l.val ORDER BY l.c), array_agg(pv.v ORDER BY l.c), array_agg(0::bigint ORDER BY l.c),
                             array_agg(CASE WHEN l.val < 5 THEN 4::bigint END ORDER BY l.c), 5) AS res
          FROM cel l JOIN c1 pv ON pv.q = l.q AND pv.c = l.c
          GROUP BY l.q) x
    CROSS JOIN LATERAL unnest(x.cs, x.res) AS u(c, v)
), c2 AS (
    SELECT l.q, l.c, coalesce(w.v, pv.v) AS v
    FROM cel l
    JOIN r2 pv ON pv.q = l.q AND pv.c = l.c
    LEFT JOIN (SELECT y.c, u.q, u.v
               FROM (SELECT l2.c, array_agg(l2.q ORDER BY l2.q) FILTER (WHERE l2.q < 4) AS qs,
                            flow.d2_a1n(max(l2.val) FILTER (WHERE l2.q = 4), array_agg(l2.val ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(p2.v ORDER BY l2.q) FILTER (WHERE l2.q < 4), array_agg(0::bigint ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(CASE WHEN l2.val < 5 THEN 4::bigint END ORDER BY l2.q) FILTER (WHERE l2.q < 4), 5) AS res
                     FROM cel l2 JOIN r2 p2 ON p2.q = l2.q AND p2.c = l2.c
                     GROUP BY l2.c
                     HAVING bool_and(p2.v) FILTER (WHERE l2.q = 4)) y
               CROSS JOIN LATERAL unnest(y.qs, y.res) AS u(q, v)) w ON w.c = l.c AND w.q = l.q
), r3 AS (
    SELECT x.q, u.c, u.v
    FROM (SELECT l.q, array_agg(l.c ORDER BY l.c) AS cs,
                 flow.d2_a1n(max(l.total), array_agg(l.val ORDER BY l.c), array_agg(pv.v ORDER BY l.c), array_agg(0::bigint ORDER BY l.c),
                             array_agg(CASE WHEN l.val < 5 THEN 4::bigint END ORDER BY l.c), 5) AS res
          FROM cel l JOIN c2 pv ON pv.q = l.q AND pv.c = l.c
          GROUP BY l.q) x
    CROSS JOIN LATERAL unnest(x.cs, x.res) AS u(c, v)
), c3 AS (
    SELECT l.q, l.c, coalesce(w.v, pv.v) AS v
    FROM cel l
    JOIN r3 pv ON pv.q = l.q AND pv.c = l.c
    LEFT JOIN (SELECT y.c, u.q, u.v
               FROM (SELECT l2.c, array_agg(l2.q ORDER BY l2.q) FILTER (WHERE l2.q < 4) AS qs,
                            flow.d2_a1n(max(l2.val) FILTER (WHERE l2.q = 4), array_agg(l2.val ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(p2.v ORDER BY l2.q) FILTER (WHERE l2.q < 4), array_agg(0::bigint ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(CASE WHEN l2.val < 5 THEN 4::bigint END ORDER BY l2.q) FILTER (WHERE l2.q < 4), 5) AS res
                     FROM cel l2 JOIN r3 p2 ON p2.q = l2.q AND p2.c = l2.c
                     GROUP BY l2.c
                     HAVING bool_and(p2.v) FILTER (WHERE l2.q = 4)) y
               CROSS JOIN LATERAL unnest(y.qs, y.res) AS u(q, v)) w ON w.c = l.c AND w.q = l.q
), r4 AS (
    SELECT x.q, u.c, u.v
    FROM (SELECT l.q, array_agg(l.c ORDER BY l.c) AS cs,
                 flow.d2_a1n(max(l.total), array_agg(l.val ORDER BY l.c), array_agg(pv.v ORDER BY l.c), array_agg(0::bigint ORDER BY l.c),
                             array_agg(CASE WHEN l.val < 5 THEN 4::bigint END ORDER BY l.c), 5) AS res
          FROM cel l JOIN c3 pv ON pv.q = l.q AND pv.c = l.c
          GROUP BY l.q) x
    CROSS JOIN LATERAL unnest(x.cs, x.res) AS u(c, v)
), c4 AS (
    SELECT l.q, l.c, coalesce(w.v, pv.v) AS v
    FROM cel l
    JOIN r4 pv ON pv.q = l.q AND pv.c = l.c
    LEFT JOIN (SELECT y.c, u.q, u.v
               FROM (SELECT l2.c, array_agg(l2.q ORDER BY l2.q) FILTER (WHERE l2.q < 4) AS qs,
                            flow.d2_a1n(max(l2.val) FILTER (WHERE l2.q = 4), array_agg(l2.val ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(p2.v ORDER BY l2.q) FILTER (WHERE l2.q < 4), array_agg(0::bigint ORDER BY l2.q) FILTER (WHERE l2.q < 4),
                                        array_agg(CASE WHEN l2.val < 5 THEN 4::bigint END ORDER BY l2.q) FILTER (WHERE l2.q < 4), 5) AS res
                     FROM cel l2 JOIN r4 p2 ON p2.q = l2.q AND p2.c = l2.c
                     GROUP BY l2.c
                     HAVING bool_and(p2.v) FILTER (WHERE l2.q = 4)) y
               CROSS JOIN LATERAL unnest(y.qs, y.res) AS u(q, v)) w ON w.c = l.c AND w.q = l.q
), point_fixe AS (
    SELECT NOT EXISTS (SELECT 1 FROM c3 a JOIN c4 b ON b.q = a.q AND b.c = a.c WHERE a.v <> b.v) AS atteint
), vis AS (
    SELECT f.q,
           coalesce(bool_and(f.v) FILTER (WHERE f.c = 1), false) AND (SELECT s.atteint FROM point_fixe s) AS v1,
           coalesce(bool_and(f.v) FILTER (WHERE f.c = 2), false) AND (SELECT s.atteint FROM point_fixe s) AS v2,
           coalesce(bool_and(f.v) FILTER (WHERE f.c = 3), false) AND (SELECT s.atteint FROM point_fixe s) AS v3
    FROM c3 f
    GROUP BY f.q
)
SELECT b.period AS period,
       flow.mask_count(CASE WHEN w.v1 THEN b.epics_n END) AS epics_n,
       flow.mask_count(CASE WHEN w.v2 THEN b.skipped_governance_n END) AS skipped_governance_n,
       flow.mask_count(CASE WHEN w.v3 THEN b.truncated_history_n END) AS truncated_history_n,
       CASE WHEN w.v1 THEN b.median_days END AS median_days,
       CASE WHEN w.v1 THEN b.p85_days END AS p85_days,
       CASE WHEN w.v1 THEN b.median_share_pct END AS median_share_pct,
       CASE WHEN w.v1 THEN b.p85_share_pct END AS p85_share_pct
FROM brut b
JOIN vis w ON w.q = b.k
WHERE (SELECT o.ok FROM ok o);

-- quality.quality_by_team (dernière définition : 0046_quality_garde_unicite_a1q.sql)
CREATE OR REPLACE VIEW quality.quality_by_team AS
WITH courant AS (
    SELECT core_grid_id, core_grid_version, overlay_id, overlay_version
    FROM (SELECT * FROM quality.assessments z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) AS assessments
    WHERE NOT sample
    ORDER BY analysed_at DESC, id DESC
    LIMIT 1
),
brut AS (
    SELECT coalesce(t.team, '(sans équipe)') AS team, i.kind AS item_kind, a.criterion_code, a.origin, a.link,
           count(*) AS audited,
           ARRAY[count(*) FILTER (WHERE a.verdict = 'met'), count(*) FILTER (WHERE a.verdict = 'not_met'),
                 count(*) FILTER (WHERE a.verdict = 'not_applicable'), count(*) FILTER (WHERE a.verdict = 'undetermined')] AS comptes
    FROM (SELECT * FROM quality.assessments z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) a
    JOIN courant c ON c.core_grid_id = a.core_grid_id AND c.core_grid_version = a.core_grid_version
                  AND c.overlay_id = a.overlay_id AND c.overlay_version = a.overlay_version
    JOIN (SELECT * FROM quality.items z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.key = a.item_key AND i.out_of_collection_at IS NULL
    LEFT JOIN (SELECT * FROM quality.item_teams z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) t ON t.item_key = i.key
    WHERE NOT a.sample
    GROUP BY 1, 2, 3, 4, 5
),
doublon AS (       -- garde d'unicité d'A1q : un (genre, critère) porte plus d'un couple (origin, link) dans l'ensemble lu
    SELECT EXISTS (SELECT 1 FROM brut GROUP BY item_kind, criterion_code HAVING count(DISTINCT (origin, link)) > 1) AS oui
)
SELECT b.team, b.item_kind, b.criterion_code, b.origin, b.link,
       CASE WHEN doublon.oui THEN NULL ELSE quality.mask_count(b.audited) END AS audited,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[1] END AS met,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[2] END AS not_met,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[3] END AS not_applicable,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[4] END AS undetermined,
       c.core_grid_version, c.overlay_version
FROM brut b
CROSS JOIN courant c
CROSS JOIN doublon
CROSS JOIN LATERAL (SELECT quality.mask_verdicts(b.comptes) AS v) m;

-- quality.quality_coverage_by_team (dernière définition : 0016_quality_views_masking.sql)
CREATE OR REPLACE VIEW quality.quality_coverage_by_team AS
WITH courant AS (
    SELECT core_grid_id, core_grid_version, overlay_id, overlay_version
    FROM (SELECT * FROM quality.assessments z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) AS assessments
    WHERE NOT sample
    ORDER BY analysed_at DESC, id DESC
    LIMIT 1
),
audites AS (
    SELECT DISTINCT a.item_key
    FROM (SELECT * FROM quality.assessments z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) a
    JOIN courant c ON c.core_grid_id = a.core_grid_id AND c.core_grid_version = a.core_grid_version
                  AND c.overlay_id = a.overlay_id AND c.overlay_version = a.overlay_version
    WHERE NOT a.sample
),
brut AS (
    SELECT coalesce(t.team, '(sans équipe)') AS team, i.kind AS item_kind,
           count(*) AS collected,
           count(*) FILTER (WHERE au.item_key IS NOT NULL) AS audited,
           count(*) FILTER (WHERE btrim(coalesce(ct.acceptance_criteria, '')) = '') AS vides,
           coalesce(bool_or(ta.single_po), false) AS single_po
    FROM (SELECT * FROM quality.items z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    LEFT JOIN (SELECT * FROM quality.item_teams z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) t ON t.item_key = i.key
    LEFT JOIN quality.team_attributes ta ON ta.team = t.team
    LEFT JOIN (SELECT * FROM quality.contents z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) ct ON ct.item_key = i.key
    LEFT JOIN audites au ON au.item_key = i.key
    WHERE i.out_of_collection_at IS NULL
    GROUP BY 1, 2
),
complement AS (
    SELECT b.*, (b.collected >= 5 AND b.audited >= 5 AND b.collected - b.audited < 5) AS collectes_masques
    FROM brut b
)
SELECT k.team, k.item_kind,
       CASE WHEN k.collectes_masques THEN NULL ELSE quality.mask_count(k.collected) END AS collected,
       quality.mask_count(k.audited) AS audited,
       CASE WHEN k.vides >= 5 AND ((k.audited >= 5 AND abs(k.audited - k.vides) < 5)
                                   OR (k.collected >= 5 AND NOT k.collectes_masques AND k.collected - k.vides < 5)) THEN NULL
            ELSE quality.mask_count(k.vides) END AS empty_acceptance_criteria,
       k.single_po,
       c.core_grid_version, c.overlay_version
FROM complement k
LEFT JOIN courant c ON true;

-- quality.quality_by_product (dernière définition : 0046_quality_garde_unicite_a1q.sql)
CREATE OR REPLACE VIEW quality.quality_by_product AS
WITH courant AS (
    SELECT core_grid_id, core_grid_version, overlay_id, overlay_version
    FROM (SELECT * FROM quality.assessments z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) AS assessments
    WHERE NOT sample
    ORDER BY analysed_at DESC, id DESC
    LIMIT 1
),
retenus AS (
    SELECT a.item_key, i.kind AS item_kind, a.criterion_code, a.origin, a.link, a.verdict
    FROM (SELECT * FROM quality.assessments z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) a
    JOIN courant c ON c.core_grid_id = a.core_grid_id AND c.core_grid_version = a.core_grid_version
                  AND c.overlay_id = a.overlay_id AND c.overlay_version = a.overlay_version
    JOIN (SELECT * FROM quality.items z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.key = a.item_key AND i.out_of_collection_at IS NULL
    WHERE NOT a.sample
),
doublon AS (       -- garde d'unicité d'A1q : un (genre, critère) porte plus d'un couple (origin, link) dans l'ensemble lu
    SELECT EXISTS (SELECT 1 FROM retenus GROUP BY item_kind, criterion_code HAVING count(DISTINCT (origin, link)) > 1) AS oui
),
equipes AS (       -- les comptes de quality_by_team, avant leur masquage
    SELECT r.item_kind, r.criterion_code, r.origin, r.link,
           ARRAY[count(*), count(*) FILTER (WHERE r.verdict = 'met'), count(*) FILTER (WHERE r.verdict = 'not_met'),
                 count(*) FILTER (WHERE r.verdict = 'not_applicable'), count(*) FILTER (WHERE r.verdict = 'undetermined')] AS bruts
    FROM retenus r
    LEFT JOIN (SELECT * FROM quality.item_teams z WHERE EXISTS (SELECT 1 FROM quality.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM quality.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.item_key, '-[0-9]+$', ''))))) t ON t.item_key = r.item_key
    GROUP BY coalesce(t.team, '(sans équipe)'), r.item_kind, r.criterion_code, r.origin, r.link
),
cellules AS (      -- chaque cellule d'équipe (cinq colonnes) : masquée ou non par quality_by_team, et son intervalle public lu sur l'image seule (A1q)
    SELECT e.item_kind, e.criterion_code, e.origin, e.link, k AS colonne, e.bruts[k] AS brut,
           (CASE WHEN k = 1 THEN m.audited IS NULL ELSE m.v[k - 1] IS NULL END) AS masquee,
           CASE WHEN m.audited IS NULL THEN (CASE WHEN k = 1 THEN 1 ELSE 0 END)
                WHEN q.cachees < 4 THEN greatest(0, e.bruts[1] - q.publiees - 4 * (q.cachees - 1))
                ELSE 0 END AS bas,
           CASE WHEN m.audited IS NULL THEN 4
                WHEN q.cachees < 4 THEN least(4, e.bruts[1] - q.publiees)
                ELSE e.bruts[1] END AS haut
    FROM equipes e
    CROSS JOIN LATERAL (SELECT quality.mask_count(e.bruts[1]) AS audited, quality.mask_verdicts(e.bruts[2:5]) AS v) m
    CROSS JOIN LATERAL (SELECT count(*) FILTER (WHERE x IS NULL) AS cachees, coalesce(sum(x), 0)::bigint AS publiees FROM unnest(m.v) AS x) q
    CROSS JOIN LATERAL generate_series(1, 5) AS k
),
produit AS (       -- la ligne du produit avec son propre masquage (cellule sous 5, A1) et ses comptes bruts
    SELECT g.item_kind, g.criterion_code, g.origin, g.link,
           quality.mask_count(g.audited) AS audited, quality.mask_verdicts(g.comptes) AS v,
           ARRAY[g.audited] || g.comptes AS bruts
    FROM (SELECT item_kind, criterion_code, origin, link,
                 count(*) AS audited,
                 ARRAY[count(*) FILTER (WHERE verdict = 'met'), count(*) FILTER (WHERE verdict = 'not_met'),
                       count(*) FILTER (WHERE verdict = 'not_applicable'), count(*) FILTER (WHERE verdict = 'undetermined')] AS comptes
          FROM retenus
          GROUP BY 1, 2, 3, 4) g
),
parcolonne AS (
    SELECT item_kind, criterion_code, origin, link, colonne,
           count(*) FILTER (WHERE masquee) AS nombre,
           coalesce(sum(brut) FILTER (WHERE NOT masquee), 0)::bigint AS publiees,
           coalesce(sum(bas) FILTER (WHERE masquee), 0)::bigint AS bas,
           coalesce(sum(haut) FILTER (WHERE masquee), 0)::bigint AS haut
    FROM cellules
    GROUP BY 1, 2, 3, 4, 5
),
secondaire AS (    -- A1q : lignes du produit dont une colonne publiée, de cellules d'équipe masquées, échoue au contrôle de A1 sur les intervalles publics
    SELECT DISTINCT p.item_kind, p.criterion_code, p.origin, p.link
    FROM parcolonne pc
    JOIN produit p ON p.item_kind = pc.item_kind AND p.criterion_code = pc.criterion_code AND p.origin = pc.origin AND p.link = pc.link
    WHERE pc.nombre >= 1
      AND CASE WHEN pc.colonne = 1 THEN p.audited IS NOT NULL ELSE p.v[pc.colonne - 1] IS NOT NULL END
      AND NOT (pc.nombre >= 2
               AND p.bruts[pc.colonne] - pc.publiees >= 5
               AND p.bruts[pc.colonne] - pc.publiees <> pc.bas
               AND p.bruts[pc.colonne] - pc.publiees <> pc.haut)
)
SELECT p.item_kind, p.criterion_code, p.origin, p.link,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.audited END AS audited,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[1] END AS met,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[2] END AS not_met,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[3] END AS not_applicable,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[4] END AS undetermined,
       c.core_grid_version, c.overlay_version
FROM produit p
CROSS JOIN courant c
CROSS JOIN doublon
LEFT JOIN secondaire s ON s.item_kind = p.item_kind AND s.criterion_code = p.criterion_code
                      AND s.origin = p.origin AND s.link = p.link;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

-- Droits des listes : retirés d'abord, puis accordés (le rôle d'écriture seul).
REVOKE ALL ON flow.forbidden_projects FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_flow_views, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT, INSERT, DELETE ON flow.forbidden_projects TO pmzilla_flow;
REVOKE ALL ON quality.forbidden_projects FROM PUBLIC, pmzilla_quality, pmzilla_quality_ro, pmzilla_quality_views, pmzilla_flow, pmzilla_flow_ro, pmzilla_flow_views, pmzilla_mothra_views;
GRANT SELECT, INSERT, DELETE ON quality.forbidden_projects TO pmzilla_quality;
