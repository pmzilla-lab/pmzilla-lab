-- Schéma touché : flow (table flow.ref_not_done_resolutions, vide ; fonction flow.status_stays ; vue v_epic_governance_wait) ; aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Conviction 2 de la tranche 0, tâche 3.1 (conceptions D3, D5, D6, D19, D21 et D22) : la fonction pure des séjours dans des statuts et la vue de l'attente de gouvernance des
-- epics, une somme par epic, jamais un chiffre par statut (D1).
--
--   flow.status_stays   les séjours d'un ticket dans un ensemble de statuts, par la règle de D5 : un séjour commence à l'entrée dans un statut de l'ensemble et finit à la sortie
--                       vers un statut hors de l'ensemble ; une transition vers le même statut, ou vers un autre statut de l'ensemble, ne le coupe pas ; chaque retour en ajoute un ;
--                       le statut tenu de la création à la première transition est un séjour (D21). Un séjour sans sortie n'a ni fin ni durée. Fonction pure : aucune lecture de
--                       table, aucun nom de statut (l'ensemble lui arrive en entrée), sa sortie ne dépend que de son entrée. Elle ne juge pas un historique tronqué : ce filtre de
--                       population est celui de chaque lecture (D21).
--   flow.v_epic_governance_wait   période (YYYY-Qn du point d'engagement, ou pooled_year : les trois derniers trimestres clos de flow.closed_quarter_starts, la seule fenêtre de trimestres
--                       des vues de flow depuis que l'historique est gardé un an ; D6 écrit quatre trimestres, ce que la garde des trois trimestres clos ne permet pas), epics_n,
--                       skipped_governance_n, truncated_history_n, médiane et P85 des jours de gouvernance et de leur part du temps de la création au point d'engagement. Aucune
--                       colonne de statut, aucune clé, aucune équipe (D6). Elle appelle la fonction ci-dessus et ne calcule aucun séjour.
--
-- Lecture du référentiel du cycle (D3, R-20261124-58), sous les droits du propriétaire de la vue : la colonne et le drapeau de gouvernance d'un statut dans flow.ref_dw_statuses ;
-- le drapeau d'engagement des epics dans flow.ref_dw_columns ; la date de validation dans flow.ref_state ; la liste des résolutions « non faites » dans flow.ref_not_done_resolutions
-- (copiée des réglages de flux par le chargeur des définitions, jamais écrite en dur ici) ; aucune autre correspondance. Sans date de
-- validation, ou sans exactement une colonne portant le drapeau d'engagement des epics, la vue ne calcule aucun point d'engagement et ne rend aucune ligne. Le point d'engagement
-- d'un epic est sa première entrée dans un statut de la colonne d'engagement ou de toute colonne postérieure dans l'ordre de position de flow.ref_dw_columns (D4 ; état initial compris
-- quand l'historique est complet). Un séjour de gouvernance qui chevauche ce point est coupé à ce point et sa part d'avant est comptée (R-20261126-32 (3)).
--
-- Population (D5) : un epic de type Epic, hors export exclu, avec au moins une transition connue et un point d'engagement, et dont la résolution n'est pas une résolution « non faite »
-- (R-20261126-15 (2) : la comparaison ne tient compte ni de la casse ni des blancs autour ; sans résolution, l'epic reste). Historique tronqué (R-20261126-15 (3), précisé par
-- R-20261126-19) : l'epic est créé avant la date de début réelle de l'historique en base, la plus ancienne transition de flow.transitions (la purge de tools/flow_retention.py supprime des
-- tickets entiers et n'enregistre aucune limite) ; aucune durée d'un an, aucun statut de départ n'entre dans ce jugement. Réserve acceptée par l'auteur : l'epic qui porte lui-même la
-- plus ancienne transition est tronqué s'il a été créé avant elle. Un epic tronqué est compté dans truncated_history_n seulement, jamais dans epics_n ni dans skipped_governance_n ;
-- son trimestre est celui de son premier point d'engagement connu. Les epics complets sans aucun séjour de gouvernance avant le point d'engagement sont comptés dans
-- skipped_governance_n seulement.
--
-- Masquage (D6, D19) : une cellule de moins de 5 est masquée ; le masquage complémentaire est celui de la règle a1n par flow.d2_a1n, jamais une copie du premier D2. Les trois
-- comptes d'une ligne sont les parties d'une seule somme, les epics engagés de la période, déclarée à la règle a1n comme une seule relation ; chaque compte de l'année groupée est
-- la somme des trois trimestres, seconde relation de la même règle, quand son total est publié. Les relations se repassent jusqu'au point fixe (trois tours, puis un tour de
-- vérification) ; un point fixe non atteint masque toute la vue (échec fermé). Une statistique est nulle quand epics_n est masqué. La preuve exhaustive est celle de l'oracle
-- (tâches 3.2 et 7.2), jouée par l'auteur ; la vue est refusée par le lecteur dès sa création (D19) et ne sert aucune cellule avant cette preuve.
-- RELATION-A1N epics_n + skipped_governance_n + truncated_history_n = epics engagés de la période
--
-- Droits (D22, R-20261124-58 D1 (a)) : SELECT sur la vue et EXECUTE sur flow.status_stays aux rôles des vues de flow et de Mothra ; EXECUTE sur flow.d2_a1n au rôle des vues de
-- Mothra (la vue l'appelle, PostgreSQL vérifie EXECUTE pour le lecteur de la vue) ; rien d'autre : aucune table du référentiel, aucune autre fonction. Ce n'est pas une levée du
-- refus de D9 ni de celui de D19.
-- Remplace : rien (fonction et vue neuves ; flow.epic_status_roles est retirée, le drapeau de gouvernance vit dans le référentiel). Retrait : la vue, quand la conviction 2 n'est plus
-- servie ; la fonction, avec la dernière des deux lectures qui l'appellent.

SET LOCAL ROLE pmzilla_owner;

-- La liste des résolutions « non faites » (R-20261126-15 (2)) : une table de configuration du référentiel, écrite par le chargeur des définitions (tools/flow_definitions.py, depuis le
-- réglage excluded_resolutions des réglages de flux), lue par la vue ci-dessous sous les droits de son propriétaire. Des noms seulement : aucun ticket, aucun compte, aucun historique.
-- Droits comme ceux des tables de définitions (0025) : le rôle d'import lit, insère et supprime ; le rôle en lecture seule lit ; aucun rôle des vues, aucun autre.
CREATE TABLE flow.ref_not_done_resolutions (
    resolution text PRIMARY KEY CHECK (btrim(resolution) <> '')
);
CREATE UNIQUE INDEX ref_not_done_resolutions_folded ON flow.ref_not_done_resolutions (lower(btrim(resolution)));

CREATE FUNCTION flow.status_stays(created_at timestamptz, first_status text, moved_at timestamptz[], to_status text[], in_statuses text[])
    RETURNS TABLE (entered_at timestamptz, left_at timestamptz, stay_days double precision)
    LANGUAGE sql IMMUTABLE PARALLEL SAFE SET search_path = pg_catalog, pg_temp AS $$
    WITH suite AS (
        SELECT 0 AS rang, created_at AS quand, first_status AS statut
        WHERE first_status IS NOT NULL
      UNION ALL
        SELECT x.n::integer, x.m, x.s
        FROM unnest(moved_at, to_status) WITH ORDINALITY AS x(m, s, n)
    ), etats AS (
        SELECT s.quand, s.rang, coalesce(s.statut = ANY (in_statuses), false) AS dedans,
               lead(s.quand) OVER (ORDER BY s.quand, s.rang) AS sortie
        FROM suite s
    ), marques AS (
        SELECT e.quand, e.rang, e.dedans, e.sortie,
               (e.dedans AND NOT coalesce(lag(e.dedans) OVER (ORDER BY e.quand, e.rang), false))::integer AS debut
        FROM etats e
    ), series AS (
        SELECT m.quand, m.dedans, m.sortie, sum(m.debut) OVER (ORDER BY m.quand, m.rang) AS serie
        FROM marques m
    )
    SELECT min(r.quand),
           CASE WHEN bool_or(r.sortie IS NULL) THEN NULL ELSE max(r.sortie) END,
           CASE WHEN bool_or(r.sortie IS NULL) THEN NULL ELSE extract(epoch FROM max(r.sortie) - min(r.quand)) / 86400.0 END
    FROM series r
    WHERE r.dedans
    GROUP BY r.serie
$$;

CREATE VIEW flow.v_epic_governance_wait AS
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
    FROM flow.transitions t
), historique AS (
    SELECT i.key, i.created_at,
           (array_agg(t.from_status ORDER BY t.transitioned_at, t.id))[1] AS depart,
           array_agg(t.transitioned_at ORDER BY t.transitioned_at, t.id) AS quand,
           array_agg(t.to_status ORDER BY t.transitioned_at, t.id) AS vers
    FROM flow.issues i
    JOIN flow.transitions t ON t.issue_key = i.key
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

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON FUNCTION flow.status_stays(timestamp with time zone, text, timestamp with time zone[], text[], text[])
    FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT EXECUTE ON FUNCTION flow.status_stays(timestamp with time zone, text, timestamp with time zone[], text[], text[]) TO pmzilla_flow_views, pmzilla_mothra_views;
GRANT EXECUTE ON FUNCTION flow.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer) TO pmzilla_mothra_views;
REVOKE ALL ON flow.ref_not_done_resolutions FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_flow_views, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT, INSERT, DELETE ON flow.ref_not_done_resolutions TO pmzilla_flow;
GRANT SELECT ON flow.ref_not_done_resolutions TO pmzilla_flow_ro;
REVOKE ALL ON flow.v_epic_governance_wait FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT ON flow.v_epic_governance_wait TO pmzilla_flow_views, pmzilla_mothra_views;
