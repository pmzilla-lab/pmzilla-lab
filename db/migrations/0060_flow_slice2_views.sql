-- Schéma touché : flow (deux vues agrégées neuves, lecture seule : v_team_backlog_age et v_team_unplanned_share) ; aucune donnée, aucune table, aucun rôle créé, aucun
-- mot de passe. Change mothra-slice-2, tâches 26.1 et 65.1, conception D1 et D2.
--
-- v_team_backlog_age : par équipe, sorte (backlog ou portfolio) et fin de chacun des trois derniers trimestres clos, les éléments créés avant cette fin, pas résolus à
-- cette fin et pas engagés (dernier statut à la date ou avant ; sinon le statut de départ de la première transition postérieure ; sinon le statut courant), leur âge
-- moyen et médian en jours, le nombre et la part de plus de 365 jours. quarter_start est le premier jour du trimestre clos dont la fin est lue. Sorte portfolio : les
-- types que v_team_flow_inout écarte. Aucun élément n'est rattaché par un autre : seule l'équipe du ticket compte.
-- Masquage : compte sous 5 masqué ; compte et part de plus d'un an, âge moyen et âge médian (ils diraient de quel côté est la part, R-20261222-130) masqués dès
-- qu'une des deux parts (plus d'un an, le reste) est sous 5, zéro compris. Aucun total n'est publié par la vue ni par une autre sur cette population : aucune relation entre lignes à compléter.
--
-- v_team_unplanned_share : par équipe et trimestre clos, les éléments terminés et les non planifiés, population de v_unplanned_share ; une ligne du produit (team
-- nulle) porte en plus la couverture : part des défauts terminés qui portent une équipe. Masquage : les deux parts (non planifiés, planifiés) comme
-- v_unplanned_share ; les lignes d'équipe sont complétées contre le total du produit (le même que v_unplanned_share, publié), colonne par colonne (terminés, non
-- planifiés, planifiés) : la règle A1 (k >= 2, S >= 5, S différent de la somme des bornes) ; les éléments sans équipe sont un terme de la relation, caché quand
-- leur compte est de 1 à 4. Ce terme ne compte pas pour atteindre les deux : une seule équipe cachée fait tomber toutes les cellules d'équipe du trimestre
-- (la règle apprendrait sinon que le terme sans équipe vaut de 1 à 4, et le compte de l'équipe se déduirait). Dans la relation des planifiés, une équipe sans aucun
-- planifié n'est pas un terme caché : son zéro se lit (aucune ligne dans la vue bloquée), elle ne compte ni pour les deux équipes exigées ni dans la borne haute. Une relation qui échoue masque toutes les cellules d'équipe de la colonne. Une relation échoue aussi quand le reste
-- égale la somme des minimums lisibles des termes cachés, chacun vaudrait alors son minimum. Terminés : les stories et tâches terminées de l'équipe (publiées
-- par v_team_blocked_share) si elles sont au moins 5, sinon 1 ; le reste égal au nombre de termes cachés échoue toujours. La borne « 4 par terme caché » ne s'applique pas quand une
-- équipe cachée a au moins 5 stories et tâches terminées lisibles. Non planifiés : 1 pour une équipe
-- sans aucune story ni tâche terminée (aucune ligne dans la vue bloquée), sinon 0. Terme sans équipe caché : 1.
-- Quand toutes les cellules d'équipe d'un trimestre sont masquées, la vue ne rend aucune ligne d'équipe pour ce trimestre : la seule présence des lignes,
-- croisée avec les totaux publiés, redonnerait des comptes. Une ligne absente se lit « masqué ».
-- Les terminés d'une équipe sont masqués dès que ses non planifiés le sont : v_team_blocked_share sert les stories et tâches terminées de la même équipe au même
-- trimestre, et la différence redonnerait le compte masqué. De même sur la ligne du produit : ses terminés sont masqués avec ses non planifiés. Limite déclarée :
-- v_unplanned_share (0055) publie toujours ce total, que les stories et tâches terminées de v_team_blocked_share peuvent croiser.
--
-- Verrou du projet interdit (0055) : chaque lecture d'une table de tickets passe par la même table privée des lignes d'un projet interdit ; liste vide, aucune ligne.
-- Remplace : rien (vues neuves). Retrait : quand Mothra ne sert plus l'hypothèse 2 ni l'explication du travail non planifié par équipe.

SET LOCAL ROLE pmzilla_owner;

