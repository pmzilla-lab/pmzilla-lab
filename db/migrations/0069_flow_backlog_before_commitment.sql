-- Schéma touché : flow et flow_app (vue v_team_backlog_age redéfinie dans les deux) ; aucune table, aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- R-1117, spec mothra-hypotheses, "Hypothesis 2: what the backlog counts" : le backlog ne compte que les éléments ouverts avant le point d'engagement. Les vues de 0060 et de
-- 0063 n'écartaient que les statuts du segment d'engagement (seul à porter is_committed) : un élément en réalisation, en revue ou en acceptation comptait dans le backlog.
-- Seule différence avec elles : la clause d'exclusion, qui écarte le segment d'engagement et tous les segments suivants (todo, definition, ready, implementation,
-- review_verification, acceptance, done). Sans statut engagé au référentiel, rien n'est écarté, comme avant. Statut lu, colonnes, masquage et verrou du projet interdit :
-- inchangés.
--
-- Droits : CREATE OR REPLACE VIEW garde ceux posés par 0060 et 0063 ; aucun GRANT ni REVOKE ici.
-- Remplace : les définitions de flow.v_team_backlog_age (0060) et de flow_app.v_team_backlog_age (0063), fichiers inchangés. Retrait : les vues, quand Mothra ne sert plus
-- l'hypothèse 2.

SET LOCAL ROLE pmzilla_owner;

CREATE OR REPLACE VIEW flow.v_team_backlog_age AS
WITH trimestres AS (
    SELECT q::date AS quarter_start, ((q::date + interval '3 months') AT TIME ZONE 'UTC') AS fin
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
ouverts AS (
    SELECT t.name AS team, q.quarter_start,
           CASE WHEN lower(i.type) IN ('epic', 'initiative') THEN 'portfolio' ELSE 'backlog' END AS kind,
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
      AND (lower(i.type) IN ('epic', 'initiative')
           OR lower(i.type) IN ('story', 'task')
           OR EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))))
),
par_ligne AS (
    SELECT o.team, o.kind, o.quarter_start, count(*) AS n, count(*) FILTER (WHERE o.age > 365) AS v,
           avg(o.age)::numeric AS moyenne, (percentile_cont(0.5) WITHIN GROUP (ORDER BY o.age))::numeric AS mediane
    FROM ouverts o
    WHERE NOT EXISTS (       -- not at or past the commitment point: its segment is the committed one or a later one, in the order of the flow report
        SELECT 1
        FROM flow.ref_flow_statuses s
        JOIN flow.ref_flow_statuses c ON c.is_committed
        WHERE lower(btrim(s.status)) = lower(btrim(o.statut))
          AND array_position(ARRAY['todo', 'definition', 'ready', 'implementation', 'review_verification', 'acceptance', 'done'], s.segment)
              >= array_position(ARRAY['todo', 'definition', 'ready', 'implementation', 'review_verification', 'acceptance', 'done'], c.segment))
    GROUP BY o.team, o.kind, o.quarter_start
)
SELECT p.team, p.kind, p.quarter_start,
       flow.mask_count(p.n) AS items,
       CASE WHEN p.v >= 5 AND p.n - p.v >= 5 THEN round(p.moyenne, 1) END AS age_mean_days,
       CASE WHEN p.v >= 5 AND p.n - p.v >= 5 THEN round(p.mediane, 1) END AS age_median_days,
       flow.mask_count(CASE WHEN p.n - p.v >= 5 THEN p.v END) AS items_over_year,
       CASE WHEN p.v >= 5 AND p.n - p.v >= 5 THEN round(100.0 * p.v / p.n, 1) END AS share_percent
FROM par_ligne p;

CREATE OR REPLACE VIEW flow_app.v_team_backlog_age AS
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
    WHERE NOT EXISTS (       -- not at or past the commitment point: its segment is the committed one or a later one, in the order of the flow report
        SELECT 1
        FROM flow.ref_flow_statuses s
        JOIN flow.ref_flow_statuses c ON c.is_committed
        WHERE lower(btrim(s.status)) = lower(btrim(o.statut))
          AND array_position(ARRAY['todo', 'definition', 'ready', 'implementation', 'review_verification', 'acceptance', 'done'], s.segment)
              >= array_position(ARRAY['todo', 'definition', 'ready', 'implementation', 'review_verification', 'acceptance', 'done'], c.segment))
    GROUP BY o.team, o.quarter_start
)
SELECT p.team, 'backlog'::text AS kind, p.quarter_start,
       p.n AS items,
       round(p.moyenne, 1) AS age_mean_days,
       round(p.mediane, 1) AS age_median_days,
       p.v AS items_over_year,
       round(100.0 * p.v / p.n, 1) AS share_percent
FROM par_ligne p;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
