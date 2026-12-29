-- Schéma touché : flow (une vue interne flow.v_t3_withheld redéfinie, deux vues agrégées recréées avec les mêmes colonnes dans le même ordre, un commentaire de vue) ; aucune donnée, aucune table,
-- aucune fonction, aucun rôle, aucun mot de passe.
-- Décision de l'auteur R-20261122-21 (option B) : les suites de trimestres voisins de la relation T3. Le débit d'un trimestre est la somme des cellules hebdomadaires Story et Task de ses
-- semaines ; la relation d'une suite de deux trimestres voisins ou plus (la fenêtre en compte trois, donc au plus deux paires et une suite de trois) a la même forme : S = la somme des débits de
-- la suite moins les cellules publiées de ses semaines. Une relation par trimestre laisse lire, par une chaîne de relations qui se recouvrent, des cellules masquées de 1 à 4 ; la règle (b) de
-- masking-sums D17 s'applique donc aussi à chaque suite, avec les mêmes conditions.
--
--   flow.v_t3_withheld (team, quarter_start)   les équipes et les trimestres dont les lignes hebdomadaires Story et Task sont retirées : ceux de la règle par trimestre de 0040, et ceux de
--                                              chaque suite en échec. Une suite n'est jugée que si aucun de ses trimestres n'est retiré par la règle par trimestre ; chaque suite est
--                                              jugée contre ces seuls retraits, aucune n'est rejugée après l'échec d'une autre. Tous les trimestres d'une suite en échec sont retirés.
--                                              Vue interne : propriétaire seul, aucun rôle n'a de droit dessus ; les deux vues ci-dessous la lisent avec les droits de leur propriétaire.
--   flow.v_team_weekly_resolved                 recréée mot pour mot depuis 0055 (sa dernière définition, filtre forbidden_projects compris, incident H-04) : les lignes Story et Task d'un trimestre retiré sont absentes.
--   flow.v_team_lead_time_throughput            recréée mot pour mot depuis 0055 (sa dernière définition, filtre forbidden_projects compris) : le débit d'un trimestre retiré est masqué.
--
-- Au plancher seulement : les seuils relevés, la barrière et la règle de la zone Z ne sont appliqués que dans tools/flow_views.py et dans mothra/contract/src/masquage.ts, jamais dans la base ;
-- cette vue est la première évaluation de l'union de leur boucle, celle du plancher (T = 5, lo = 1, hi = 4). Les semaines sont des lundis UTC (date_trunc('week')), comme dans 0030.
-- T3-READINGS: the two weeks straddling a quarter limit are each counted in the quarter or not (four readings); a reading whose S is outside [k * lo, k * hi] is dropped as inconsistent; the rows are published only when every reading left passes.
-- T3-CONDITIONS: publish only when k >= 2 and S >= T and S != k * lo and S != k * hi, with S = n - the visible weekly cells, k the masked rows, lo and hi from BORNES.
-- T3-RUNS: a run is two or more neighbouring quarters of the window, none withheld by the per-quarter rule at the threshold; rule (b) applies to its relation (S = the throughputs of the run minus the published weekly cells of its weeks, a straddling week between two quarters of the run counted whole, the two end weeks read under the four readings); when a run fails, every quarter of it is withheld.
--
-- Marqueur : le commentaire de flow.v_t3_withheld est le texte exact « T3-SUITES 1 » ; le lecteur (tools/flow_views.py, garde de la migration appliquée) refuse les deux vues tant que la base ne le donne pas.
-- Toute migration ultérieure qui recrée l'une des trois vues pose de nouveau le commentaire dans le même fichier. Le nom de ce marqueur ne dit rien du change qui le porte.
-- flow.masking_version() n'est pas redéfinie : elle reste à 3 pour cette seule migration, une exception à D9 de masking-sums décidée par l'auteur (R-20261122-44). Remplace : pour cette
-- migration seule, « tout changement de masquage relève la version » de D9. Retrait : aucun ; la prochaine migration de masquage qui relève le marqueur couvre ce changement.
-- Jamais plus permissif que 0030 et 0040 : seuls des retraits s'ajoutent. Remplace : rien (la règle par trimestre reste, telle quelle). Retrait : quand le groupe 7 de masking-sums déclare T3 dans
-- son unité avec une règle prouvée qui couvre la chaîne, ou avec l'option C, dans la même branche et sur décision de l'auteur.
-- Droits : la vue interne reste retirée à tous les rôles (CREATE OR REPLACE VIEW conserve les droits et les commentaires des trois vues) ; aucun droit n'est donné ni retiré ici.

