-- Schéma touché : flow (fonction flow.d2_a1n ; vues v_team_fix_version_lag, v_teams et v_team_jira_ids, mêmes colonnes dans le même ordre ; fonctions flow.photo_masque et
-- flow.masking_version ; deux contraintes CHECK) ; aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Correction de D2, variante a1n (change masking-sums, groupes 24 à 29 ; conception D19 ; décisions de l'auteur R-20261122-08, -12, -14, -15, -16, tâche 27.1).
--
-- flow.d2_a1n applique A1 à une relation « total publié = somme de ses termes » : k termes masqués, S le total moins les termes publiés, Σlo et Σhi les sommes des bornes
-- publiques (hi NULL : aucune borne haute) ; le contrôle réussit quand k >= 2, S >= seuil, S <> Σlo et S <> Σhi, sinon tous les termes sont masqués. Le total n'est jamais
-- masqué par cette fonction. Fonction pure : plpgsql, IMMUTABLE PARALLEL SAFE, chemin de recherche fixé, aucune lecture de table, boucle bornée par le nombre de termes. Elle
-- remplace flow.retard_d2 dans les vues du retard (flow.retard_d2 reste, inchangée, tant que la vue de la part la lit) et les CTE paliers, arret et fin des deux vues des noms.
-- Le corps de la fonction ne porte aucun commentaire : son empreinte md5 (pg_proc.prosrc) est celle que tools/flow_views.py garde (EMPREINTES_D2_A1N, garde des migrations
-- appliquées).
--
-- Vue du retard : A1 sur les cinq tranches d'une ligne d'équipe ; ligne du produit : D3, puis A1 sur les intervalles publics des cellules d'équipe (publiée : [v, v] ; items et
-- au moins une tranche publiés : la projection de la boîte [0, 4]^k de somme S ; items publié et toutes les tranches masquées : [0, sans borne] ; borne haute de la somme de
-- colonne bornée par les items du produit moins ses tranches publiées). Vues des noms : A1 sur les identifiants publiés d'un nom (v_team_jira_ids), A1e sur le compte (v_teams :
-- masqué quand le compte moins le nombre de lignes d'identifiant, borne basse 1, est sous 5) ; D5-a et D5-b inchangées. Photo : la voisine de D15 est la première candidate dans
-- l'ordre des clés, jamais la plus petite valeur, et la borne enregistrée est NULL (B15 amendée) ; le reste du corps de flow.photo_masque est celui de 0036, mot pour mot.
--
-- Nom réservé (R-20261122-16) : deux contraintes CHECK interdisent le nom '(produit)' sur flow.version_photo_rows (colonne team) et sur flow.teams (colonne name) : le lecteur
-- Python et la photo reconnaissent la ligne du produit à ce nom. Si des données existantes les violent, la migration échoue et la question revient à l'auteur.
--
-- Marqueur (D9) : flow.masking_version() passe à 3, car le masquage du retard, des identifiants et de la photo change ; adopt-n attend 4 (tools/version_photo.py) et refuse donc
-- le marqueur 3 jusqu'à la migration des groupes 7 et 8 (tâche 7.0b).
--
-- Droits : EXECUTE sur flow.d2_a1n retiré à PUBLIC et accordé au seul rôle des vues de flow, pmzilla_flow_views, seul lecteur des vues qui l'appellent (le droit d'une fonction
-- appelée par une vue est vérifié pour le lecteur de la vue) ; aucun droit entre schémas ; CREATE OR REPLACE VIEW conserve les droits SELECT des vues.
--
-- Remplace : la règle de D2 du plus petit terme et du total masqué dans flow.retard_d2 pour les vues du retard, les CTE paliers, arret et fin de 0022 pour les vues des noms,
-- la voisine par la plus petite valeur et la borne max(T - 1, plus petite des autres) de flow.photo_masque (0036). Retrait : tombe avec D19 (repli A0 si une preuve de D19 tombe) ;
-- la fonction et ses contraintes sont permanentes tant que les vues l'appellent ; les deux contraintes tant que la ligne du produit se nomme '(produit)'.

SET LOCAL ROLE pmzilla_owner;

CREATE FUNCTION flow.d2_a1n(total bigint, val bigint[], vis_avant boolean[], lo bigint[], hi bigint[], seuil integer)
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

