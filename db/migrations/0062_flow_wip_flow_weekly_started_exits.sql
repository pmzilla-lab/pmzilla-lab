-- Schéma touché : flow (vue v_wip_flow_weekly redéfinie) ; aucune table, aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Change mothra-conviction-wip-age, exigence "Started, finished and abandoned items" (R-20261222-115, -116) : un élément fermé sans avoir jamais démarré ne compte ni comme démarré
-- ni comme sorti, défauts compris. La vue de la 0058 le comptait fini. Seule différence avec la 0058 : un élément n'est fini que s'il avait démarré au plus tard à sa résolution
-- (la condition déjà posée à l'abandon). Sources, colonnes, masquage sous 5 (flow.mask_count et flow.d2_a1n) et verrou du projet interdit : ceux de la 0058.
-- RELATION-A1N started_n + finished_n + abandoned_n + defects_started_n + defects_finished_n + defects_abandoned_n = chacun, la ligne pooled_year, somme des semaines de la colonne
--
-- Droits : CREATE OR REPLACE VIEW garde ceux posés par la 0058 (SELECT aux rôles des vues de flow et de Mothra, rien d'autre) ; aucun GRANT ni REVOKE ici.
-- Remplace : la définition de flow.v_wip_flow_weekly de la 0058 (fichier inchangé). Retrait : la vue, quand la conviction C n'est plus servie.

SET LOCAL ROLE pmzilla_owner;

CREATE OR REPLACE VIEW flow.v_wip_flow_weekly AS
WITH weeks AS (
    SELECT n.k::integer AS k, date_trunc('week', now() AT TIME ZONE 'UTC') - make_interval(weeks => n.k::integer) AS week_start
    FROM generate_series(1, 52) AS n(k)       -- les 52 dernières semaines ISO complètes : la semaine en cours n'y est jamais
), items AS (
    SELECT i.key,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS is_defect,
           (SELECT min(x.transitioned_at)
            FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
            JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
            WHERE x.issue_key = i.key) AS started_at,
           i.resolved_at,
           EXISTS (SELECT 1 FROM flow.ref_not_done_resolutions r WHERE lower(btrim(r.resolution)) = lower(btrim(i.resolution))) AS not_done
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
), events AS (
    SELECT date_trunc('week', e.started_at AT TIME ZONE 'UTC') AS week_start, e.is_defect, 1 AS started, 0 AS finished, 0 AS abandoned
    FROM items e
    WHERE e.started_at IS NOT NULL
  UNION ALL
    SELECT date_trunc('week', e.resolved_at AT TIME ZONE 'UTC'), e.is_defect, 0, CASE WHEN e.not_done THEN 0 ELSE 1 END, CASE WHEN e.not_done THEN 1 ELSE 0 END
    FROM items e
    WHERE e.resolved_at IS NOT NULL AND e.started_at IS NOT NULL AND e.started_at <= e.resolved_at      -- aucune sortie sans démarrage
), per_week AS (
    SELECT s.k, to_char(s.week_start, 'IYYY-"W"IW') AS week,
           coalesce(sum(v.started) FILTER (WHERE NOT v.is_defect), 0)::bigint AS started_n,
           coalesce(sum(v.finished) FILTER (WHERE NOT v.is_defect), 0)::bigint AS finished_n,
           coalesce(sum(v.abandoned) FILTER (WHERE NOT v.is_defect), 0)::bigint AS abandoned_n,
           coalesce(sum(v.started) FILTER (WHERE v.is_defect), 0)::bigint AS defects_started_n,
           coalesce(sum(v.finished) FILTER (WHERE v.is_defect), 0)::bigint AS defects_finished_n,
           coalesce(sum(v.abandoned) FILTER (WHERE v.is_defect), 0)::bigint AS defects_abandoned_n
    FROM weeks s
    LEFT JOIN events v ON v.week_start = s.week_start
    GROUP BY s.k, s.week_start
), totals AS (
    SELECT p.k, p.week, p.started_n, p.finished_n, p.abandoned_n, p.defects_started_n, p.defects_finished_n, p.defects_abandoned_n
    FROM per_week p
  UNION ALL
    SELECT 0, 'pooled_year', sum(p.started_n)::bigint, sum(p.finished_n)::bigint, sum(p.abandoned_n)::bigint,
           sum(p.defects_started_n)::bigint, sum(p.defects_finished_n)::bigint, sum(p.defects_abandoned_n)::bigint
    FROM per_week p
), cells AS (
    SELECT b.k, c.n::integer AS c,
           CASE c.n WHEN 1 THEN b.started_n WHEN 2 THEN b.finished_n WHEN 3 THEN b.abandoned_n
                    WHEN 4 THEN b.defects_started_n WHEN 5 THEN b.defects_finished_n ELSE b.defects_abandoned_n END AS val
    FROM totals b
    CROSS JOIN generate_series(1, 6) AS c(n)
), relation AS (
    -- A1 (règle a1n) sur « année groupée = somme des semaines », colonne par colonne ; les termes sont tous les termes de la colonne, les masqués d'avant valant de 0 à 4
    SELECT x.c, u.k, u.v
    FROM (SELECT l.c, array_agg(l.k ORDER BY l.k) AS ks,
                 flow.d2_a1n(t.val, array_agg(l.val ORDER BY l.k), array_agg((l.val >= 5) ORDER BY l.k),
                             array_agg(0::bigint ORDER BY l.k), array_agg(4::bigint ORDER BY l.k), 5) AS res
          FROM cells l
          JOIN cells t ON t.c = l.c AND t.k = 0
          WHERE l.k > 0 AND t.val >= 5
          GROUP BY l.c, t.val) x,
         unnest(x.ks, x.res) AS u(k, v)
), verdicts AS (
    -- total de l'année groupée sous 5 (zéro compris) : masqué, et toutes les semaines de la colonne le sont ; sinon des semaines masquées sous un total masqué se liraient
    SELECT l.k, l.c, coalesce(r.v, l.val >= 5) AND NOT (l.k > 0 AND t.val < 5) AS v
    FROM cells l
    JOIN cells t ON t.c = l.c AND t.k = 0
    LEFT JOIN relation r ON r.c = l.c AND r.k = l.k
), visibility AS (
    SELECT f.k,
           bool_and(f.v) FILTER (WHERE f.c = 1) AS v1, bool_and(f.v) FILTER (WHERE f.c = 2) AS v2, bool_and(f.v) FILTER (WHERE f.c = 3) AS v3,
           bool_and(f.v) FILTER (WHERE f.c = 4) AS v4, bool_and(f.v) FILTER (WHERE f.c = 5) AS v5, bool_and(f.v) FILTER (WHERE f.c = 6) AS v6
    FROM verdicts f
    GROUP BY f.k
)
SELECT b.week AS week,
       flow.mask_count(CASE WHEN w.v1 THEN b.started_n END) AS started_n,
       flow.mask_count(CASE WHEN w.v2 THEN b.finished_n END) AS finished_n,
       flow.mask_count(CASE WHEN w.v3 THEN b.abandoned_n END) AS abandoned_n,
       flow.mask_count(CASE WHEN w.v4 THEN b.defects_started_n END) AS defects_started_n,
       flow.mask_count(CASE WHEN w.v5 THEN b.defects_finished_n END) AS defects_finished_n,
       flow.mask_count(CASE WHEN w.v6 THEN b.defects_abandoned_n END) AS defects_abandoned_n
FROM totals b
JOIN visibility w ON w.k = b.k
WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects)      -- verrou du projet interdit : liste vide, aucune ligne (la série de semaines ne sort jamais seule)
ORDER BY b.k DESC;      -- les semaines de la plus ancienne à la dernière complète, puis l'année groupée

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