SET LOCAL ROLE pmzilla_owner;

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
),
par_trimestre AS (  -- la règle par trimestre de 0040 (D17) : règle (a), débit sous le plancher ; règle (b), une des quatre conditions échoue
    SELECT team, quarter_start
    FROM lectures
    GROUP BY team, quarter_start
    HAVING max(n) < 5
        OR bool_or(k >= 1 AND n - v BETWEEN k AND 4 * k
                   AND NOT (k >= 2 AND n - v >= 5 AND n - v <> k AND n - v <> 4 * k))
),
suites AS (         -- les suites de deux trimestres voisins ou plus de la fenêtre, aucun n'étant retiré par la règle par trimestre ; n est la somme de leurs débits
    SELECT d.team, d.quarter_start AS debut, e.quarter_start AS dernier,
           (SELECT sum(x.n) FROM debit x WHERE x.team = d.team AND x.quarter_start BETWEEN d.quarter_start AND e.quarter_start) AS n
    FROM debit d
    JOIN trimestres qd ON qd.quarter_start = d.quarter_start
    JOIN debit e ON e.team = d.team AND e.quarter_start > d.quarter_start
    JOIN trimestres qe ON qe.quarter_start = e.quarter_start
    WHERE (SELECT count(*) FROM debit x JOIN trimestres qx ON qx.quarter_start = x.quarter_start
            WHERE x.team = d.team AND x.quarter_start BETWEEN d.quarter_start AND e.quarter_start)
          = ((extract(year FROM e.quarter_start) - extract(year FROM d.quarter_start)) * 12
             + extract(month FROM e.quarter_start) - extract(month FROM d.quarter_start)) / 3 + 1          -- tous les trimestres de l'intervalle existent : la suite est voisine
      AND NOT EXISTS (SELECT 1 FROM par_trimestre p
                       WHERE p.team = d.team AND p.quarter_start BETWEEN d.quarter_start AND e.quarter_start)
),
lectures_suites AS (  -- une ligne par suite et lecture des deux semaines à cheval aux extrémités ; une semaine à cheval entre deux trimestres de la suite est comptée en entier
    SELECT u.team, u.debut, u.dernier, u.n,
           count(s.c) FILTER (WHERE s.c < 5) AS k,
           coalesce(sum(s.c) FILTER (WHERE s.c >= 5), 0) AS v
    FROM suites u
    CROSS JOIN (VALUES (false), (true)) AS a(avec_debut)
    CROSS JOIN (VALUES (false), (true)) AS b(avec_fin)
    LEFT JOIN semaines s
           ON s.team = u.team
          AND s.week_start + 7 > u.debut
          AND s.week_start < (u.dernier + interval '3 months')::date
          AND ((s.week_start >= u.debut AND s.week_start + 7 <= (u.dernier + interval '3 months')::date)      -- semaine dans la suite
               OR (s.week_start < u.debut AND a.avec_debut)                                                    -- à cheval sur le début de la suite
               OR (s.week_start + 7 > (u.dernier + interval '3 months')::date AND b.avec_fin))                 -- à cheval sur la fin de la suite
    GROUP BY u.team, u.debut, u.dernier, u.n, a.avec_debut, b.avec_fin
),
suites_en_echec AS (
    SELECT team, debut, dernier
    FROM lectures_suites
    GROUP BY team, debut, dernier
    HAVING bool_or(k >= 1 AND n - v BETWEEN k AND 4 * k
                   AND NOT (k >= 2 AND n - v >= 5 AND n - v <> k AND n - v <> 4 * k))
)
SELECT team, quarter_start FROM par_trimestre
UNION
SELECT x.team, x.quarter_start
FROM suites_en_echec f
JOIN debit x ON x.team = f.team AND x.quarter_start BETWEEN f.debut AND f.dernier
JOIN trimestres q ON q.quarter_start = x.quarter_start;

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

COMMENT ON VIEW flow.v_t3_withheld IS 'T3-SUITES 1';

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
