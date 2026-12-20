-- Schéma touché : quality (les vues quality.quality_by_team et quality.quality_by_product, mêmes colonnes dans le même ordre) ; aucune fonction, aucune table, aucun rôle créé ou
-- modifié, aucune donnée, aucun mot de passe, aucune lecture d'une table de quality par un outil.
-- Garde d'unicité d'A1q (conception D19, « Uniqueness guard of A1q » ; décisions de l'auteur R-20261123-05 (1) et R-20261123-09 ; tâche 30.3), à la suite des migrations de la correction
-- de D2 (0044 et 0045). A1 travaille ligne par ligne et A1q colonne par colonne dans un couple (origin, link) : quand un (genre d'élément, code de critère) porte deux couples à la paire
-- de grille courante, la relation « audité K1 + audité K2 = audité du critère » lie les couples, par équipe et au produit, et aucune règle ne la lit (rejeu du 2026-11-23). Le cas
-- n'existe pas aujourd'hui (la grille refuse un code dupliqué, les vues ne lisent que la paire courante), mais rien dans les vues ne l'interdit.
--
-- Option (a) : la CTE `doublon` vaut vrai quand un (genre d'élément, code de critère) porte plus d'un couple (origin, link) distinct dans l'ensemble que la vue lit (paire courante,
-- verdicts d'échantillon et éléments hors collecte exclus) ; alors chaque compte (audited, met, not_met, not_applicable, undetermined) des deux vues vaut NULL sur toutes les lignes ;
-- les clés (team, dans quality_by_team seule, item_kind, criterion_code, origin, link) et les versions (core_grid_version, overlay_version) restent visibles, une ligne présente ne
-- publie que « au moins un élément », comme aujourd'hui. Les deux vues portent exactement le même ensemble de couples : la condition est la même. La vue de couverture n'est pas
-- touchée (ni critère ni couple). CREATE OR REPLACE VIEW conserve les droits SELECT : aucun GRANT, aucun REVOKE, aucune fonction, aucun rôle. flow.masking_version() n'est pas
-- relevé (changement du schéma quality, comme 0045). 0045 n'est pas éditée : les migrations ne vont que vers l'avant. Le lecteur Python refuse la vue sur les mêmes lignes, que
-- cette migration soit appliquée ou non (tools/flow_views.py, couples_multiples) : le SQL protège un lecteur SQL direct, le Python protège le lecteur.
--
-- Replaces: nothing (the views served several pairs per criterion with no check). Removal: when a rule covers the relations between the pairs of one criterion (option (b) of
-- R-20261123-05 (1)), proved by an enumeration of the form of the replay of 2026-11-23 and reviewed by Opus; or when the schema itself forbids more than one pair per (grid pair,
-- item kind, criterion); on the author's decision.
-- Remplace : rien (les vues servaient plusieurs couples par critère sans contrôle). Retrait : voir la ligne ci-dessus (Removal).

SET LOCAL ROLE pmzilla_owner;

-- quality_by_team : la définition de 0016 (la fonction quality.mask_verdicts est celle de 0045), avec la CTE doublon.
CREATE OR REPLACE VIEW quality.quality_by_team AS
WITH courant AS (
    SELECT core_grid_id, core_grid_version, overlay_id, overlay_version
    FROM quality.assessments
    WHERE NOT sample
    ORDER BY analysed_at DESC, id DESC
    LIMIT 1
),
brut AS (
    SELECT coalesce(t.team, '(sans équipe)') AS team, i.kind AS item_kind, a.criterion_code, a.origin, a.link,
           count(*) AS audited,
           ARRAY[count(*) FILTER (WHERE a.verdict = 'met'), count(*) FILTER (WHERE a.verdict = 'not_met'),
                 count(*) FILTER (WHERE a.verdict = 'not_applicable'), count(*) FILTER (WHERE a.verdict = 'undetermined')] AS comptes
    FROM quality.assessments a
    JOIN courant c ON c.core_grid_id = a.core_grid_id AND c.core_grid_version = a.core_grid_version
                  AND c.overlay_id = a.overlay_id AND c.overlay_version = a.overlay_version
    JOIN quality.items i ON i.key = a.item_key AND i.out_of_collection_at IS NULL
    LEFT JOIN quality.item_teams t ON t.item_key = i.key
    WHERE NOT a.sample
    GROUP BY 1, 2, 3, 4, 5
),
doublon AS (       -- garde d'unicité d'A1q : un (genre, critère) porte plus d'un couple (origin, link) dans l'ensemble lu
    SELECT EXISTS (SELECT 1 FROM brut GROUP BY item_kind, criterion_code HAVING count(DISTINCT (origin, link)) > 1) AS oui
)
SELECT b.team, b.item_kind, b.criterion_code, b.origin, b.link,
       CASE WHEN doublon.oui THEN NULL ELSE quality.mask_count(b.audited) END AS audited,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[1] END AS met,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[2] END AS not_met,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[3] END AS not_applicable,
       CASE WHEN doublon.oui THEN NULL ELSE m.v[4] END AS undetermined,
       c.core_grid_version, c.overlay_version
FROM brut b
CROSS JOIN courant c
CROSS JOIN doublon
CROSS JOIN LATERAL (SELECT quality.mask_verdicts(b.comptes) AS v) m;

-- quality_by_product : la définition de 0045 (A1q), avec la CTE doublon sur l'ensemble des verdicts retenus (les mêmes couples que ceux de quality_by_team).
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
doublon AS (       -- garde d'unicité d'A1q : un (genre, critère) porte plus d'un couple (origin, link) dans l'ensemble lu
    SELECT EXISTS (SELECT 1 FROM retenus GROUP BY item_kind, criterion_code HAVING count(DISTINCT (origin, link)) > 1) AS oui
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
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.audited END AS audited,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[1] END AS met,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[2] END AS not_met,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[3] END AS not_applicable,
       CASE WHEN s.item_kind IS NULL AND NOT doublon.oui THEN p.v[4] END AS undetermined,
       c.core_grid_version, c.overlay_version
FROM produit p
CROSS JOIN courant c
CROSS JOIN doublon
LEFT JOIN secondaire s ON s.item_kind = p.item_kind AND s.criterion_code = p.criterion_code
                      AND s.origin = p.origin AND s.link = p.link;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