CREATE VIEW flow.v_team_backlog_age AS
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
    WHERE NOT EXISTS (SELECT 1 FROM flow.ref_flow_statuses s WHERE s.is_committed AND lower(btrim(s.status)) = lower(btrim(o.statut)))
    GROUP BY o.team, o.kind, o.quarter_start
)
SELECT p.team, p.kind, p.quarter_start,
       flow.mask_count(p.n) AS items,
       CASE WHEN p.v >= 5 AND p.n - p.v >= 5 THEN round(p.moyenne, 1) END AS age_mean_days,
       CASE WHEN p.v >= 5 AND p.n - p.v >= 5 THEN round(p.mediane, 1) END AS age_median_days,
       flow.mask_count(CASE WHEN p.n - p.v >= 5 THEN p.v END) AS items_over_year,
       CASE WHEN p.v >= 5 AND p.n - p.v >= 5 THEN round(100.0 * p.v / p.n, 1) END AS share_percent
FROM par_ligne p;

CREATE VIEW flow.v_team_unplanned_share AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q
),
termines AS (
    SELECT t.name AS team, q.quarter_start,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))) AS non_planifie,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS defaut,
           lower(i.type) IN ('story', 'task') AS story      -- population de v_team_blocked_share
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    JOIN trimestres q ON q.quarter_start = (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date
    LEFT JOIN flow.teams t ON t.id = i.team_id
    WHERE i.out_of_export_at IS NULL
      AND lower(i.status_category) = 'done'
      AND i.resolved_at IS NOT NULL
      AND (lower(i.type) IN ('story', 'task')
           OR EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE lower(btrim(u.type)) = lower(btrim(i.type))))
),
produit AS (
    SELECT quarter_start, count(*) AS n, count(*) FILTER (WHERE non_planifie) AS u,
           count(*) FILTER (WHERE defaut) AS defauts, count(*) FILTER (WHERE defaut AND team IS NOT NULL) AS defauts_avec_equipe
    FROM termines
    GROUP BY quarter_start
),
equipes AS (
    SELECT team, quarter_start, count(*) AS n, count(*) FILTER (WHERE non_planifie) AS u, count(*) FILTER (WHERE story) AS s
    FROM termines
    WHERE team IS NOT NULL
    GROUP BY team, quarter_start
),
termes AS (          -- les termes des relations « total du produit = équipes + sans équipe »
    SELECT e.quarter_start, e.team, e.n, e.u, false AS sans,
           CASE WHEN e.s >= 5 THEN e.s ELSE 1 END AS low_done, CASE WHEN e.s = 0 THEN 1 ELSE 0 END AS low_unplanned     -- minimums lisibles d'un terme caché
    FROM equipes e
  UNION ALL
    SELECT p.quarter_start, NULL, (p.n - coalesce(sum(e.n), 0))::bigint, (p.u - coalesce(sum(e.u), 0))::bigint, true, 1, 1
    FROM produit p
    LEFT JOIN equipes e ON e.quarter_start = p.quarter_start
    GROUP BY p.quarter_start, p.n, p.u
),
marques AS (         -- visibilité avant la règle A1 : primaire, et les deux parts
    SELECT x.quarter_start, x.team, x.n, x.u, x.n - x.u AS r, x.sans, x.low_done, x.low_unplanned,
           CASE WHEN x.sans THEN x.n = 0 OR x.n >= 5 ELSE x.n >= 5 AND x.u >= 5 AND x.n - x.u >= 5 END AS vis_n
    FROM termes x
),
relation_termines AS (
    SELECT m.quarter_start,
           count(*) FILTER (WHERE NOT m.vis_n) = 0
           OR (count(*) FILTER (WHERE NOT m.vis_n AND NOT m.sans) >= 2     -- deux équipes : le terme sans équipe ne compte pas
               AND p.n - coalesce(sum(m.n) FILTER (WHERE m.vis_n), 0) >= 5
               AND p.n - coalesce(sum(m.n) FILTER (WHERE m.vis_n), 0) <> count(*) FILTER (WHERE NOT m.vis_n)      -- borne basse : 1 par terme caché
               AND p.n - coalesce(sum(m.n) FILTER (WHERE m.vis_n), 0) <> coalesce(sum(m.low_done) FILTER (WHERE NOT m.vis_n), 0)     -- et les minimums lisibles
               AND (bool_or(m.low_done >= 5) FILTER (WHERE NOT m.vis_n)
                    OR p.n - coalesce(sum(m.n) FILTER (WHERE m.vis_n), 0) <> 4 * count(*) FILTER (WHERE NOT m.vis_n))) AS tient
    FROM marques m
    JOIN produit p ON p.quarter_start = m.quarter_start
    GROUP BY m.quarter_start, p.n
),
vus AS (             -- un terme sans équipe de 0, ou d'au moins 5 sur ses deux parts, se lit par différence sans rien donner de masqué
    SELECT m.quarter_start, m.team, m.u, m.r, m.sans, m.low_unplanned,
           CASE WHEN m.sans THEN (m.u = 0 OR m.u >= 5) ELSE r.tient AND m.vis_n AND m.u >= 5 AND m.r >= 5 END AS vis_u,
           CASE WHEN m.sans THEN (m.r = 0 OR m.r >= 5) ELSE r.tient AND m.vis_n AND m.u >= 5 AND m.r >= 5 END AS vis_r
    FROM marques m
    JOIN relation_termines r ON r.quarter_start = m.quarter_start
),
relation_parts AS (  -- une borne haute de 4 n'est connue que d'un terme sous 5 ; sinon le terme masqué n'en a aucune
    SELECT v.quarter_start,
           (count(*) FILTER (WHERE NOT v.vis_u) = 0
            OR (count(*) FILTER (WHERE NOT v.vis_u) >= 2
                AND p.u - coalesce(sum(v.u) FILTER (WHERE v.vis_u), 0) >= 5
                AND p.u - coalesce(sum(v.u) FILTER (WHERE v.vis_u), 0) <> coalesce(sum(v.low_unplanned) FILTER (WHERE NOT v.vis_u), 0)
                AND (bool_or(v.u >= 5) FILTER (WHERE NOT v.vis_u)
                     OR p.u - coalesce(sum(v.u) FILTER (WHERE v.vis_u), 0) <> 4 * count(*) FILTER (WHERE NOT v.vis_u))))
           AND (count(*) FILTER (WHERE NOT v.vis_r) = 0
                OR (count(*) FILTER (WHERE NOT v.vis_r) >= 2
                    AND (p.n - p.u) - coalesce(sum(v.r) FILTER (WHERE v.vis_r), 0) >= 5
                    AND count(*) FILTER (WHERE NOT v.vis_r AND NOT v.sans AND v.r > 0) >= 2     -- une équipe sans planifié se lit : pas un terme caché
                    AND (bool_or(v.r >= 5) FILTER (WHERE NOT v.vis_r)
                         OR (p.n - p.u) - coalesce(sum(v.r) FILTER (WHERE v.vis_r), 0) <> 4 * count(*) FILTER (WHERE NOT v.vis_r AND (v.sans OR v.r > 0))))) AS tient
    FROM vus v
    JOIN produit p ON p.quarter_start = v.quarter_start
    GROUP BY v.quarter_start, p.n, p.u
),
lignes AS (
    SELECT m.team, m.quarter_start, m.n, m.u, r.tient AND s.tient AND m.vis_n AS vis_n,
           r.tient AND m.vis_n AND s.tient AND m.u >= 5 AND m.r >= 5 AS vis_u,
           NULL::bigint AS defauts, NULL::bigint AS defauts_avec_equipe
    FROM marques m
    JOIN relation_termines r ON r.quarter_start = m.quarter_start
    JOIN relation_parts s ON s.quarter_start = m.quarter_start
    WHERE NOT m.sans
  UNION ALL
    SELECT NULL, p.quarter_start, p.n, p.u, p.u >= 5 AND p.n - p.u >= 5, p.u >= 5 AND p.n - p.u >= 5, p.defauts, p.defauts_avec_equipe
    FROM produit p
),
publiees AS (        -- un trimestre dont toutes les cellules d'équipe sont masquées ne rend aucune ligne d'équipe
    SELECT l.*, bool_or(l.vis_n OR l.vis_u) FILTER (WHERE l.team IS NOT NULL) OVER (PARTITION BY l.quarter_start) AS teams_readable
    FROM lignes l
)
SELECT l.team, l.quarter_start,
       flow.mask_count(CASE WHEN l.vis_n THEN l.n END) AS done,
       flow.mask_count(CASE WHEN l.vis_u THEN l.u END) AS unplanned,
       CASE WHEN l.vis_u AND l.u >= 5 THEN round(100.0 * l.u / l.n, 1) END AS share_percent,
       CASE WHEN l.defauts_avec_equipe >= 5 AND l.defauts - l.defauts_avec_equipe >= 5 THEN round(100.0 * l.defauts_avec_equipe / l.defauts, 1) END AS coverage_percent
FROM publiees l
WHERE l.team IS NULL OR l.teams_readable;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON flow.v_team_backlog_age, flow.v_team_unplanned_share FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT ON flow.v_team_backlog_age, flow.v_team_unplanned_share TO pmzilla_flow_views;
GRANT SELECT ON flow.v_team_backlog_age, flow.v_team_unplanned_share TO pmzilla_mothra_views;
