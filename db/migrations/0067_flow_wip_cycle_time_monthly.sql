-- Schéma touché : flow_app (vue v_wip_cycle_time_monthly) ; aucune table, aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Conviction "un travail en cours élevé allonge le temps de cycle" (change mothra-conviction-wip-cycle-time, tâche 4.1 ; conception D2, D8).
--
-- Une ligne par fin de mois de flow_app.v_wip_age_monthly. Le mois de Ek tient les éléments finis après E(k-1) et au plus tard à Ek (dates UTC),
-- soit ceux dont la date de résolution est dans le mois de Ek.
-- Population de flow_app.v_wip_cycle_time_reference (0065) : sans les défauts ni les résolutions « non faites », début connu au plus tard à la résolution ;
-- éléments hors export exclus, verrou du projet interdit.
-- finished_n : toujours donné, de 0 à 4 compris (R-20261224-01) ; aucun masquage dans la vue.
-- Minimum des statistiques (fiabilité, pas masquage) : médiane à partir de 10 éléments, P85 à partir de 20 ; en dessous, NULL.
-- Une décimale, arrondie (bruit du calcul flottant effacé à six décimales avant).
--
-- Droits : SELECT au seul rôle pmzilla_mothra_views, rien d'autre.
-- Remplace : rien (vue neuve). Retrait : la vue, quand la conviction n'est plus servie.

SET LOCAL ROLE pmzilla_owner;

CREATE VIEW flow_app.v_wip_cycle_time_monthly AS
WITH items AS (
    SELECT i.resolved_at,
           EXISTS (SELECT 1 FROM flow.ref_unplanned_types u WHERE u.kind = 'defect' AND lower(btrim(u.type)) = lower(btrim(i.type))) AS is_defect,
           (SELECT min(x.transitioned_at)
            FROM (SELECT * FROM flow.transitions z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(regexp_replace(z.issue_key, '-[0-9]+$', ''))))) x
            JOIN flow.ref_flow_statuses s ON lower(btrim(s.status)) = lower(btrim(x.to_status)) AND s.is_committed
            WHERE x.issue_key = i.key) AS started_at,
           EXISTS (SELECT 1 FROM flow.ref_not_done_resolutions r WHERE lower(btrim(r.resolution)) = lower(btrim(i.resolution))) AS not_done
    FROM (SELECT z.* FROM flow.issues z WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects) AND NOT EXISTS (SELECT 1 FROM flow.forbidden_projects f WHERE lower(f.project) IN (lower(z.project), lower(regexp_replace(z.key, '-[0-9]+$', ''))))) i
    WHERE i.out_of_export_at IS NULL
), finished AS (
    SELECT to_char((e.resolved_at AT TIME ZONE 'UTC')::date, 'YYYY-MM') AS month,
           (e.resolved_at AT TIME ZONE 'UTC')::date - (e.started_at AT TIME ZONE 'UTC')::date AS cycle_days
    FROM items e
    WHERE NOT e.is_defect AND NOT e.not_done AND e.started_at <= e.resolved_at
)
SELECT m.month_end,
       count(f.cycle_days) AS finished_n,
       CASE WHEN count(f.cycle_days) >= 10 THEN round(round((percentile_cont(0.5) WITHIN GROUP (ORDER BY f.cycle_days))::numeric, 6), 1) END AS median_cycle_days,
       CASE WHEN count(f.cycle_days) >= 20 THEN round(round((percentile_cont(0.85) WITHIN GROUP (ORDER BY f.cycle_days))::numeric, 6), 1) END AS p85_cycle_days
FROM flow_app.v_wip_age_monthly m
LEFT JOIN finished f ON f.month = left(m.month_end, 7)
GROUP BY m.month_end
ORDER BY m.month_end;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON flow_app.v_wip_cycle_time_monthly FROM PUBLIC;
GRANT SELECT ON flow_app.v_wip_cycle_time_monthly TO pmzilla_mothra_views;