CREATE OR REPLACE VIEW flow.v_team_fix_version_lag AS
WITH trimestres AS (
    SELECT q::date AS quarter_start
    FROM unnest(flow.closed_quarter_starts(now())) AS q       -- les trois derniers trimestres terminés : le trimestre en cours n'y est jamais
),
items AS (
    SELECT coalesce(t.name, '(sans équipe)') AS team,
           (date_trunc('quarter', i.resolved_at AT TIME ZONE 'UTC'))::date AS quarter_start,
           CASE WHEN p.premiere IS NULL THEN 5                                       -- sans historique
                WHEN p.premiere <= i.resolved_at THEN 1                              -- avant ou à la résolution
                WHEN p.premiere <= i.resolved_at + interval '7 days' THEN 2
                WHEN p.premiere <= i.resolved_at + interval '30 days' THEN 3
                ELSE 4 END AS seau
    FROM flow.issues i
    LEFT JOIN flow.teams t ON t.id = i.team_id
    LEFT JOIN LATERAL (SELECT min(pv.added_at) AS premiere FROM flow.issue_version_periods pv WHERE pv.issue_key = i.key) p ON true
    WHERE i.resolved_at IS NOT NULL
      AND i.out_of_export_at IS NULL
      AND lower(i.type) <> 'epic'
      AND EXISTS (SELECT 1 FROM flow.issue_current_versions v WHERE v.issue_key = i.key AND v.kind = 'fix')
),
dans_la_fenetre AS (
    SELECT r.* FROM items r JOIN trimestres q ON q.quarter_start = r.quarter_start
),
par_equipe AS (
    SELECT team, quarter_start, count(*) AS n,
           count(*) FILTER (WHERE seau = 1) AS b1, count(*) FILTER (WHERE seau = 2) AS b2, count(*) FILTER (WHERE seau = 3) AS b3,
           count(*) FILTER (WHERE seau = 4) AS b4, count(*) FILTER (WHERE seau = 5) AS b5
    FROM dans_la_fenetre
    GROUP BY team, quarter_start
),
part_equipe AS (
    -- Décision 1(a) du 2026-10-23 : une ligne d'équipe et de trimestre n'est montrée que si le détail de la part est visible pour la même équipe
    -- et le même trimestre, lu dans la vue de la part (D5-c au plancher) : with_fix_version est nul quand le détail est masqué.
    SELECT team, quarter_start FROM flow.v_team_fix_version_share WHERE team <> '(produit)' AND with_fix_version IS NOT NULL
),
part_produit AS (
    SELECT quarter_start FROM flow.v_team_fix_version_share WHERE team = '(produit)' AND with_fix_version IS NOT NULL
),
equipe_brut AS (
    SELECT e.team, e.quarter_start, e.n, e.b1, e.b2, e.b3, e.b4, e.b5,
           (s.team IS NOT NULL AND e.n >= 5) AS vn,       -- items visible : la part suit D5-c et le plancher ; D2 ne masque jamais les items
           (s.team IS NULL) AS d5c
    FROM par_equipe e
    LEFT JOIN part_equipe s ON s.team = e.team AND s.quarter_start = e.quarter_start
),
equipe_vis AS (
    SELECT e.team, e.quarter_start, e.n, e.b1, e.b2, e.b3, e.b4, e.b5, e.vn, e.d5c,
           r.v[1] AS v1, r.v[2] AS v2, r.v[3] AS v3, r.v[4] AS v4, r.v[5] AS v5
    FROM equipe_brut e
    CROSS JOIN LATERAL (
        SELECT CASE WHEN e.vn
                    THEN flow.d2_a1n(e.n, ARRAY[e.b1, e.b2, e.b3, e.b4, e.b5], ARRAY[e.b1 >= 5, e.b2 >= 5, e.b3 >= 5, e.b4 >= 5, e.b5 >= 5],
                                     ARRAY[0, 0, 0, 0, 0]::bigint[], ARRAY[4, 4, 4, 4, 4]::bigint[], 5)       -- A1 : tous les termes masqués quand le contrôle échoue
                    ELSE ARRAY[false, false, false, false, false] END AS v) r
),
bornes_equipe AS (       -- intervalle public de chaque cellule d'équipe, lu sur l'image seule (D19, « Scope ») ; hi NULL : sans borne haute
    SELECT e.quarter_start, c.col,
           CASE WHEN x.v THEN x.b
                WHEN e.vn AND x.k < 5 THEN greatest(0, x.s - 4 * (x.k - 1))
                ELSE 0 END AS lo,
           CASE WHEN x.v THEN x.b
                WHEN e.vn THEN CASE WHEN x.k < 5 THEN least(4, x.s) END
                WHEN e.d5c THEN NULL
                ELSE 4 END AS hi
    FROM equipe_vis e
    CROSS JOIN generate_series(1, 5) AS c(col)
    CROSS JOIN LATERAL (
        SELECT (ARRAY[e.v1, e.v2, e.v3, e.v4, e.v5])[c.col] AS v,
               (ARRAY[e.b1, e.b2, e.b3, e.b4, e.b5])[c.col] AS b,
               5 - (e.v1::integer + e.v2::integer + e.v3::integer + e.v4::integer + e.v5::integer) AS k,
               e.n - (CASE WHEN e.v1 THEN e.b1 ELSE 0 END + CASE WHEN e.v2 THEN e.b2 ELSE 0 END + CASE WHEN e.v3 THEN e.b3 ELSE 0 END
                      + CASE WHEN e.v4 THEN e.b4 ELSE 0 END + CASE WHEN e.v5 THEN e.b5 ELSE 0 END) AS s) x
),
bornes AS (
    SELECT g.quarter_start, array_agg(g.lo ORDER BY g.col) AS lo, array_agg(g.hi ORDER BY g.col) AS hi
    FROM (SELECT b.quarter_start, b.col, sum(b.lo)::bigint AS lo,
                 CASE WHEN bool_or(b.hi IS NULL) THEN NULL ELSE sum(b.hi)::bigint END AS hi       -- une équipe sans borne : la somme n'en a pas
          FROM bornes_equipe b
          GROUP BY b.quarter_start, b.col) g
    GROUP BY g.quarter_start
),
produit AS (
    SELECT quarter_start, sum(n)::bigint AS n, sum(b1)::bigint AS b1, sum(b2)::bigint AS b2, sum(b3)::bigint AS b3,
           sum(b4)::bigint AS b4, sum(b5)::bigint AS b5,
           bool_and(vn) AS tn, bool_and(v1) AS t1, bool_and(v2) AS t2, bool_and(v3) AS t3, bool_and(v4) AS t4, bool_and(v5) AS t5   -- toutes les équipes visibles
    FROM equipe_vis
    GROUP BY quarter_start
),
produit_vis AS (
    -- Décision 1(b) du 2026-10-23 (D3) : une cellule du produit n'est montrée que si la ligne du produit est visible dans la vue de la part et que
    -- TOUTES les cellules d'équipe de la même colonne le sont ; puis A1 sur les intervalles publics (colonne d'équipe toute publiée : [0, 4] ; sinon la somme des
    -- intervalles d'équipe, la borne haute bornée par les items du produit moins ses tranches publiées).
    SELECT p.quarter_start, p.n, p.b1, p.b2, p.b3, p.b4, p.b5, (g.ok AND p.tn) AS vn,
           r.v[1] AS v1, r.v[2] AS v2, r.v[3] AS v3, r.v[4] AS v4, r.v[5] AS v5
    FROM produit p
    JOIN bornes bo ON bo.quarter_start = p.quarter_start
    CROSS JOIN LATERAL (SELECT EXISTS (SELECT 1 FROM part_produit pp WHERE pp.quarter_start = p.quarter_start) AS ok) g
    CROSS JOIN LATERAL (SELECT ARRAY[p.b1 >= 5 AND p.t1, p.b2 >= 5 AND p.t2, p.b3 >= 5 AND p.t3, p.b4 >= 5 AND p.t4, p.b5 >= 5 AND p.t5] AS av) a
    CROSS JOIN LATERAL (SELECT (CASE WHEN a.av[1] THEN p.b1 ELSE 0 END + CASE WHEN a.av[2] THEN p.b2 ELSE 0 END + CASE WHEN a.av[3] THEN p.b3 ELSE 0 END
                                + CASE WHEN a.av[4] THEN p.b4 ELSE 0 END + CASE WHEN a.av[5] THEN p.b5 ELSE 0 END) AS pub) q
    CROSS JOIN LATERAL (
        SELECT CASE WHEN g.ok AND p.tn
                    THEN flow.d2_a1n(p.n, ARRAY[p.b1, p.b2, p.b3, p.b4, p.b5], a.av,
                                     ARRAY[CASE WHEN p.t1 THEN 0 ELSE bo.lo[1] END, CASE WHEN p.t2 THEN 0 ELSE bo.lo[2] END, CASE WHEN p.t3 THEN 0 ELSE bo.lo[3] END,
                                           CASE WHEN p.t4 THEN 0 ELSE bo.lo[4] END, CASE WHEN p.t5 THEN 0 ELSE bo.lo[5] END]::bigint[],
                                     ARRAY[CASE WHEN p.t1 THEN 4 WHEN bo.hi[1] IS NULL THEN p.n - q.pub ELSE least(bo.hi[1], p.n - q.pub) END,
                                           CASE WHEN p.t2 THEN 4 WHEN bo.hi[2] IS NULL THEN p.n - q.pub ELSE least(bo.hi[2], p.n - q.pub) END,
                                           CASE WHEN p.t3 THEN 4 WHEN bo.hi[3] IS NULL THEN p.n - q.pub ELSE least(bo.hi[3], p.n - q.pub) END,
                                           CASE WHEN p.t4 THEN 4 WHEN bo.hi[4] IS NULL THEN p.n - q.pub ELSE least(bo.hi[4], p.n - q.pub) END,
                                           CASE WHEN p.t5 THEN 4 WHEN bo.hi[5] IS NULL THEN p.n - q.pub ELSE least(bo.hi[5], p.n - q.pub) END]::bigint[], 5)
                    ELSE ARRAY[false, false, false, false, false] END AS v) r
)
SELECT e.team, e.quarter_start,
       CASE WHEN e.vn THEN e.n END AS items,
       CASE WHEN e.v1 THEN e.b1 END AS before_or_at_resolution,
       CASE WHEN e.v2 THEN e.b2 END AS within_7_days,
       CASE WHEN e.v3 THEN e.b3 END AS within_30_days,
       CASE WHEN e.v4 THEN e.b4 END AS later,
       CASE WHEN e.v5 THEN e.b5 END AS no_history
