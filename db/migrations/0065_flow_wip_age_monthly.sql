-- Schéma touché : flow_app (vues v_wip_cycle_time_reference et v_wip_age_monthly) ; aucune table, aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Conviction C (change mothra-conviction-wip-age, tranche 1, tâche 9.2 ; conceptions D3, D5, D11 ; H-10, H-17 à H-19) : l'âge du travail en cours à chaque fin de mois et le P85 de référence.
--
-- Sources lues, sous les droits du propriétaire de la vue, jamais par le rôle des vues :
--   flow.ref_flow_statuses          le drapeau d'engagement (is_committed) : le début est la première transition vers un statut engagé
--   flow.ref_not_done_resolutions   les résolutions « non faites » : un élément résolu avec l'une d'elles n'entre pas dans la référence
--   flow.ref_unplanned_types        les types de défaut (genre defect), comptés à part
--   flow.issues et flow.transitions les éléments (hors export exclu) et leurs transitions datées ; la catégorie d'état de l'élément pour le début inconnu (H-18)
--
-- Année groupée (D3) : les 52 dernières semaines ISO complètes, comme la vue hebdomadaire, pour la population de la référence ; les fins de mois sont les 12 derniers mois complets.
-- En cours à une date (D3, H-20) : démarré au plus tard ce jour, ni fini ni abandonné à ce jour, et l'état tenu à la fin de ce jour (arrivée de la dernière transition datée au plus
-- tard de ce jour) n'est pas du segment todo du référentiel ; un état absent du référentiel laisse l'élément en cours. Âge depuis le premier démarrage. Âge et temps de cycle : jours calendaires UTC.
-- Début inconnu : catégorie d'état de l'ensemble du rapport de flux (H-18).
-- Dormant à une date (H-19) : créé 365 jours avant au moins, sans changement de statut pendant ces jours (constante SEUIL_DORMANT_JOURS du rapport de flux).
--
-- Sans masquage (D5) : tout compte est donné, de 0 à 4 compris, sans cellule complémentaire.
-- Minimum des statistiques (fiabilité, pas masquage) : médiane à partir de 10 éléments, P85 à partir de 20 ; en dessous, NULL. La référence ne sert aucun compte.
-- Sans référence, ni compte atypique ni médiane sans les atypiques.
-- Une décimale servie (revue N1). La référence est tronquée et non arrondie : sur des âges en jours entiers, la troncature à une décimale désigne les mêmes éléments atypiques.
-- Avant la troncature, le bruit du calcul flottant est effacé à six décimales (revue N8) : sinon un P85 exact de 7 jours, calculé 6,99999999999999, serait servi 6,9.
--
-- Droits : SELECT au seul rôle pmzilla_mothra_views, rien d'autre.
-- Remplace : rien (vues neuves). Retrait : les vues, quand la conviction C n'est plus servie.

SET LOCAL ROLE pmzilla_owner;

CREATE VIEW flow_app.v_wip_cycle_time_reference AS
WITH items AS (
    SELECT i.key, i.created_at, i.resolved_at, i.status_category,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS is_defect,
           (SELECT min(x.transitioned_at)
            FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
            JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
            WHERE x.issue_key = i.key) AS started_at,
           EXISTS (SELECT 1 FROM flow.ref_not_done_resolutions r WHERE lower(btrim(r.resolution)) = lower(btrim(i.resolution))) AS not_done
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
), finished AS (
    SELECT (e.resolved_at AT TIME ZONE 'UTC')::date - (e.started_at AT TIME ZONE 'UTC')::date AS cycle_days
    FROM items e
    WHERE NOT e.is_defect AND NOT e.not_done AND e.started_at <= e.resolved_at
      AND date_trunc('week', e.resolved_at AT TIME ZONE 'UTC') >= date_trunc('week', now() AT TIME ZONE 'UTC') - make_interval(weeks => 52)
      AND date_trunc('week', e.resolved_at AT TIME ZONE 'UTC') < date_trunc('week', now() AT TIME ZONE 'UTC')
)
SELECT 'pooled_year'::text AS period,
       CASE WHEN count(*) >= 20 THEN trunc(round((percentile_cont(0.85) WITHIN GROUP (ORDER BY cycle_days))::numeric, 6), 1) END AS p85_cycle_days
FROM finished
HAVING EXISTS (SELECT 1 FROM flow.forbidden_projects);      -- verrou du projet interdit : liste vide, aucune ligne

