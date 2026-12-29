-- Schéma touché : flow (vue v_wip_flow_weekly) ; aucune table, aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Conviction C « on démarre plus qu'on ne finit » (change mothra-conviction-wip-age, tranche 0, tâche 5.1 ; conceptions D3, D5, D6, D11 ; H-10) : l'entrée et la sortie du travail en
-- cours par semaine ISO complète de l'année groupée, au périmètre du produit.
--
-- Sources lues (nommées avant toute ligne de SQL, tâche 5.1), sous les droits du propriétaire de la vue, jamais par le rôle des vues :
--   flow.ref_flow_statuses          le drapeau d'engagement des statuts de flux du référentiel (is_committed) : le début d'un élément est sa première transition vers un statut engagé
--   flow.ref_not_done_resolutions   la liste des résolutions « non faites » du référentiel (comparaison sans casse ni blancs autour) : un élément résolu avec l'une d'elles est abandonné
--                                   s'il avait démarré, sinon il n'est rien ; résolu avec une autre, il est fini
--   flow.ref_unplanned_types        les types de défaut configurés (genre defect) : leurs éléments sont comptés à part, jamais ajoutés aux autres
--   flow.issues et flow.transitions les éléments (hors export exclu) et leurs transitions de statut datées
-- Aucun nom de statut, de résolution ou de type n'est écrit ici, aucune correspondance de plus, aucune sentinelle ; la date de création n'est jamais un début (D3).
--
-- Colonnes (le choix de la tranche 0, D6) : week (étiquette ISO IYYY-"W"IW de la semaine, ou pooled_year pour l'année groupée), started_n, finished_n, abandoned_n, puis les mêmes
-- trois comptes des défauts, defects_started_n, defects_finished_n, defects_abandoned_n. Aucune équipe, aucune clé, aucun nom, aucun statut. Une ligne par semaine complète des 52
-- dernières, y compris sans mouvement (comptes nuls, montrés), et la ligne de l'année groupée, somme de ces semaines. La semaine en cours n'est jamais servie ; la plage vient de
-- l'horloge de la base (date_trunc de la semaine, fuseau UTC), jamais d'une date écrite ici.
--
-- Définitions (D3) : démarré, dans la semaine de la première entrée dans un statut engagé (un retour à faire puis un nouveau départ ne le déplacent pas) ; fini, dans la semaine de
-- la résolution quand la résolution n'est pas « non faite » ; abandonné, dans la semaine de la résolution quand elle est « non faite » et que l'élément avait démarré avant elle. Un
-- élément fermé « non fait » sans avoir jamais atteint l'engagement n'est ni un démarrage ni un abandon.
-- Réserve (point arrêté, à décider avec la spécification) : les types de portefeuille ne sont pas retirés ici. La liste des types d'un élément du débit (histoire, tâche) et celle des
-- types de portefeuille ne sont dans aucun référentiel de la base, et le test statique de la vue refuse tout nom de type écrit dans le texte de la migration ; comme pour v_team_flow_inout
-- (0031), les projets exclus des rapports de flux ne le sont pas non plus.
--
-- Masquage (D5, D11) : tout compte sous 5 est masqué, zéro compris (flow.mask_count, jamais mask_count_zero) : un compte masqué vaut alors de 0 à 4.
-- Le masquage complémentaire est celui de la règle a1n par flow.d2_a1n, jamais une copie du premier D2 : pour chacun des six comptes, la ligne de l'année groupée est le total publié de
-- la somme des 52 semaines (bornes 0 et 4 d'un terme masqué) ; le contrôle (au moins deux termes masqués, reste d'au moins 5, ni la somme des bornes basses ni celle des hautes ; un total sous 5, zéro compris, est masqué et masque toutes les semaines de la colonne)
-- échoue : toutes les semaines du compte sont masquées. La relation n'est appliquée que lorsque le total est publié et d'au moins 5 (sous 5, chaque terme est masqué par la
-- primaire et le total l'est aussi). Le total n'est jamais masqué par la règle. Une seule relation par colonne : aucun point fixe à chercher. La preuve exhaustive est celle de
-- l'oracle (tâche 5.2, tests/oracle_masquage), jouée par l'auteur ; la vue est refusée par le lecteur dès sa création (H-10) et ne sert aucune cellule avant cette preuve.
-- RELATION-A1N started_n + finished_n + abandoned_n + defects_started_n + defects_finished_n + defects_abandoned_n = chacun, la ligne pooled_year, somme des semaines de la colonne
--
-- Droits (D11, H-10) : SELECT sur la vue aux rôles des vues de flow et de Mothra, rien d'autre ; les fonctions mask_count et d2_a1n sont déjà exécutables par ces deux rôles
-- (0002, 0039, 0044, 0047) : aucun droit de fonction de plus. Ce n'est pas une levée du refus de D19.
-- Remplace : rien (vue neuve). Retrait : la vue, quand la conviction C n'est plus servie.

SET LOCAL ROLE pmzilla_owner;

CREATE VIEW flow.v_wip_flow_weekly AS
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
    WHERE e.resolved_at IS NOT NULL AND NOT e.non_fait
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
), cel AS (
    SELECT b.k, c.n::integer AS c,
           CASE c.n WHEN 1 THEN b.started_n WHEN 2 THEN b.finished_n WHEN 3 THEN b.abandoned_n
                    WHEN 4 THEN b.defects_started_n WHEN 5 THEN b.defects_finished_n ELSE b.defects_abandoned_n END AS val
    FROM brut b
    CROSS JOIN generate_series(1, 6) AS c(n)
), relation AS (
    -- A1 (règle a1n) sur « année groupée = somme des semaines », colonne par colonne ; les termes sont tous les termes de la colonne, les masqués d'avant valant de 0 à 4
    SELECT x.c, u.k, u.v
    FROM (SELECT l.c, array_agg(l.k ORDER BY l.k) AS ks,
                 flow.d2_a1n(t.val, array_agg(l.val ORDER BY l.k), array_agg((l.val >= 5) ORDER BY l.k),
                             array_agg(0::bigint ORDER BY l.k), array_agg(4::bigint ORDER BY l.k), 5) AS res
          FROM cel l
          JOIN cel t ON t.c = l.c AND t.k = 0
          WHERE l.k > 0 AND t.val >= 5
          GROUP BY l.c, t.val) x,
         unnest(x.ks, x.res) AS u(k, v)
), vue_finale AS (
    -- total de l'année groupée sous 5 (zéro compris) : masqué, et toutes les semaines de la colonne le sont ; sinon des semaines masquées sous un total masqué se liraient
    SELECT l.k, l.c, coalesce(r.v, l.val >= 5) AND NOT (l.k > 0 AND t.val < 5) AS v
    FROM cel l
    JOIN cel t ON t.c = l.c AND t.k = 0
    LEFT JOIN relation r ON r.c = l.c AND r.k = l.k
), vis AS (
    SELECT f.k,
           bool_and(f.v) FILTER (WHERE f.c = 1) AS v1, bool_and(f.v) FILTER (WHERE f.c = 2) AS v2, bool_and(f.v) FILTER (WHERE f.c = 3) AS v3,
           bool_and(f.v) FILTER (WHERE f.c = 4) AS v4, bool_and(f.v) FILTER (WHERE f.c = 5) AS v5, bool_and(f.v) FILTER (WHERE f.c = 6) AS v6
    FROM vue_finale f
    GROUP BY f.k
)
SELECT b.week AS week,
       flow.mask_count(CASE WHEN w.v1 THEN b.started_n END) AS started_n,
       flow.mask_count(CASE WHEN w.v2 THEN b.finished_n END) AS finished_n,
       flow.mask_count(CASE WHEN w.v3 THEN b.abandoned_n END) AS abandoned_n,
       flow.mask_count(CASE WHEN w.v4 THEN b.defects_started_n END) AS defects_started_n,
       flow.mask_count(CASE WHEN w.v5 THEN b.defects_finished_n END) AS defects_finished_n,
       flow.mask_count(CASE WHEN w.v6 THEN b.defects_abandoned_n END) AS defects_abandoned_n
FROM brut b
JOIN vis w ON w.k = b.k
WHERE EXISTS (SELECT 1 FROM flow.forbidden_projects)      -- verrou du projet interdit : liste vide, aucune ligne (la série de semaines ne sort jamais seule)
ORDER BY b.k DESC;      -- les semaines de la plus ancienne à la dernière complète, puis l'année groupée

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON flow.v_wip_flow_weekly FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT ON flow.v_wip_flow_weekly TO pmzilla_flow_views, pmzilla_mothra_views;