FROM equipe_vis e
UNION ALL
SELECT '(produit)'::text AS team, p.quarter_start,
       CASE WHEN p.vn THEN p.n END, CASE WHEN p.v1 THEN p.b1 END, CASE WHEN p.v2 THEN p.b2 END, CASE WHEN p.v3 THEN p.b3 END,
       CASE WHEN p.v4 THEN p.b4 END, CASE WHEN p.v5 THEN p.b5 END
FROM produit_vis p;

CREATE OR REPLACE VIEW flow.v_teams AS
WITH comptes AS (
    SELECT t.id, t.name, t.team_type, count(i.key) AS n
    FROM flow.teams t
    LEFT JOIN flow.issue_teams it ON it.team_id = t.id
    LEFT JOIN flow.issues i ON i.key = it.issue_key AND i.out_of_export_at IS NULL
    GROUP BY t.id, t.name, t.team_type
),
statuts AS (       -- D5-a : les cellules de flow.v_team_status de chaque équipe (première équipe du ticket)
    SELECT g.team_id, count(*) FILTER (WHERE g.c < 5) AS k, coalesce(sum(g.c) FILTER (WHERE g.c >= 5), 0) AS visibles
    FROM (SELECT i.team_id, i.type, i.status_category, i.status, count(*) AS c
          FROM flow.issues i
          WHERE i.out_of_export_at IS NULL AND i.team_id IS NOT NULL
          GROUP BY 1, 2, 3, 4) g
    GROUP BY g.team_id
),
ids_bruts AS (
    SELECT e.element ->> 'name' AS team, e.element ->> 'jira_team_id' AS jira_team_id, count(DISTINCT dernier.issue_key) AS n
    FROM (
        SELECT DISTINCT ON (s.issue_key) s.issue_key, s.teams
        FROM flow.raw_issue_snapshots s
        JOIN flow.issues i ON i.key = s.issue_key AND i.out_of_export_at IS NULL
        ORDER BY s.issue_key, s.run_id DESC
    ) dernier
    CROSS JOIN LATERAL jsonb_array_elements(dernier.teams) AS e(element)
    WHERE e.element ->> 'jira_team_id' IS NOT NULL
    GROUP BY 1, 2
),
famille AS (       -- D5-b et A1e : les identifiants du même nom, avec le compte brut du nom ; k0 identifiants masqués, v visibles
    SELECT c.name AS team, c.n AS total,
           count(*) FILTER (WHERE b.n < 5) AS k0,
           count(*) FILTER (WHERE b.n >= 5) AS v,
           coalesce(sum(b.n) FILTER (WHERE b.n >= 5), 0) AS visibles
    FROM comptes c
    JOIN ids_bruts b ON b.team = c.name
    GROUP BY c.name, c.n
)
SELECT c.name AS team, c.team_type,
       CASE WHEN c.n < 5 THEN NULL
            WHEN s.k >= 1 AND c.n - s.visibles <= s.k THEN NULL                                    -- D5-a : une cellule de statut serait épinglée
            WHEN f.k0 = 0 AND abs(f.visibles - c.n) BETWEEN 1 AND 4 THEN NULL                        -- D5-b : écart de 1 à 4 avec les identifiants
            WHEN f.team IS NOT NULL AND c.n - (f.k0 + f.v) < 5 THEN NULL                             -- A1e : le compte moins la somme des bornes basses (1 par identifiant) sous 5
            ELSE c.n END AS tickets
FROM comptes c
LEFT JOIN statuts s ON s.team_id = c.id
LEFT JOIN famille f ON f.team = c.name;

CREATE OR REPLACE VIEW flow.v_team_jira_ids AS
WITH ids_bruts AS (
    SELECT e.element ->> 'name' AS team, e.element ->> 'jira_team_id' AS jira_team_id, count(DISTINCT dernier.issue_key) AS n
    FROM (
        SELECT DISTINCT ON (s.issue_key) s.issue_key, s.teams
        FROM flow.raw_issue_snapshots s
        JOIN flow.issues i ON i.key = s.issue_key AND i.out_of_export_at IS NULL
        ORDER BY s.issue_key, s.run_id DESC
    ) dernier
    CROSS JOIN LATERAL jsonb_array_elements(dernier.teams) AS e(element)
    WHERE e.element ->> 'jira_team_id' IS NOT NULL
    GROUP BY 1, 2
),
famille AS (
    SELECT b.team,
           count(*) FILTER (WHERE b.n < 5) AS k0,
           count(*) FILTER (WHERE b.n >= 5) AS v,
           coalesce(sum(b.n) FILTER (WHERE b.n >= 5), 0) AS visibles
    FROM ids_bruts b
    GROUP BY b.team
),
noms_visibles AS ( -- les noms dont la vue des noms publie le compte (celle-ci applique D5-a, D5-b, A1e et le compte sous 5) ; les autres sont masqués
    SELECT vt.team, vt.tickets AS total FROM flow.v_teams vt WHERE vt.tickets IS NOT NULL
),
decision AS (      -- A1 sur « compte = somme des identifiants » : k0 termes masqués (bornes [1, 4]), les identifiants publiés pesant leur somme ; relation impossible : rien de plus
    SELECT f.team,
           CASE WHEN f.k0 >= 1 AND nv.total - f.visibles BETWEEN f.k0 AND 4 * f.k0
                THEN NOT (flow.d2_a1n(nv.total, ARRAY[f.visibles::bigint] || array_fill(NULL::bigint, ARRAY[f.k0::integer]),
                                      ARRAY[true] || array_fill(false, ARRAY[f.k0::integer]),
                                      ARRAY[0::bigint] || array_fill(1::bigint, ARRAY[f.k0::integer]),
                                      ARRAY[NULL::bigint] || array_fill(4::bigint, ARRAY[f.k0::integer]), 5))[1]
                ELSE false END AS tout_masque
    FROM famille f
    JOIN noms_visibles nv ON nv.team = f.team
),
lignes AS (
    SELECT b.team, b.jira_team_id, b.n,
           (nv.team IS NULL) AS masque_avant,         -- m1, 5.11 option A élargie : le compte du nom est masqué, TOUS ses identifiants visibles le sont aussi
           coalesce(d.tout_masque, false) AS tout_masque
    FROM ids_bruts b
    LEFT JOIN noms_visibles nv ON nv.team = b.team
    LEFT JOIN decision d ON d.team = b.team
)
SELECT x.team, x.jira_team_id,
       CASE WHEN x.n < 5 THEN NULL
            WHEN x.masque_avant THEN NULL
            WHEN x.tout_masque THEN NULL                -- A1 : le contrôle échoue, tous les identifiants publiés du nom sont masqués
            ELSE x.n END AS tickets
FROM lignes x;