CREATE VIEW flow_app.v_wip_age_monthly AS
WITH months AS (
    SELECT (date_trunc('month', now() AT TIME ZONE 'UTC') - make_interval(months => n.k::integer) - interval '1 day')::date AS month_end
    FROM generate_series(0, 11) AS n(k)
), items AS (
    SELECT i.key, i.created_at, i.resolved_at, i.status_category,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS is_defect,
           (SELECT min(x.transitioned_at)
            FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
            JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
            WHERE x.issue_key = i.key) AS started_at,
           EXISTS (SELECT 1 FROM flow.ref_not_done_resolutions r WHERE lower(btrim(r.resolution)) = lower(btrim(i.resolution))) AS not_done
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
), states AS (
    SELECT m.month_end, e.is_defect,
           coalesce((e.started_at AT TIME ZONE 'UTC')::date <= m.month_end, false)
             AND NOT coalesce((e.resolved_at AT TIME ZONE 'UTC')::date <= m.month_end AND e.started_at <= e.resolved_at, false)
             AND NOT coalesce((SELECT s.segment = 'todo'
                               FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
                               LEFT JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status))
                               WHERE x.issue_key = e.key AND (x.transitioned_at AT TIME ZONE 'UTC')::date <= m.month_end
                               ORDER BY x.transitioned_at DESC, x.id DESC
                               LIMIT 1), false) AS in_progress,
           m.month_end - (e.started_at AT TIME ZONE 'UTC')::date AS age_days,
           (e.created_at AT TIME ZONE 'UTC')::date <= m.month_end - 365
             AND NOT EXISTS (SELECT 1 FROM flow.transitions t WHERE t.issue_key = e.key
                             AND (t.transitioned_at AT TIME ZONE 'UTC')::date > m.month_end - 365
                             AND (t.transitioned_at AT TIME ZONE 'UTC')::date <= m.month_end) AS dormant,
           e.started_at IS NULL AND e.resolved_at IS NULL AND (e.created_at AT TIME ZONE 'UTC')::date <= m.month_end
             AND lower(btrim(e.status_category)) IN ('in progress', 'en cours') AS start_unknown
    FROM months m
    CROSS JOIN items e
), counts AS (
    SELECT m.month_end, r.p85_cycle_days AS reference_days,
           count(*) FILTER (WHERE s.in_progress AND NOT s.is_defect) AS wip,
           count(*) FILTER (WHERE s.in_progress AND NOT s.is_defect AND s.age_days > r.p85_cycle_days) AS atypical,
           count(*) FILTER (WHERE s.in_progress AND NOT s.is_defect AND s.dormant) AS dormant,
           count(*) FILTER (WHERE s.start_unknown AND NOT s.is_defect) AS start_unknown,
           count(*) FILTER (WHERE s.in_progress AND s.is_defect) AS defects_wip,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY s.age_days) FILTER (WHERE s.in_progress AND NOT s.is_defect) AS median_age,
           percentile_cont(0.85) WITHIN GROUP (ORDER BY s.age_days) FILTER (WHERE s.in_progress AND NOT s.is_defect) AS p85_age,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY s.age_days) FILTER (WHERE s.in_progress AND NOT s.is_defect AND s.age_days <= r.p85_cycle_days) AS median_without
    FROM months m
    CROSS JOIN flow_app.v_wip_cycle_time_reference r
    LEFT JOIN states s ON s.month_end = m.month_end
    GROUP BY m.month_end, r.p85_cycle_days
)
SELECT to_char(c.month_end, 'YYYY-MM-DD') AS month_end,
       c.wip AS wip_n,
       CASE WHEN c.reference_days IS NOT NULL THEN c.atypical END AS atypical_n,
       c.dormant AS dormant_n,
       c.start_unknown AS start_unknown_n,
       c.defects_wip AS defects_wip_n,
       CASE WHEN c.wip >= 10 THEN round(c.median_age::numeric, 1) END AS median_age_days,
       CASE WHEN c.wip >= 20 THEN round(c.p85_age::numeric, 1) END AS p85_age_days,
       CASE WHEN c.reference_days IS NOT NULL AND c.wip - c.atypical >= 10 THEN round(c.median_without::numeric, 1) END AS median_age_without_atypical_days
FROM counts c
WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects)      -- verrou du projet interdit
ORDER BY c.month_end;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON flow_app.v_wip_cycle_time_reference, flow_app.v_wip_age_monthly FROM PUBLIC;
GRANT SELECT ON flow_app.v_wip_cycle_time_reference, flow_app.v_wip_age_monthly TO pmzilla_mothra_views;
