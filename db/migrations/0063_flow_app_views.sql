-- Schéma touché : flow_app (créé : onze vues agrégées, sans masquage) et flow (droits du rôle des vues de l'application seulement) ; aucune donnée, aucune table,
-- aucun rôle créé, aucun mot de passe. Change masking-optional, conceptions D1 et D2.
--
-- L'application lit ses propres vues : mêmes noms et mêmes colonnes que les vues de flow servies jusqu'ici, sans masquage. Les sessions gardent les vues de
-- flow, inchangées, et n'ont aucun droit sur flow_app : aucun rôle, aucune vue et aucun droit ne sont communs aux deux côtés.
-- Chaque vue repart de la dernière définition de la vue de flow du même nom ; restent le périmètre, les filtres et les calculs. Toute lecture d'une table qui porte
-- une clé ou un projet de ticket passe par la table privée des lignes d'un projet interdit (verrou de 0055) : liste vide, aucune ligne.
-- Vue hebdomadaire : un élément n'est fini que s'il a démarré avant sa résolution (R-20261222-115).
--
-- Droits : USAGE et SELECT au seul rôle pmzilla_mothra_views. Ce rôle perd le SELECT sur toutes les vues de flow et l'EXECUTE sur les fonctions de masquage ;
-- il garde USAGE sur flow (contrôle de démarrage du jeu de données) et l'EXECUTE sur les fonctions que les vues de flow_app appellent (le droit d'une fonction
-- appelée dans une vue est vérifié pour le lecteur de la vue).
-- Remplace : la lecture des vues de flow par l'application. Retrait : permanent, tant que l'application et les sessions ne lisent pas la même chose.

CREATE SCHEMA flow_app AUTHORIZATION pmzilla_owner;
REVOKE ALL ON SCHEMA flow_app FROM PUBLIC;

SET LOCAL ROLE pmzilla_owner;

CREATE VIEW flow_app.v_team_status AS
SELECT coalesce(t.name, '(sans équipe)') AS team, i.type, i.status_category, i.status,
       count(*) AS tickets
FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i LEFT JOIN flow.teams t ON t.id = i.team_id
WHERE i.out_of_export_at IS NULL
  AND lower(i.type) NOT IN ('epic', 'initiative')     -- jamais un compte d'épics par équipe (ADR 0010, masking-optional H6)
GROUP BY 1, 2, 3, 4;

CREATE VIEW flow_app.v_team_lead_time_throughput AS
WITH quarters AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
done_items AS (
    SELECT i.key, t.name AS team,
           (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start,
           i.created_at, i.resolved_at,
           (SELECT min(x.transitioned_at)
              FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
              JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
             WHERE x.issue_key = i.key) AS committed_at
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN flow.teams t ON t.id = i.team_id          -- rattachement par l'équipe du ticket seulement : jamais par lien, parent ou épic
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) IN ('story', 'task')
),
measures AS (
    SELECT d.team, d.quarter_start,
           CASE WHEN d.resolved_at >= d.created_at THEN extract(epoch FROM (d.resolved_at - d.created_at)) / 86400.0 END AS lead_days,
           CASE WHEN d.committed_at IS NOT NULL AND d.resolved_at >= d.committed_at
                THEN extract(epoch FROM (d.resolved_at - d.committed_at)) / 86400.0 END AS cycle_days,
           (d.committed_at IS NOT NULL AND d.resolved_at >= d.committed_at AND d.created_at < d.committed_at - interval '1 year') AS is_old
    FROM done_items d JOIN quarters q ON q.quarter_start = d.quarter_start
)
SELECT team, 'quarter'::text AS period, quarter_start,
       count(*) AS throughput,
       count(lead_days) AS items_lt,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days))::numeric, 1) AS lead_median_days,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days))::numeric, 1) AS lead_p85_days,
       count(cycle_days) AS items_ct,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days))::numeric, 1) AS cycle_median_days,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days))::numeric, 1) AS cycle_p85_days,
       count(*) FILTER (WHERE is_old) AS items_old,
       count(*) - count(cycle_days) AS items_without_commitment,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS lead_median_days_excl_old,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS lead_p85_days_excl_old,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS cycle_median_days_excl_old,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS cycle_p85_days_excl_old
