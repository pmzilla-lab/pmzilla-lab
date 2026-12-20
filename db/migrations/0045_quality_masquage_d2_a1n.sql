-- Schéma touché : quality (fonctions quality.d2_a1n et quality.mask_verdicts ; la vue quality.quality_by_product, mêmes colonnes dans le même ordre) ; aucune table, aucun rôle créé
-- ou modifié, aucune donnée, aucun mot de passe, aucune lecture d'une table de quality par un outil.
-- Correction de D2, variante a1n (change masking-sums, groupes 24 à 29 ; conception D19 ; décisions de l'auteur R-20261122-08, -14, -15, tâche 27.2), à la suite de la migration du
-- schéma flow de la tâche 27.1.
--
-- quality.mask_verdicts applique A1 à « audité = quatre verdicts » : un verdict sous 5 est masqué ; avec k verdicts masqués, S leur somme lue sur l'audité, bornes [0, 4], le contrôle
-- réussit quand k >= 2, S >= 5, S <> 0 et S <> 4 k ; sinon tous les verdicts sont masqués (l'audité ne l'est jamais par ce complément, mask_count seul). Elle remplace le complément
-- par la plus petite cellule visible de 0016.
-- quality.quality_by_product : la règle secondaire de 0016 (D18) est remplacée par A1q : pour chaque colonne dont la cellule du produit est publiée et qui a des cellules d'équipe
-- masquées (même genre d'élément, critère, origine et maillon), le contrôle de A1 sur les intervalles publics de ces cellules (audité masqué : [1, 4], verdict [0, 4] ; audité publié et
-- au moins un verdict publié : la projection de la boîte [0, 4]^k de somme S ; audité publié et tous les verdicts masqués : [0, audité]) ; un échec masque toute la ligne du produit.
--
-- Droits (R-20261122-14 (2), précisés par R-20261122-15) : le droit EXECUTE d'une fonction appelée par une vue est vérifié pour le lecteur de la vue ; EXECUTE sur quality.d2_a1n est donc
-- accordé aux trois rôles qui lisent les trois vues de la qualité (0016, l. 196 à 198), pmzilla_quality, pmzilla_quality_ro et pmzilla_quality_views, comme quality.mask_verdicts, et
-- retiré à PUBLIC ; aucun droit sur le schéma flow n'est accordé, aucun rôle n'est ajouté à une vue. CREATE OR REPLACE VIEW conserve les droits SELECT.
--
-- Remplace : le complément par la plus petite cellule visible de quality.mask_verdicts et la règle secondaire de 0016 (D18) de la vue du produit. Retrait : tombe avec D19.

SET LOCAL ROLE pmzilla_owner;

-- Replaces: nothing (option B refused: USAGE on flow and EXECUTE on flow.d2_a1n for the quality roles would open the flow schema to them). Removal: when one function can serve both
-- schemas without a new right. Same body as flow.d2_a1n, character for character once the schema name and the whitespace are normalised: a test holds the copy to its source.
CREATE FUNCTION quality.d2_a1n(total bigint, val bigint[], vis_avant boolean[], lo bigint[], hi bigint[], seuil integer)
    RETURNS boolean[]
    LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    n integer := coalesce(array_length(vis_avant, 1), 0);
    k integer := 0;
    somme bigint := total;
    bas bigint := 0;
    haut bigint := 0;
    haut_infini boolean := false;
    i integer;
BEGIN
    IF n > 64 THEN
        RAISE EXCEPTION 'd2_a1n : % termes, limite 64', n;
    END IF;
    FOR i IN 1..n LOOP
        IF vis_avant[i] THEN
            somme := somme - val[i];
        ELSE
            k := k + 1;
            bas := bas + lo[i];
            IF hi[i] IS NULL THEN
                haut_infini := true;
            ELSE
                haut := haut + hi[i];
            END IF;
        END IF;
    END LOOP;
    IF k = 0 OR (k >= 2 AND somme >= seuil AND somme <> bas AND (haut_infini OR somme <> haut)) THEN
        RETURN vis_avant;
    END IF;
    RETURN array_fill(false, ARRAY[n]);
END
$$;

CREATE OR REPLACE FUNCTION quality.mask_verdicts(n bigint[]) RETURNS bigint[]
    LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
    SELECT array_agg(CASE WHEN r.v THEN n[r.i] END ORDER BY r.i)
    FROM unnest(quality.d2_a1n(
        (SELECT coalesce(sum(x), 0) FROM unnest(n) AS x)::bigint,
        n,
        (SELECT array_agg(x >= 5 ORDER BY i) FROM unnest(n) WITH ORDINALITY AS u(x, i)),
        array_fill(0::bigint, ARRAY[coalesce(array_length(n, 1), 0)]),
        array_fill(4::bigint, ARRAY[coalesce(array_length(n, 1), 0)]),
        5)) WITH ORDINALITY AS r(v, i)
$$;

CREATE OR REPLACE VIEW quality.quality_by_product AS
WITH courant AS (
    SELECT core_grid_id, core_grid_version, overlay_id, overlay_version
    FROM quality.assessments
    WHERE NOT sample
    ORDER BY analysed_at DESC, id DESC
    LIMIT 1
),
retenus AS (
    SELECT a.item_key, i.kind AS item_kind, a.criterion_code, a.origin, a.link, a.verdict
    FROM quality.assessments a
    JOIN courant c ON c.core_grid_id = a.core_grid_id AND c.core_grid_version = a.core_grid_version
                  AND c.overlay_id = a.overlay_id AND c.overlay_version = a.overlay_version
    JOIN quality.items i ON i.key = a.item_key AND i.out_of_collection_at IS NULL
    WHERE NOT a.sample
),
equipes AS (       -- les comptes de quality_by_team, avant leur masquage
    SELECT r.item_kind, r.criterion_code, r.origin, r.link,
           ARRAY[count(*), count(*) FILTER (WHERE r.verdict = 'met'), count(*) FILTER (WHERE r.verdict = 'not_met'),
                 count(*) FILTER (WHERE r.verdict = 'not_applicable'), count(*) FILTER (WHERE r.verdict = 'undetermined')] AS bruts
    FROM retenus r
    LEFT JOIN quality.item_teams t ON t.item_key = r.item_key
    GROUP BY coalesce(t.team, '(sans équipe)'), r.item_kind, r.criterion_code, r.origin, r.link
),
cellules AS (      -- chaque cellule d'équipe (cinq colonnes) : masquée ou non par quality_by_team, et son intervalle public lu sur l'image seule (A1q)
    SELECT e.item_kind, e.criterion_code, e.origin, e.link, k AS colonne, e.bruts[k] AS brut,
           (CASE WHEN k = 1 THEN m.audited IS NULL ELSE m.v[k - 1] IS NULL END) AS masquee,
           CASE WHEN m.audited IS NULL THEN (CASE WHEN k = 1 THEN 1 ELSE 0 END)
                WHEN q.cachees < 4 THEN greatest(0, e.bruts[1] - q.publiees - 4 * (q.cachees - 1))
                ELSE 0 END AS bas,
           CASE WHEN m.audited IS NULL THEN 4
                WHEN q.cachees < 4 THEN least(4, e.bruts[1] - q.publiees)
                ELSE e.bruts[1] END AS haut
    FROM equipes e
    CROSS JOIN LATERAL (SELECT quality.mask_count(e.bruts[1]) AS audited, quality.mask_verdicts(e.bruts[2:5]) AS v) m
    CROSS JOIN LATERAL (SELECT count(*) FILTER (WHERE x IS NULL) AS cachees, coalesce(sum(x), 0)::bigint AS publiees FROM unnest(m.v) AS x) q
    CROSS JOIN LATERAL generate_series(1, 5) AS k
),
produit AS (       -- la ligne du produit avec son propre masquage (cellule sous 5, A1) et ses comptes bruts
    SELECT g.item_kind, g.criterion_code, g.origin, g.link,
           quality.mask_count(g.audited) AS audited, quality.mask_verdicts(g.comptes) AS v,
           ARRAY[g.audited] || g.comptes AS bruts
    FROM (SELECT item_kind, criterion_code, origin, link,
                 count(*) AS audited,
                 ARRAY[count(*) FILTER (WHERE verdict = 'met'), count(*) FILTER (WHERE verdict = 'not_met'),
                       count(*) FILTER (WHERE verdict = 'not_applicable'), count(*) FILTER (WHERE verdict = 'undetermined')] AS comptes
          FROM retenus
          GROUP BY 1, 2, 3, 4) g
),
parcolonne AS (
    SELECT item_kind, criterion_code, origin, link, colonne,
           count(*) FILTER (WHERE masquee) AS nombre,
           coalesce(sum(brut) FILTER (WHERE NOT masquee), 0)::bigint AS publiees,
           coalesce(sum(bas) FILTER (WHERE masquee), 0)::bigint AS bas,
           coalesce(sum(haut) FILTER (WHERE masquee), 0)::bigint AS haut
    FROM cellules
    GROUP BY 1, 2, 3, 4, 5
),
secondaire AS (    -- A1q : lignes du produit dont une colonne publiée, de cellules d'équipe masquées, échoue au contrôle de A1 sur les intervalles publics
    SELECT DISTINCT p.item_kind, p.criterion_code, p.origin, p.link
    FROM parcolonne pc
    JOIN produit p ON p.item_kind = pc.item_kind AND p.criterion_code = pc.criterion_code AND p.origin = pc.origin AND p.link = pc.link
    WHERE pc.nombre >= 1
      AND CASE WHEN pc.colonne = 1 THEN p.audited IS NOT NULL ELSE p.v[pc.colonne - 1] IS NOT NULL END
      AND NOT (pc.nombre >= 2
               AND p.bruts[pc.colonne] - pc.publiees >= 5
               AND p.bruts[pc.colonne] - pc.publiees <> pc.bas
               AND p.bruts[pc.colonne] - pc.publiees <> pc.haut)
)
SELECT p.item_kind, p.criterion_code, p.origin, p.link,
       CASE WHEN s.item_kind IS NULL THEN p.audited END AS audited,
       CASE WHEN s.item_kind IS NULL THEN p.v[1] END AS met,
       CASE WHEN s.item_kind IS NULL THEN p.v[2] END AS not_met,
       CASE WHEN s.item_kind IS NULL THEN p.v[3] END AS not_applicable,
       CASE WHEN s.item_kind IS NULL THEN p.v[4] END AS undetermined,
       c.core_grid_version, c.overlay_version
FROM produit p
CROSS JOIN courant c
LEFT JOIN secondaire s ON s.item_kind = p.item_kind AND s.criterion_code = p.criterion_code
                      AND s.origin = p.origin AND s.link = p.link;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

-- Droits : EXECUTE retiré à PUBLIC et accordé aux trois rôles qui lisent les vues de la qualité, dans leur schéma seulement.
REVOKE ALL ON FUNCTION quality.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION quality.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer) TO pmzilla_quality, pmzilla_quality_ro, pmzilla_quality_views;