-- flow.photo_masque : le corps de 0036, mot pour mot, sauf la voisine de D15 (première candidate dans l'ordre des clés, borne enregistrée NULL ; D19, Q3 bis).
CREATE OR REPLACE FUNCTION flow.photo_masque(sem date[], eq text[], ver integer[], val bigint[], extra bigint[],
                                             lim_boucle integer DEFAULT NULL, lim_balayages bigint DEFAULT NULL)
    RETURNS TABLE (rang integer, v_found boolean, v_found_open boolean, v_corrected_at_week boolean, v_corrected_now boolean, v_reopened boolean,
                   v_dc boolean, v_dwa boolean, v_rw boolean, v_rwd boolean)
    LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    t constant integer := 5;                                 -- le plancher
    prod constant text := '(produit)';
    n integer := coalesce(array_length(sem, 1), 0);
    paire_de integer[] := ARRAY[0, 1, 4, 0, 4, 0, 6, 0, 8];  -- colonne -> colonne du tout de sa paire (0 : aucune), PAIRES_PHOTO de tools/flow_views.py
    vis boolean[];                                           -- visibilité de chaque compte, à plat : (ligne - 1) x 9 + colonne
    regle smallint[];                                        -- première règle qui a masqué : 1 primaire, 2 paire, 3 D3, 4 D5-d, 5 D2 ou D5-e, 6 D15, 7 inconnue
    reg_a bigint[];                                          -- D5-d : la ligne d'ancrage ; D15 : la borne haute de départ
    termine boolean[];
    serie integer[];
    iter integer := 0;
    limite_b integer;
    phase integer;
    i integer;
    j integer;
    q integer;
    k integer;
    c integer;
    c_deb integer;
    c_fin integer;
    ix integer;
    ix_dc integer;
    ix_dwa integer;
    v integer;
    v2 integer;
    t_i integer;
    pj integer;
    premier boolean;
    y integer;
    r integer;
    w integer;
    m bigint;
    np bigint;
    sv bigint;
    crees bigint;
    sans bigint;
    dernier bigint;
    ancre integer;
    besoin boolean;
    change_s boolean;
    limite_s integer;
    passe_s integer;
    -- variables, relations
    nv integer;
    nr integer;
    var_ix integer[];
    var_d integer[];
    var_m integer[];
    var_u integer[];
    var_dt integer[];                                        -- P5 : D_t latent des lignes sans version d'une semaine de P5 qui n'ont pas de D_r (colonne 10, comme D_r)
    p5_ok boolean[];                                         -- P5 : la ligne sans version (équipe ou produit) appartient à une semaine où P5 est construite
    ok5 boolean;
    hors_anneau boolean[];                                   -- par relation : vrai pour la relation P5 des sommes, que la règle du voisin ne traverse pas
    nb_termes integer[];                                    -- par ligne sans version : le nombre de ses termes retenus (écart 3 de M5)
    pin_zero boolean[];                                      -- cellule épinglée dans l'une des lectures « m = 0 » par ligne
    pin_exces boolean[];                                     -- excès m fixé sous le seuil dans la lecture « U = 0 » de sa ligne (hors exemption)
    v_row integer[];
    v_col integer[];
    avec_termes boolean;
    nterms integer;
    lo0 bigint[];
    hi0 bigint[];
    publiee boolean[];
    valeur bigint[];
    somme_pub bigint;
    rk smallint[];
    rr bigint[];
    tr integer[];
    tv integer[];
    tc smallint[];
    r_deb integer[];
    r_fin integer[];
    borne_m bigint;
    limite_p bigint;
    rec record;
    lo1 bigint[];
    hi1 bigint[];
    vide1 boolean;
    hors1 boolean;
    hors3 boolean;
    lo2 bigint[];
    hi2 bigint[];
    lo3 bigint[];
    hi3 bigint[];
    vide3 boolean;
    epingle integer;
    -- voisine
    vus boolean[];
    front boolean[];
    anneau boolean[];
    progres boolean;
    touche boolean;
    trouve boolean;
    meilleure integer;
    haut bigint;
    pub_n integer;
BEGIN
    IF n = 0 THEN
        RETURN;
    END IF;
    vis := array_fill(false, ARRAY[n * 9]);
    regle := array_fill(0::smallint, ARRAY[n * 9]);
    reg_a := array_fill(0::bigint, ARRAY[n * 9]);
    FOR i IN 1..n LOOP                                       -- visibilité de départ : primaire et paires (D11) ; un nul est « inconnue »
        c_deb := CASE WHEN ver[i] IS NULL THEN 6 ELSE 1 END;
        c_fin := CASE WHEN ver[i] IS NULL THEN 9 ELSE 5 END;
        FOR c IN c_deb..c_fin LOOP
            ix := (i - 1) * 9 + c;
            IF val[ix] IS NULL THEN
                regle[ix] := 7;
            ELSIF val[ix] < t THEN
                regle[ix] := 1;
            ELSIF paire_de[c] > 0 AND (val[(i - 1) * 9 + paire_de[c]] IS NULL OR val[(i - 1) * 9 + paire_de[c]] - val[ix] < t) THEN
                regle[ix] := 2;
            ELSE
                vis[ix] := true;
            END IF;
        END LOOP;
    END LOOP;

    <<externe>>
    LOOP
        -- 1. les règles existantes, dans leur ordre : les séries d'équipe (phase 1), D3 (phase 2), la série du produit (phase 3)
        FOR phase IN 1..3 LOOP
            IF phase = 2 THEN
                FOR i IN 1..n LOOP                           -- D3 : une cellule du produit n'est publiée que si toutes les cellules d'équipe de sa colonne le sont
                    IF eq[i] = prod THEN
                        c_deb := CASE WHEN ver[i] IS NULL THEN 6 ELSE 1 END;
                        c_fin := CASE WHEN ver[i] IS NULL THEN 9 ELSE 5 END;
                        FOR c IN c_deb..c_fin LOOP
                            ix := (i - 1) * 9 + c;
                            IF vis[ix] THEN
                                FOR j IN 1..n LOOP
                                    IF eq[j] <> prod AND sem[j] = sem[i] AND ver[j] IS NOT DISTINCT FROM ver[i] AND NOT vis[(j - 1) * 9 + c] THEN
                                        vis[ix] := false;
                                        regle[ix] := 3;
                                        EXIT;
                                    END IF;
                                END LOOP;
                            END IF;
                        END LOOP;
                    END IF;
                END LOOP;
                CONTINUE;
            END IF;
            termine := array_fill(false, ARRAY[n]);
            FOR i IN 1..n LOOP
                IF ver[i] IS NULL AND NOT termine[i] AND ((phase = 1 AND eq[i] <> prod) OR (phase = 3 AND eq[i] = prod)) THEN
                    serie := ARRAY[]::integer[];             -- une série : les lignes sans version d'une équipe (ou du produit), dans l'ordre des semaines
                    FOR j IN i..n LOOP
                        IF ver[j] IS NULL AND eq[j] = eq[i] THEN
                            serie := serie || j;
                            termine[j] := true;
                        END IF;
                    END LOOP;
                    w := cardinality(serie);
                    limite_s := 2 * w + 1;
                    passe_s := 0;
                    LOOP
                        IF passe_s >= limite_s THEN
                            RAISE EXCEPTION 'v_version_quality_photo : le masquage de la ligne sans version ne se stabilise pas en % passes', limite_s;
                        END IF;
                        passe_s := passe_s + 1;
                        change_s := false;
                        FOR c IN 6..7 LOOP                   -- D5-d sur les seules cellules encore publiées
                            dernier := NULL;
                            ancre := NULL;
                            FOR k IN 1..w LOOP
                                j := serie[k];
                                ix := (j - 1) * 9 + c;
                                IF vis[ix] THEN
                                    IF dernier IS NOT NULL AND abs(val[ix] - dernier) BETWEEN 1 AND t - 1 THEN
                                        vis[ix] := false;
                                        regle[ix] := 4;
                                        reg_a[ix] := ancre;
                                        change_s := true;
                                    ELSE
                                        dernier := val[ix];
                                        ancre := j;
                                    END IF;
                                END IF;
                            END LOOP;
                        END LOOP;
                        FOR k IN 1..w LOOP                   -- D2 sur chaque semaine (même règle que flow.photo_serie de 0022, y compris pour une ligne sans ligne de version : m = 0, R-20261106-22)
                            j := serie[k];
                            ix_dc := (j - 1) * 9 + 6;
                            ix_dwa := (j - 1) * 9 + 7;
                            IF vis[ix_dc] THEN
                                np := 0;
                                sv := 0;
                                nterms := 0;
                                FOR q IN 1..n LOOP           -- termes de la ligne : les versions de l'équipe et de la semaine ; cachés : cellule masquée
                                    IF ver[q] IS NOT NULL AND eq[q] = eq[j] AND sem[q] = sem[j] THEN
                                        nterms := nterms + 1;
                                        IF vis[(q - 1) * 9 + 1] THEN
                                            sv := sv + val[(q - 1) * 9 + 1];
                                        ELSE
                                            np := np + 1;
                                        END IF;
                                    END IF;
                                END LOOP;
                                crees := val[ix_dc];
                                sans := val[ix_dwa];
                                besoin := false;
                                -- aucune ligne de version dans la semaine : pas de garde-fou (écart D4 (d) rétabli, R-20261106-22), m = np = 0 comme flow.photo_serie de 0022
                                FOREACH m IN ARRAY ARRAY[np, np + coalesce(extra[j], 0)] LOOP
                                    besoin := besoin OR coalesce(CASE WHEN vis[ix_dwa]
                                        THEN ((m >= 1 AND (m < 2 OR crees - sans - sv < 5 OR crees - sans - sv = 4 * m))
                                              OR (m = 0 AND sv - (crees - sans) < 5))
                                        ELSE (1 + m < 2 OR crees - sv < 5 OR crees - sv = 4 * (1 + m))
                                        END, false);
                                END LOOP;
                                IF besoin THEN
                                    IF vis[ix_dwa] THEN
                                        vis[ix_dwa] := false;
                                        regle[ix_dwa] := 5;
                                    ELSE
                                        vis[ix_dc] := false;
                                        regle[ix_dc] := 5;
                                    END IF;
                                    change_s := true;
                                END IF;
                            END IF;
                        END LOOP;
                        EXIT WHEN NOT change_s;
                    END LOOP;
                END IF;
            END LOOP;
        END LOOP;

        -- P5 (R-20261104-49, Q1 e) : les lignes sans version des semaines où le produit a des lignes d'équipe sans version (les deux comptes y sont toujours là)
        p5_ok := array_fill(false, ARRAY[n]);
        FOR i IN 1..n LOOP
            IF eq[i] = prod AND ver[i] IS NULL THEN
                ok5 := false;
                FOR j IN 1..n LOOP
                    IF eq[j] <> prod AND ver[j] IS NULL AND sem[j] = sem[i] THEN
                        ok5 := true;
                        p5_ok[j] := true;
                    END IF;
                END LOOP;
                IF ok5 THEN
                    p5_ok[i] := true;
                END IF;
            END IF;
        END LOOP;

        -- 2. variables : les cellules de comptage dans l'ordre des clés, puis D_r et m_r après les cellules de leur ligne
        nv := 0;
        var_ix := array_fill(0, ARRAY[n * 9]);
        var_d := array_fill(0, ARRAY[n]);
        var_m := array_fill(0, ARRAY[n]);
        var_u := array_fill(0, ARRAY[n]);
        var_dt := array_fill(0, ARRAY[n]);
        nb_termes := array_fill(0, ARRAY[n]);
        v_row := ARRAY[]::integer[];
        v_col := ARRAY[]::integer[];
        FOR i IN 1..n LOOP
            c_deb := CASE WHEN ver[i] IS NULL THEN 6 ELSE 1 END;
            c_fin := CASE WHEN ver[i] IS NULL THEN 9 ELSE 5 END;
            FOR c IN c_deb..c_fin LOOP
                nv := nv + 1;
                var_ix[(i - 1) * 9 + c] := nv;
                v_row[nv] := i;
                v_col[nv] := c;
            END LOOP;
            IF ver[i] IS NULL THEN
                avec_termes := false;
                FOR j IN 1..n LOOP
                    IF ver[j] IS NOT NULL AND eq[j] = eq[i] AND sem[j] = sem[i] THEN
                        avec_termes := true;
                        EXIT;
                    END IF;
                END LOOP;
                IF avec_termes THEN
                    nv := nv + 1;
                    var_d[i] := nv;
                    v_row[nv] := i;
                    v_col[nv] := 10;
                    nv := nv + 1;
                    var_m[i] := nv;
                    v_row[nv] := i;
                    v_col[nv] := 11;
                    nv := nv + 1;                            -- U : terme latent des versions non retenues (D4 (d), M1 a), sans borne haute
                    var_u[i] := nv;
                    v_row[nv] := i;
                    v_col[nv] := 12;
                ELSIF p5_ok[i] THEN
                    nv := nv + 1;                            -- D_t de P5 : sans borne haute, comme D_r, à la même place dans l'ordre des clés
                    var_dt[i] := nv;
                    v_row[nv] := i;
                    v_col[nv] := 10;
                END IF;
            END IF;
        END LOOP;
        lo0 := array_fill(0::bigint, ARRAY[nv]);
        hi0 := array_fill(NULL::bigint, ARRAY[nv]);
        publiee := array_fill(false, ARRAY[nv]);
        valeur := array_fill(NULL::bigint, ARRAY[nv]);
        somme_pub := 0;
        pub_n := 0;
        FOR v IN 1..nv LOOP                                  -- bornes de départ (B15)
            IF v_col[v] <= 9 THEN
                i := v_row[v];
                c := v_col[v];
                ix := (i - 1) * 9 + c;
                IF vis[ix] THEN
                    publiee[v] := true;
                    valeur[v] := val[ix];
                    lo0[v] := val[ix];
                    hi0[v] := val[ix];
                    somme_pub := somme_pub + val[ix];
                    pub_n := pub_n + 1;
                ELSIF regle[ix] = 1 THEN
                    hi0[v] := t - 1;
                ELSIF regle[ix] = 2 THEN
                    IF vis[(i - 1) * 9 + paire_de[c]] THEN
                        hi0[v] := greatest(t - 1, val[(i - 1) * 9 + paire_de[c]]);
                    END IF;
                ELSIF regle[ix] = 6 THEN
                    IF reg_a[ix] IS NOT NULL THEN            -- voisine qui était la seule candidate : reg_a NULL, pas de borne haute (B15) ; greatest ignorerait le NULL
                        hi0[v] := greatest(t - 1, reg_a[ix]);
                    END IF;
                END IF;                                    -- inconnue, D3, D5-d (P3), D2 et D5-e : pas de borne haute
            END IF;
        END LOOP;
        IF iter = 0 THEN
            limite_b := coalesce(lim_boucle, pub_n + 1);     -- LOOP-MAX C + 1, C : les cellules publiées au début de la boucle
        END IF;

        rk := ARRAY[]::smallint[];
        rr := ARRAY[]::bigint[];
        tr := ARRAY[]::integer[];
        tv := ARRAY[]::integer[];
        tc := ARRAY[]::smallint[];
        nr := 0;
        FOR i IN 1..n LOOP                                   -- P1 : partie <= tout, sur une ligne
            c_deb := CASE WHEN ver[i] IS NULL THEN 6 ELSE 1 END;
            c_fin := CASE WHEN ver[i] IS NULL THEN 9 ELSE 5 END;
            FOR c IN c_deb..c_fin LOOP                       -- termes dans l'ordre des clés, relations rangées par leur premier terme (comme _construire de Python)
                IF paire_de[c] > c THEN                      -- c est une partie dont le tout vient après : la partie d'abord
                    nr := nr + 1;
                    rk := rk || 2::smallint;
                    rr := rr || 0::bigint;
                    tr := tr || nr || nr;
                    tv := tv || var_ix[(i - 1) * 9 + c] || var_ix[(i - 1) * 9 + paire_de[c]];
                    tc := tc || 1::smallint || (-1)::smallint;
                END IF;
                FOR q IN c + 1..c_fin LOOP                   -- c est le tout d'une partie qui vient après : le tout d'abord
                    IF paire_de[q] = c THEN
                        nr := nr + 1;
                        rk := rk || 2::smallint;
                        rr := rr || 0::bigint;
                        tr := tr || nr || nr;
                        tv := tv || var_ix[(i - 1) * 9 + c] || var_ix[(i - 1) * 9 + q];
                        tc := tc || (-1)::smallint || 1::smallint;
                    END IF;
                END LOOP;
            END LOOP;
        END LOOP;
        FOR i IN 1..n LOOP                                   -- P2 : ligne à compléter de chaque ligne sans version qui a des lignes de version
            IF ver[i] IS NULL AND var_d[i] > 0 THEN
                nr := nr + 1;                                -- créés = sans affects + D
                rk := rk || 1::smallint;
                rr := rr || 0::bigint;
                tr := tr || nr || nr || nr;
                tv := tv || var_ix[(i - 1) * 9 + 6] || var_ix[(i - 1) * 9 + 7] || var_d[i];
                tc := tc || 1::smallint || (-1)::smallint || (-1)::smallint;
                FOR j IN 1..n LOOP                           -- D >= chaque trouvé (D d'abord : sa clé précède celle des lignes de version ; avant D + m, à premier terme égal)
                    IF ver[j] IS NOT NULL AND eq[j] = eq[i] AND sem[j] = sem[i] THEN
                        nr := nr + 1;
                        rk := rk || 2::smallint;
                        rr := rr || 0::bigint;
                        tr := tr || nr || nr;
                        tv := tv || var_d[i] || var_ix[(j - 1) * 9 + 1];
                        tc := tc || (-1)::smallint || 1::smallint;
                    END IF;
                END LOOP;
                nr := nr + 1;                                -- D + m = somme des trouvés retenus + U (U : les versions non retenues, M1 a)
                rk := rk || 1::smallint;
                rr := rr || 0::bigint;
                tr := tr || nr || nr || nr;
                tv := tv || var_d[i] || var_m[i] || var_u[i];
                tc := tc || 1::smallint || 1::smallint || (-1)::smallint;
                nb_termes[i] := 0;
                FOR j IN 1..n LOOP
                    IF ver[j] IS NOT NULL AND eq[j] = eq[i] AND sem[j] = sem[i] THEN
                        tr := tr || nr;
                        tv := tv || var_ix[(j - 1) * 9 + 1];
                        tc := tc || (-1)::smallint;
                        nb_termes[i] := nb_termes[i] + 1;
                    END IF;
                END LOOP;
            END IF;
        END LOOP;
        FOR v IN 1..nv LOOP                                  -- P3 : chaîne de D5-d, x <= ancre + (T - 1) ; termes dans l'ordre des clés, rangées par premier terme
            IF v_col[v] <= 9 THEN
                FOR passe_p IN 1..2 LOOP                        -- passe 1 : v est l'ancre (coefficient -1) ; passe 2 : v est la cellule x (coefficient +1)
                    FOR v2 IN v + 1..nv LOOP
                        IF v_col[v2] <= 9 THEN
                            -- passe 1 : x = v2, ancre = v ; passe 2 : x = v, ancre = v2
                            ix := CASE WHEN passe_p = 1 THEN (v_row[v2] - 1) * 9 + v_col[v2] ELSE (v_row[v] - 1) * 9 + v_col[v] END;
                            IF NOT vis[ix] AND regle[ix] = 4
                               AND var_ix[(reg_a[ix]::integer - 1) * 9 + (CASE WHEN passe_p = 1 THEN v_col[v2] ELSE v_col[v] END)]
                                   = (CASE WHEN passe_p = 1 THEN v ELSE v2 END)
                               AND v_col[v] = v_col[v2] THEN
                                nr := nr + 1;
                                rk := rk || 2::smallint;
                                rr := rr || (t - 1)::bigint;
                                tr := tr || nr || nr;
                                tv := tv || v || v2;
                                tc := tc || (CASE WHEN passe_p = 1 THEN (-1) ELSE 1 END)::smallint || (CASE WHEN passe_p = 1 THEN 1 ELSE (-1) END)::smallint;
                            END IF;
                        END IF;
                    END LOOP;
                END LOOP;
            END IF;
        END LOOP;
        FOR t_i IN 1..n LOOP                                 -- P4 : cellule du produit = somme des cellules d'équipe de la semaine et de la version
            IF eq[t_i] <> prod THEN                          -- rangées par leur premier terme : la première ligne d'équipe de la semaine et de la version
                premier := true;
                FOR j IN 1..t_i - 1 LOOP
                    IF eq[j] <> prod AND sem[j] = sem[t_i] AND ver[j] IS NOT DISTINCT FROM ver[t_i] THEN
                        premier := false;
                        EXIT;
                    END IF;
                END LOOP;
                pj := 0;
                IF premier THEN
                    FOR j IN 1..n LOOP
                        IF eq[j] = prod AND sem[j] = sem[t_i] AND ver[j] IS NOT DISTINCT FROM ver[t_i] THEN
                            pj := j;
                            EXIT;
                        END IF;
                    END LOOP;
                END IF;
                IF pj > 0 THEN
                    c_deb := CASE WHEN ver[t_i] IS NULL THEN 6 ELSE 1 END;
                    c_fin := CASE WHEN ver[t_i] IS NULL THEN 9 ELSE 5 END;
                    FOR c IN c_deb..c_fin LOOP
                        nr := nr + 1;
                        rk := rk || 1::smallint;
                        rr := rr || 0::bigint;
                        FOR j IN 1..n LOOP                   -- les cellules d'équipe d'abord (clés plus petites), la cellule du produit en dernier
                            IF eq[j] <> prod AND sem[j] = sem[t_i] AND ver[j] IS NOT DISTINCT FROM ver[t_i] THEN
                                tr := tr || nr;
                                tv := tv || var_ix[(j - 1) * 9 + c];
                                tc := tc || (-1)::smallint;
                            END IF;
                        END LOOP;
                        tr := tr || nr;
                        tv := tv || var_ix[(pj - 1) * 9 + c];
                        tc := tc || 1::smallint;
                    END LOOP;
                END IF;
            END IF;
        END LOOP;
        -- P5 (R-20261104-49, Q1 e), après P4 : les défauts distincts du produit D_P = somme des D_t, redondante (conséquence de P4 sur créés et sans affects), et,
        -- pour une ligne sans D_r de P2, créés - sans affects - D_t = 0. Relations rangées par premier terme croissant, comme le tri de Python ; la relation des
        -- sommes n'est pas traversée par la règle du voisin (hors_anneau). Replaces: nothing (relation neuve). Removal: falls with P5.
        hors_anneau := ARRAY[]::boolean[];
        FOR v IN 1..nv LOOP
            i := v_row[v];
            IF v_col[v] = 6 AND var_dt[i] > 0 THEN
                nr := nr + 1;
                rk := rk || 1::smallint;
                rr := rr || 0::bigint;
                tr := tr || nr || nr || nr;
                tv := tv || var_ix[(i - 1) * 9 + 6] || var_ix[(i - 1) * 9 + 7] || var_dt[i];
                tc := tc || 1::smallint || (-1)::smallint || (-1)::smallint;
            END IF;
            IF v_col[v] = 10 AND p5_ok[i] AND eq[i] <> prod THEN
                premier := true;                             -- la somme est rangée par la première ligne d'équipe sans version de la semaine
                FOR j IN 1..i - 1 LOOP
                    IF eq[j] <> prod AND ver[j] IS NULL AND sem[j] = sem[i] THEN
                        premier := false;
                        EXIT;
                    END IF;
                END LOOP;
                IF premier THEN
                    nr := nr + 1;
                    rk := rk || 1::smallint;
                    rr := rr || 0::bigint;
                    hors_anneau[nr] := true;
                    FOR j IN 1..n LOOP                       -- les D_t d'équipe d'abord (clés plus petites), le D_P du produit en dernier
                        IF eq[j] <> prod AND ver[j] IS NULL AND sem[j] = sem[i] THEN
                            tr := tr || nr;
                            tv := tv || CASE WHEN var_d[j] > 0 THEN var_d[j] ELSE var_dt[j] END;
                            tc := tc || (-1)::smallint;
                        END IF;
                    END LOOP;
                    FOR j IN 1..n LOOP
                        IF eq[j] = prod AND ver[j] IS NULL AND sem[j] = sem[i] THEN
                            tr := tr || nr;
                            tv := tv || CASE WHEN var_d[j] > 0 THEN var_d[j] ELSE var_dt[j] END;
                            tc := tc || 1::smallint;
                            EXIT;
                        END IF;
                    END LOOP;
                END IF;
            END IF;
        END LOOP;
        r_deb := ARRAY[]::integer[];
        r_fin := ARRAY[]::integer[];
        FOR k IN 1..coalesce(array_length(tr, 1), 0) LOOP
            IF tr[k] > coalesce(array_length(r_deb, 1), 0) THEN
                r_deb[tr[k]] := k;
            END IF;
            r_fin[tr[k]] := k;
        END LOOP;

        -- 3. propagation dans les quatre lectures de l'excès
        borne_m := (somme_pub + t) * (nv + 1);
        limite_p := coalesce(lim_balayages, 1 + nv * (2 * borne_m + 3));     -- PROPAGATION-MAX 1 + V x (2M + 3)
        lo1 := ARRAY[]::bigint[];
        hi1 := ARRAY[]::bigint[];
        vide1 := false;
        hors1 := false;
        FOR rec IN SELECT * FROM flow.propager_bornes(lo0, hi0, rk, rr, tr, tv, tc, borne_m, limite_p) LOOP
            lo1[rec.rang] := rec.borne_lo;
            hi1[rec.rang] := rec.borne_hi;
            vide1 := rec.vide;
            hors1 := rec.limite_atteinte;
        END LOOP;
        IF hors1 THEN                                        -- limite de balayages ou borne au-dessus de M : erreur, rien n'est publié (comme MasquageInstable)
            RAISE EXCEPTION 'v_version_quality_photo : la propagation atteint sa limite de balayages ou une borne au-dessus de M';
        END IF;
        IF vide1 THEN                                       -- la lecture « m libre » n'est jamais écartée : un intervalle vide est une erreur
            RAISE EXCEPTION 'v_version_quality_photo : la propagation donne un intervalle vide dans la lecture où m est libre';
        END IF;
        pin_zero := array_fill(false, ARRAY[nv]);
        pin_exces := array_fill(false, ARRAY[nv]);
        FOR i IN 1..n LOOP                                   -- par ligne (M2 a, M7 a) : lectures « m_r = 0 », « U_r = 0 » et « U_r = 0 et m_r = 0 », les autres lignes libres
            IF var_m[i] > 0 THEN
              FOR lect IN 1..3 LOOP                          -- 1 : m = 0 ; 2 : U = 0 ; 3 : U = 0 et m = 0
                IF (lect = 1 AND lo1[var_m[i]] = 0) OR (lect = 2 AND lo1[var_u[i]] = 0)
                   OR (lect = 3 AND lo1[var_m[i]] = 0 AND lo1[var_u[i]] = 0) THEN     -- le pari tient encore (sinon : lecture vide, écartée)
                    lo2 := lo0;
                    hi2 := hi0;
                    IF lect <> 2 THEN
                        lo2[var_m[i]] := 0;
                        hi2[var_m[i]] := 0;
                    END IF;
                    IF lect >= 2 THEN
                        lo2[var_u[i]] := 0;
                        hi2[var_u[i]] := 0;
                    END IF;
                    lo3 := ARRAY[]::bigint[];
                    hi3 := ARRAY[]::bigint[];
                    vide3 := false;
                    hors3 := false;
                    FOR rec IN SELECT * FROM flow.propager_bornes(lo2, hi2, rk, rr, tr, tv, tc, borne_m,
                                                                  least(limite_p, 4 * (nv + nr) + 10)) LOOP         -- PROPAGATION-ZERO-MAX 4 x (V + R) + 10
                        lo3[rec.rang] := rec.borne_lo;
                        hi3[rec.rang] := rec.borne_hi;
                        vide3 := rec.vide;
                        hors3 := rec.limite_atteinte;
                    END LOOP;
                    -- une limite atteinte (PROPAGATION-ZERO-MAX) ou une borne au-dessus de M : erreur, rien n'est publié (échec fermé, M2 a, comme
                    -- MasquageInstable) ; seul un intervalle vide écarte la lecture de cette ligne (le pari est contredit par les cellules publiées)
                    IF hors3 THEN
                        RAISE EXCEPTION 'v_version_quality_photo : une lecture par ligne (m = 0, U = 0 ou les deux) atteint sa limite de balayages ou une borne au-dessus de M';
                    END IF;
                    IF NOT vide3 THEN
                        FOR v IN 1..nv LOOP
                            IF v_col[v] <= 9 AND NOT publiee[v] AND hi3[v] IS NOT NULL AND lo3[v] = hi3[v] THEN
                                pin_zero[v] := true;
                            END IF;
                        END LOOP;
                        -- D15, étape 4 : l'excès m_r fixé sous le seuil dans la lecture « U_r = 0 » de sa ligne est épinglé, sauf pour une ligne à un seul
                        -- terme retenu (exemption : m = 0 par structure) ; ni « m = 0 » ni « U = 0 et m = 0 », où m = 0 est le pari lui-même
                        IF lect = 2 AND hi3[var_m[i]] IS NOT NULL AND lo3[var_m[i]] = hi3[var_m[i]] AND lo3[var_m[i]] < t
                           AND nb_termes[i] <> 1 THEN
                            pin_exces[var_m[i]] := true;
                        END IF;
                    END IF;
                END IF;
              END LOOP;
            END IF;
        END LOOP;

        -- 4. la première variable épinglée, dans l'ordre des clés
        epingle := 0;
        FOR v IN 1..nv LOOP
            IF v_col[v] <= 9 THEN
                IF NOT publiee[v] THEN
                    IF (hi1[v] IS NOT NULL AND lo1[v] = hi1[v]) OR pin_zero[v] THEN
                        epingle := v;
                        EXIT;
                    END IF;
                END IF;
            ELSIF v_col[v] = 11 THEN
                IF pin_exces[v] THEN                         -- excès fixé sous le seuil dans la lecture « U = 0 » de sa ligne (D5-e, X10), hors exemption
                    epingle := v;
                    EXIT;
                END IF;
            END IF;
        END LOOP;
        IF epingle = 0 THEN
            FOR i IN 1..n LOOP
                rang := i;
                v_found := vis[(i - 1) * 9 + 1];
                v_found_open := vis[(i - 1) * 9 + 2];
                v_corrected_at_week := vis[(i - 1) * 9 + 3];
                v_corrected_now := vis[(i - 1) * 9 + 4];
                v_reopened := vis[(i - 1) * 9 + 5];
                v_dc := vis[(i - 1) * 9 + 6];
                v_dwa := vis[(i - 1) * 9 + 7];
                v_rw := vis[(i - 1) * 9 + 8];
                v_rwd := vis[(i - 1) * 9 + 9];
                RETURN NEXT;
            END LOOP;
            RETURN;
        END IF;
        iter := iter + 1;
        IF iter >= limite_b THEN
            RAISE EXCEPTION 'v_version_quality_photo : la propagation des bornes ne se stabilise pas en % passes', limite_b;
        END IF;

        -- 5. la voisine : la plus petite cellule publiée liée à la variable épinglée, anneau après anneau ; les termes latents sont transparents
        vus := array_fill(false, ARRAY[nv]);
        front := array_fill(false, ARRAY[nv]);
        vus[epingle] := true;
        front[epingle] := true;
        y := 0;
        LOOP
            anneau := array_fill(false, ARRAY[nv]);
            LOOP
                progres := false;
                FOR r IN 1..nr LOOP
                    CONTINUE WHEN coalesce(hors_anneau[r], false);       -- la relation P5 des sommes n'est pas traversée par les anneaux
                    touche := false;
                    FOR k IN r_deb[r]..r_fin[r] LOOP
                        IF front[tv[k]] OR (anneau[tv[k]] AND v_col[tv[k]] > 9) THEN
                            touche := true;
                            EXIT;
                        END IF;
                    END LOOP;
                    IF touche THEN
                        FOR k IN r_deb[r]..r_fin[r] LOOP
                            IF NOT vus[tv[k]] AND NOT front[tv[k]] AND NOT anneau[tv[k]] THEN
                                anneau[tv[k]] := true;
                                IF v_col[tv[k]] > 9 THEN
                                    progres := true;
                                END IF;
                            END IF;
                        END LOOP;
                    END IF;
                END LOOP;
                EXIT WHEN NOT progres;
            END LOOP;
            meilleure := 0;
            FOR v IN 1..nv LOOP                              -- candidates : cellules de comptage publiées de l'anneau ; la première de l'ordre des clés, jamais la plus petite valeur (D19, Q3 bis)
                IF anneau[v] AND v_col[v] <= 9 AND publiee[v] THEN
                    meilleure := v;
                    EXIT;
                END IF;
            END LOOP;
            IF meilleure > 0 THEN
                y := meilleure;
                EXIT;
            END IF;
            trouve := false;
            FOR v IN 1..nv LOOP
                IF anneau[v] THEN
                    vus[v] := true;
                    trouve := true;
                END IF;
            END LOOP;
            IF NOT trouve THEN
                RAISE EXCEPTION 'v_version_quality_photo : une cellule épinglée sans cellule publiée à masquer';
            END IF;
            front := anneau;
        END LOOP;
        haut := NULL;                                        -- B15 amendée : aucune borne haute enregistrée, la voisine n'est jamais choisie par sa valeur
        ix := (v_row[y] - 1) * 9 + v_col[y];
        vis[ix] := false;
        regle[ix] := 6;
        reg_a[ix] := haut;
    END LOOP externe;
END
$$;

-- Nom réservé (R-20261122-16) : '(produit)' n'est ni une équipe d'une ligne de photo ni un nom de flow.teams.
ALTER TABLE flow.version_photo_rows
    ADD CONSTRAINT version_photo_rows_team_reserve CHECK (team IS DISTINCT FROM '(produit)');
ALTER TABLE flow.teams
    ADD CONSTRAINT teams_name_reserve CHECK (name <> '(produit)');

-- Marqueur (D9) : la correction de D2 change le masquage du retard, des identifiants et de la photo ; les versions sont croissantes. adopt-n attend 4 et refuse 3.
CREATE OR REPLACE FUNCTION flow.masking_version() RETURNS integer
    LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$ SELECT 3 $$;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

-- Droits : aucun pour PUBLIC ; EXECUTE de flow.d2_a1n au seul rôle des vues de flow, seul lecteur des vues qui l'appellent ; aucun droit entre schémas.
REVOKE ALL ON FUNCTION flow.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION flow.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer) TO pmzilla_flow_views;

-- flow.photo_masque : droits redits comme en 0036 (un CREATE OR REPLACE les conserve) ; marqueur : exécutable par le seul rôle d'import, comme en 0035.
REVOKE ALL ON FUNCTION flow.photo_masque(date[], text[], integer[], bigint[], bigint[], integer, bigint)
    FROM PUBLIC, pmzilla_flow, pmzilla_flow_views, pmzilla_flow_ro, pmzilla_quality_views;
GRANT EXECUTE ON FUNCTION flow.photo_masque(date[], text[], integer[], bigint[], bigint[], integer, bigint) TO pmzilla_flow_views;
REVOKE ALL ON FUNCTION flow.masking_version() FROM PUBLIC, pmzilla_flow_views, pmzilla_flow_ro, pmzilla_quality_views;
GRANT EXECUTE ON FUNCTION flow.masking_version() TO pmzilla_flow;