FROM measures
GROUP BY team, quarter_start
UNION ALL
SELECT team, 'pooled_year'::text, NULL::date,
       count(*) AS throughput,
       count(lead_days) AS items_lt,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days))::numeric, 1) AS lead_median_days,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days))::numeric, 1) AS lead_p85_days,
       count(cycle_days) AS items_ct,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days))::numeric, 1) AS cycle_median_days,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days))::numeric, 1) AS cycle_p85_days,
       count(*) FILTER (WHERE is_old) AS items_old,
       count(*) - count(cycle_days) AS items_without_commitment,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS lead_median_days_excl_old,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY lead_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS lead_p85_days_excl_old,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS cycle_median_days_excl_old,
       round((percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days) FILTER (WHERE is_old IS NOT TRUE))::numeric, 1) AS cycle_p85_days_excl_old
FROM measures
GROUP BY team;

CREATE VIEW flow_app.v_task_without_team_share AS
WITH quarters AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
tasks AS (
    SELECT (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start, (i.team_id IS NULL) AS without_team
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) = 'task'
)
SELECT q.quarter_start,
       count(*) AS tasks_done,
       count(*) FILTER (WHERE x.without_team) AS tasks_without_team,
       round(100.0 * count(*) FILTER (WHERE x.without_team) / count(*), 1) AS share_percent
FROM tasks x JOIN quarters q ON q.quarter_start = x.quarter_start
GROUP BY q.quarter_start;

CREATE VIEW flow_app.v_team_ready_queue AS
WITH quarters AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
ready_items AS (       -- statut à la fin du trimestre : le dernier passage avant le début du trimestre suivant
    SELECT t.name AS team, q.quarter_start
    FROM quarters q
    JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i ON i.created_at < (q.quarter_start + interval '3 months') AT TIME ZONE 'UTC'
                      AND (i.resolved_at IS NULL OR i.resolved_at >= (q.quarter_start + interval '3 months') AT TIME ZONE 'UTC')
    JOIN flow.teams t ON t.id = i.team_id
    CROSS JOIN LATERAL (
        SELECT x.to_status
        FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
        WHERE x.issue_key = i.key AND x.transitioned_at < (q.quarter_start + interval '3 months') AT TIME ZONE 'UTC'
        ORDER BY x.transitioned_at DESC
        LIMIT 1
    ) latest
    JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(latest.to_status)) AND s.is_ready_queue
    WHERE i.out_of_export_at IS NULL AND lower(i.type) IN ('story', 'task')
)
SELECT team, quarter_start, count(*) AS ready
FROM ready_items
GROUP BY team, quarter_start;

CREATE VIEW flow_app.v_team_blocked_share AS
WITH quarters AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
done_items AS (
    SELECT i.key, i.team_id, t.name AS team, q.quarter_start
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN flow.teams t ON t.id = i.team_id
    JOIN quarters q ON q.quarter_start = (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND lower(i.type) IN ('story', 'task')
),
flagged AS (
    SELECT d.team, d.quarter_start,
           EXISTS (
               SELECT 1
               FROM (SELECT * FROM flow.links z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.source_key, '-[0-9]+$', '')), lower(regexp_replace(z.target_key, '-[0-9]+$', ''))))) l
               JOIN flow.ref_blocking_link_types b ON lower(btrim(b.type)) = lower(btrim(l.link_type))
               JOIN (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) other ON other.out_of_export_at IS NULL AND other.team_id IS NOT NULL AND other.team_id <> d.team_id
                                     AND other.key = CASE WHEN l.source_key = d.key THEN l.target_key ELSE l.source_key END
               WHERE (l.source_key = d.key OR l.target_key = d.key)
                 AND ((b.direction = 'blocks'    AND ((l.source_key = other.key AND l.direction = 'outward')
                                                      OR (l.source_key = d.key AND l.direction = 'inward')))
                   OR (b.direction = 'waits_for' AND ((l.source_key = d.key AND l.direction = 'outward')
                                                      OR (l.source_key = other.key AND l.direction = 'inward'))))
           ) AS is_blocked
    FROM done_items d
)
SELECT team, quarter_start,
       count(*) AS blocked_n,
       count(*) FILTER (WHERE is_blocked) AS blocked,
       round(100.0 * count(*) FILTER (WHERE is_blocked) / count(*), 1) AS share_percent
