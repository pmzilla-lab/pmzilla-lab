-- Schéma touché : flow (une vue agrégée redéfinie, mêmes colonnes dans le même ordre, mêmes droits, même commentaire) ; aucune donnée, aucune table, aucune fonction, aucun rôle, aucun mot de passe.
-- Décision de l'auteur R-20261126-111 (Q1, Q2) : un trimestre masqué masque l'année de sa série.
--
-- Défaut corrigé. Dans la CTE `fuites` de v_team_lead_time_throughput (0040), les comptes de l'année (débit, items_lt, items_ct, items_without_commitment) étaient décidés par
-- flow.fuite_serie, vraie seulement quand les cellules trimestrielles masquées d'une série sont exactement une ou font moins de 5 à elles toutes. Deux ou trois cellules masquées
-- qui font 5 ou plus laissaient l'année visible : un lecteur SQL direct (rôles des vues) lisait l'année et les cellules montrées et en tirait les masquées ((4, 4, 10) donnait 18,
-- (4, 4, 4) donnait 12, items_lt de (9, 9, 10) sur un débit de (10, 10, 20) donnait 28). Le lecteur Python (`_masque_debit` de tools/flow_views.py) et sa copie TypeScript masquent
-- déjà l'année dès qu'un trimestre de la série l'est : ils sont la source de la règle, la vue les suit.
--
-- Règle. f_n, f_m, f_c et f_g deviennent bool_or(NOT d_n), bool_or(NOT d_m), bool_or(NOT d_c) et bool_or(NOT d_g) : le compte de l'année d'une série n'est montré que si aucune
-- cellule trimestrielle de cette série n'est masquée, en plus des règles de 0040 (plancher, paires, séries dépendantes) qui restent écrites telles quelles. Une somme de trimestres
-- masqués n'est jamais publiée. Un zéro lisible de items_without_commitment dans un trimestre (débit et items_ct visibles) est montré par la vue (d_g vrai) et ne compte pas comme
-- cellule masquée de sa série, comme dans le lecteur. f_t3 (inclus désormais dans f_n) et f_o (inclus dans q_o) restent mot pour mot : redondants et sans effet, la copie reste
-- vérifiable contre 0040.
--
-- Effet dans les deux sens. Plus de masquage : tout cas « deux trimestres masqués ou plus » de n et de m, y compris ceux qui ne fuyaient pas. Moins de masquage sur items_ct,
-- items_without_commitment et items_old : le terme de paire de l'année (NOT (m >= 5 AND NOT f_n AND NOT f_m ... AND abs(m - c) BETWEEN 1 AND 4)) devient faux dès qu'un items_lt
-- trimestriel est masqué ; c, g et o de l'année peuvent alors apparaître là où 0040 les masquait. Chacun est une somme de cellules publiées, déjà montrée par le lecteur (parité
-- améliorée) ; aucune valeur de 1 à 4 ne devient visible (R-20261126-125 : une valeur nouvellement visible de 1 à 4 est un arrêt).
--
-- Marqueur : flow.masking_version() reste à 3 (exception à D9 de masking-sums, du genre de R-20261122-44 (2) et de la migration 0036, décidée par l'auteur à R-20261126-111, Q3) :
-- relever la version laisserait `adopt-n` accepter la photo avant les groupes 7 et 8 de masking-sums. Aucune fonction n'est touchée ici, la fonction du marqueur non plus.
--
-- Remplace : flow.fuite_serie dans l'année groupée de cette vue, pour n, m, c et g (la fonction garde l'appelant f_o et ses droits ; son retrait est un nettoyage à part).
-- Retrait : permanent tant que la vue publie une ligne « pooled_year » ; il tombe avec cette ligne, sur décision de l'auteur. La garde statique de la tâche D3 (tests/flow_views) tient
-- la règle : elle échoue sur toute migration ultérieure qui recréerait la vue à partir de 0040.
--
-- La vue repart de sa DERNIÈRE définition (0040), mot pour mot, la CTE `fuites` seule changée. Droits et commentaire : CREATE OR REPLACE VIEW les conserve ; aucun GRANT ni REVOKE ici.
-- Couplage avec la relation T3 (tâche 4.1) : si une migration de la chaîne de T3 recrée cette vue plus tard, elle repart de cette définition et repose le marqueur de sa vue interne.

SET LOCAL ROLE pmzilla_owner;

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
              FROM flow.transitions x
              JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
             WHERE x.issue_key = i.key) AS engage_le
    FROM flow.issues i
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

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