FROM flagged
GROUP BY team, quarter_start;

CREATE VIEW flow_app.v_unplanned_share AS
WITH quarters AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
done_items AS (
    SELECT q.quarter_start,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))) AS is_unplanned
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN quarters q ON q.quarter_start = (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND (lower(i.type) IN ('story', 'task')
           OR EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))))
)
SELECT quarter_start,
       count(*) AS unplanned_n,
       count(*) FILTER (WHERE is_unplanned) AS unplanned,
       round(100.0 * count(*) FILTER (WHERE is_unplanned) / count(*), 1) AS share_percent
FROM done_items
GROUP BY quarter_start;

CREATE VIEW flow_app.v_team_flow_inout AS
WITH quarters AS (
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
           (lower(i.status_category) = 'done' AND i.resolved_at IS NOT NULL) AS is_done
    FROM (SELECT z.key, z.project, z.type, z.status, z.status_category, z.created_at, z.resolved_at, z.resolution, z.status_category_changed_at, z.story_points, z.updated_at, z.team_id, z.parent_key, z.has_history, z.out_of_export_at FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    LEFT JOIN flow.teams t ON t.id = i.team_id          -- rattachement par l'équipe du ticket seulement : jamais par lien, parent ou épic
    WHERE i.out_of_export_at IS NULL
      AND lower(i.type) NOT IN ('epic', 'initiative')
),
events AS (
    SELECT p.team, p.type_group, (date_trunc('quarter', p.created_at AT TIME ZONE 'UTC'))::date AS quarter_start, 1 AS was_created, 0 AS was_done
    FROM population p
    WHERE p.type_group IS NOT NULL
    UNION ALL
    SELECT p.team, p.type_group, (date_trunc('quarter', p.resolved_at AT TIME ZONE 'UTC'))::date, 0, 1
    FROM population p
    WHERE p.type_group IS NOT NULL AND p.is_done
),
per_team AS (
    SELECT e.team, e.quarter_start, e.type_group, sum(e.was_created)::bigint AS created, sum(e.was_done)::bigint AS done
    FROM events e
    JOIN quarters q ON q.quarter_start = e.quarter_start
    GROUP BY e.team, e.quarter_start, e.type_group
)
SELECT team, quarter_start, type_group, created, done
FROM per_team
UNION ALL
SELECT '(produit)'::text, quarter_start, type_group, sum(created)::bigint, sum(done)::bigint
FROM per_team
GROUP BY quarter_start, type_group;

CREATE VIEW flow_app.v_epic_governance_wait AS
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
)
SELECT b.period, b.epics_n, b.skipped_governance_n, b.truncated_history_n, b.median_days, b.p85_days, b.median_share_pct, b.p85_share_pct
FROM brut b
WHERE (SELECT o.ok FROM ok o) AND EXISTS (SELECT 1 FROM flow.forbidden_projects)      -- verrou : liste vide, aucune ligne
ORDER BY b.k;

CREATE VIEW flow_app.v_wip_flow_weekly AS
WITH semaines AS (
    SELECT n.k::integer AS k, date_trunc('week', now() AT TIME ZONE 'UTC') - make_interval(weeks => n.k::integer) AS debut
    FROM generate_series(1, 52) AS n(k)       -- les 52 dernières semaines ISO complètes : la semaine en cours n'y est jamais
), elements AS (
    SELECT i.key,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS defaut,
           (SELECT min(x.transitioned_at)
            FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
            JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
            WHERE x.issue_key = i.key) AS demarre_le,
           i.resolved_at,
           EXISTS (SELECT 1 FROM flow.ref_not_done_resolutions r WHERE lower(btrim(r.resolution)) = lower(btrim(i.resolution))) AS non_fait
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
), evenements AS (
    SELECT date_trunc('week', e.demarre_le AT TIME ZONE 'UTC') AS debut, e.defaut, 1 AS demarre, 0 AS fini, 0 AS abandonne
    FROM elements e
    WHERE e.demarre_le IS NOT NULL
  UNION ALL
    SELECT date_trunc('week', e.resolved_at AT TIME ZONE 'UTC'), e.defaut, 0, 1, 0
    FROM elements e
    WHERE e.resolved_at IS NOT NULL AND NOT e.non_fait AND e.demarre_le IS NOT NULL AND e.demarre_le <= e.resolved_at
  UNION ALL
    SELECT date_trunc('week', e.resolved_at AT TIME ZONE 'UTC'), e.defaut, 0, 0, 1
    FROM elements e
    WHERE e.resolved_at IS NOT NULL AND e.non_fait AND e.demarre_le IS NOT NULL AND e.demarre_le <= e.resolved_at
), par_semaine AS (
    SELECT s.k, to_char(s.debut, 'IYYY-"W"IW') AS week,
           coalesce(sum(v.demarre) FILTER (WHERE NOT v.defaut), 0)::bigint AS started_n,
           coalesce(sum(v.fini) FILTER (WHERE NOT v.defaut), 0)::bigint AS finished_n,
           coalesce(sum(v.abandonne) FILTER (WHERE NOT v.defaut), 0)::bigint AS abandoned_n,
           coalesce(sum(v.demarre) FILTER (WHERE v.defaut), 0)::bigint AS defects_started_n,
           coalesce(sum(v.fini) FILTER (WHERE v.defaut), 0)::bigint AS defects_finished_n,
           coalesce(sum(v.abandonne) FILTER (WHERE v.defaut), 0)::bigint AS defects_abandoned_n
    FROM semaines s
    LEFT JOIN evenements v ON v.debut = s.debut
    GROUP BY s.k, s.debut
), brut AS (
    SELECT p.k, p.week, p.started_n, p.finished_n, p.abandoned_n, p.defects_started_n, p.defects_finished_n, p.defects_abandoned_n
    FROM par_semaine p
  UNION ALL
    SELECT 0, 'pooled_year', sum(p.started_n)::bigint, sum(p.finished_n)::bigint, sum(p.abandoned_n)::bigint,
           sum(p.defects_started_n)::bigint, sum(p.defects_finished_n)::bigint, sum(p.defects_abandoned_n)::bigint
    FROM par_semaine p
)
SELECT b.week, b.started_n, b.finished_n, b.abandoned_n, b.defects_started_n, b.defects_finished_n, b.defects_abandoned_n
FROM brut b
WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects)      -- verrou du projet interdit : liste vide, aucune ligne
ORDER BY b.k DESC;      -- les semaines de la plus ancienne à la dernière complète, puis l'année groupée

CREATE VIEW flow_app.v_team_backlog_age AS
WITH trimestres AS (
    SELECT q::date AS quarter_start, ((q::date + interval '3 months') AT TIME ZONE 'UTC') AS fin
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
ouverts AS (
    SELECT t.name AS team, q.quarter_start,
           extract(epoch FROM (q.fin - i.created_at)) / 86400.0 AS age,
           coalesce(
               (SELECT x.to_status
                FROM (SELECT z.* FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
                WHERE x.issue_key = i.key AND x.transitioned_at < q.fin
                ORDER BY x.transitioned_at DESC, x.id DESC
                LIMIT 1),
               (SELECT y.from_status
                FROM (SELECT z.* FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) y
                WHERE y.issue_key = i.key
                ORDER BY y.transitioned_at, y.id
                LIMIT 1),
               i.status) AS statut
    FROM trimestres q
    JOIN (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
      ON i.created_at < q.fin AND (i.resolved_at IS NULL OR i.resolved_at >= q.fin)
    JOIN flow.teams t ON t.id = i.team_id
    WHERE i.out_of_export_at IS NULL
      -- jamais une mesure d'épics ou d'initiatives par équipe : la sorte portfolio de la vue de flow n'atteint pas l'application (R-20261223-24)
      AND lower(i.type) NOT IN ('epic', 'initiative')
      AND (lower(i.type) IN ('story', 'task')
           OR EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))))
),
par_ligne AS (
    SELECT o.team, o.quarter_start, count(*) AS n, count(*) FILTER (WHERE o.age > 365) AS v,
           avg(o.age)::numeric AS moyenne, (percentile_cont(0.5) WITHIN GROUP (ORDER BY o.age))::numeric AS mediane
    FROM ouverts o
    WHERE NOT EXISTS (SELECT 1 FROM flow.ref_flow_statuses s WHERE s.is_committed AND lower(btrim(s.status)) = lower(btrim(o.statut)))
    GROUP BY o.team, o.quarter_start
)
SELECT p.team, 'backlog'::text AS kind, p.quarter_start,
       p.n AS items,
       round(p.moyenne, 1) AS age_mean_days,
       round(p.mediane, 1) AS age_median_days,
       p.v AS items_over_year,
       round(100.0 * p.v / p.n, 1) AS share_percent
FROM par_ligne p;

CREATE VIEW flow_app.v_team_unplanned_share AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
termines AS (
    SELECT t.name AS team, q.quarter_start,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))) AS non_planifie,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS defaut
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN trimestres q ON q.quarter_start = (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date
    LEFT JOIN flow.teams t ON t.id = i.team_id
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND (lower(i.type) IN ('story', 'task')
           OR EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))))
)
SELECT team, quarter_start,
       count(*) AS done,
       count(*) FILTER (WHERE non_planifie) AS unplanned,
       round(100.0 * count(*) FILTER (WHERE non_planifie) / count(*), 1) AS share_percent,
       NULL::numeric AS coverage_percent,
       NULL::bigint AS defects_done,          -- comptes de la couverture : ligne du produit seulement (masking-optional D13)
       NULL::bigint AS defects_with_team
FROM termines
WHERE team IS NOT NULL
GROUP BY team, quarter_start
UNION ALL
SELECT NULL, quarter_start,
       count(*),
       count(*) FILTER (WHERE non_planifie),
       round(100.0 * count(*) FILTER (WHERE non_planifie) / count(*), 1),
       round(100.0 * count(*) FILTER (WHERE defaut AND team IS NOT NULL) / nullif(count(*) FILTER (WHERE defaut), 0), 1),
       count(*) FILTER (WHERE defaut),
       count(*) FILTER (WHERE defaut AND team IS NOT NULL)
FROM termines
GROUP BY quarter_start;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON flow_app.v_team_status,
    flow_app.v_team_lead_time_throughput,
    flow_app.v_task_without_team_share,
    flow_app.v_team_ready_queue,
    flow_app.v_team_blocked_share,
    flow_app.v_unplanned_share,
    flow_app.v_team_flow_inout,
    flow_app.v_epic_governance_wait,
    flow_app.v_wip_flow_weekly,
    flow_app.v_team_backlog_age,
    flow_app.v_team_unplanned_share
    FROM PUBLIC;
GRANT USAGE ON SCHEMA flow_app TO pmzilla_mothra_views;
GRANT SELECT ON flow_app.v_team_status,
    flow_app.v_team_lead_time_throughput,
    flow_app.v_task_without_team_share,
    flow_app.v_team_ready_queue,
    flow_app.v_team_blocked_share,
    flow_app.v_unplanned_share,
    flow_app.v_team_flow_inout,
    flow_app.v_epic_governance_wait,
    flow_app.v_wip_flow_weekly,
    flow_app.v_team_backlog_age,
    flow_app.v_team_unplanned_share
    TO pmzilla_mothra_views;

-- Toutes les vues de flow que ce rôle lisait, l'interne v_team_weekly_resolved comprise.
REVOKE ALL ON flow.v_team_status,
    flow.v_team_lead_time_throughput,
    flow.v_task_without_team_share,
    flow.v_team_ready_queue,
    flow.v_team_blocked_share,
    flow.v_unplanned_share,
    flow.v_team_flow_inout,
    flow.v_epic_governance_wait,
    flow.v_wip_flow_weekly,
    flow.v_team_backlog_age,
    flow.v_team_unplanned_share,
    flow.v_team_weekly_resolved
    FROM pmzilla_mothra_views;
REVOKE EXECUTE ON FUNCTION flow.mask_count(bigint), flow.mask_count_zero(bigint), flow.fuite_serie(bigint[], boolean[]),
    flow.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer),
    flow.propager_bornes(bigint[], bigint[], smallint[], bigint[], integer[], integer[], smallint[], bigint, bigint)
    FROM pmzilla_mothra_views;
GRANT EXECUTE ON FUNCTION flow.closed_quarter_starts(timestamptz),
    flow.status_stays(timestamp with time zone, text, timestamp with time zone[], text[], text[]) TO pmzilla_mothra_views;
