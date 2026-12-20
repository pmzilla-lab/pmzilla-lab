-- Schéma touché : flow (fonction flow.cycle_masque ; vues v_cycle_keys, v_cycle_summary et v_cycle_columns) ; aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Page « préparation d'un cycle » (R-169), tâche 38.1, lot A2 : les trois vues sur le référentiel des cycles (0023) et l'unité de masquage du cycle en SQL, sous la règle a1n de
-- D19 (conception CP3, CP4 et CP12). La marque du masquage (flow.masking_version) n'est pas relevée : la garde de la tâche 38.5 reconnaît cette migration par l'empreinte du corps
-- de flow.cycle_masque, jamais par le marqueur (décision R-20261123-22) ; la fonction n'a aucun commentaire dans son corps, son empreinte md5 (pg_proc.prosrc) est celle du texte.
--
--   flow.v_cycle_keys      la clé neutre de chaque cycle du référentiel, son début, sa fin et son état (upcoming, running, ended) ; aucun compte, aucun masquage.
--   flow.v_cycle_summary   par cycle, la ligne du domaine pilote : planned, ready, in_epic_review, epic_review_candidates, confirmed_in, declined, without_confirmation,
--                          replanned_before_start (une ligne n'existe qu'à partir d'un épic prévu).
--   flow.v_cycle_columns   par cycle, les quatre colonnes de la correspondance validée et la ligne « unmapped », un zéro compris : cycle, column, role, epics.
-- Les deux vues de comptes sont masquées ensemble, une unité par cycle (flow.cycle_masque), au plancher de 5 (le lecteur refuse tout seuil relevé, tâche 38.3). Aucune équipe, aucune
-- clé de ticket, aucun titre, aucune personne : la ligne du domaine seulement (M3). Un domaine de moins de trois équipes ne donne aucune ligne de compte.
--
-- Règles de comptage (nouvelles, spécifiées ici ; aucune parité promise avec le rapport de flux des épics hors des comptes bruts de la tâche 38.2) :
--   épics du domaine : type Epic, hors export exclu, étiquette du rôle pilot_domain posée à l'instant de la lecture.
--   cycle planifié : celui que le rapport de flux nomme « cycle planifié tel qu'il était au démarrage » (on part du cycle de la plus ancienne étiquette de cycle, on prend la dernière
--   étiquette ajoutée avant le premier jour de ce cycle, et on recommence jusqu'à ce que le cycle ne change plus ; jour lu en UTC). Population de planned : les épics planifiés au
--   démarrage de leur cycle (au moins une étiquette de cycle ajoutée avant le premier jour du cycle de la plus ancienne) ; un épic planifié tard reste hors des comptes ; les
--   colonnes et les confirmations sont calculées sur cette seule population (R-20261031-62, Q116).
--   confirmed_in, declined, without_confirmation : l'étiquette de confirmation ouverte à la fin du dernier jour du cycle (ou du jour de la lecture) ; elle compte dans le cycle
--   seulement si l'étiquette de cycle ouverte à ce même instant est celle du cycle ; sinon, ou sans étiquette, l'épic compte « sans confirmation » (R-20261031-63, Q118), de sorte que
--   confirmed_in + declined + without_confirmation = planned. replanned_before_start : planifiés dont le cycle planifié n'est pas celui de la plus ancienne étiquette.
--   ready (A3, R-20261124-50) : épics de la population dont le statut est dans la colonne de rôle ready, par la colonne seule (source colonne : les vues ne publient rien sans correspondance
--   validée, l'égalité de ready avec la colonne Ready est alors exacte par construction ; un compte par étiquette Ready n'est pas publié ici, sa divergence avec la colonne ferait
--   lever l'unité ; la source par étiquette revient après une mesure de la divergence sur données réelles).
--   Rôle d'une colonne de la correspondance (un seul par colonne, quatre colonnes exactement, sinon aucune ligne : échec fermé) : ready pour la colonne Ready ; review pour la colonne
--   marquée « revue passée » ; candidates pour la colonne de départ ; other pour la quatrième ; la ligne « unmapped » est celle des statuts hors correspondance.
--   RÔLE DE COLONNE PROVISOIRE (A2, R-20261124-50) : le référentiel ne porte pas de rôle review ni candidates ; ce choix ne vaut que pour le jeu synthétique. Un change du référentiel lui
--   donnera un rôle explicite ; d'ici là, sur données réelles, le référentiel des cycles est vide ou sans date de validation, donc aucune ligne de compte n'est rendue.
--   in_epic_review : épics de la population dont le statut est dans la colonne de rôle review. epic_review_candidates (candidats (ii)) : épics de la population dont le statut est dans la colonne
--   de rôle candidates et qui n'ont pas d'étiquette du rôle epic_review ouverte à l'instant de la lecture (un épic refusé puis revenu au départ redevient candidat). Sans correspondance
--   validée (A4), aucune colonne ni aucun candidat n'est calculé : ni l'une ni l'autre vue de comptes ne donne de ligne (l'unité d'un cycle a besoin des deux, CP3).
--   Fuseau (A5) : les jours des étiquettes sont lus en UTC, jamais dans le fuseau de la session ; le fuseau de l'export n'est pas en base. Une étiquette posée entre minuit heure de l'export
--   et minuit UTC, la veille du premier jour d'un cycle, est une cause connue d'écart de la vérification (a) des comptes bruts : un écart revient à l'auteur.
--
-- Unité du cycle (conception CP3, CP4, alignée sur la règle a1n) : treize cellules, les huit comptes du résumé dans l'ordre ci-dessus puis les cinq lignes de colonne triées par la clé
-- fixe (column, role), octet par octet. Relations, dans l'ordre fixe de la propagation : E1 planned = somme des cinq colonnes (eq) ; E2 planned = confirmed_in + declined +
-- without_confirmation (eq) ; ready = colonne de rôle ready (eq) ; in_epic_review = colonne de rôle review (eq) ; epic_review_candidates <= colonne de rôle candidates (le, vraie par
-- construction sur la même population) ; replanned <= planned (le, vraie par construction : les replanifiés sont une partie des planifiés ; amendement du 2026-11-16, R-20261124-50). E1 et E2 n'ont ni terme d'écart ni terme latent. Ordre des règles (D19, étapes 1 à 5) : la règle primaire (une cellule nulle ou sous le seuil
-- est masquée) ; A1 sur E1 puis sur E2 par flow.d2_a1n, jamais une copie, qui ne masque jamais le total ; la règle de la paire (une colonne masquée masque son compte lié, et pour les
-- deux égalités un compte masqué masque sa colonne), les deux répétées jusqu'au point fixe ; puis la boucle de D15 (flow.propager_bornes, jamais une copie) : une cellule masquée qui
-- n'a plus qu'une valeur possible masque sa voisine, la première cellule publiée liée à elle dans l'ordre des clés, et tout repart. Sous a1n, D15 ne masque rien sur le cycle (lemme 4
-- de D19) ; une cellule masquée par D15 contredit la preuve. Borne haute de départ d'une cellule masquée par la règle primaire : seuil - 1, ou aucune borne quand une de ses égalités
-- n'a plus aucun terme publié (la règle n de B15) ; aucune borne pour une cellule masquée par A1, par la paire ou par D15, ni pour une cellule nulle. Échec fermé : une forme
-- inattendue, une limite atteinte, un intervalle vide ou une cellule épinglée sans voisine publiée lève une exception, la vue ne rend rien.
-- Bornes basses du cycle, les mêmes que BORNES de tools/flow_views.py (un test statique les compare ; aucun drapeau de complément) :
-- BORNES-CYCLE planned=1 ready=0 in_epic_review=0 epic_review_candidates=0 confirmed_in=0 declined=0 without_confirmation=0 replanned_before_start=0 epics=0 complement=false
-- Limites déclarées, comparées au lecteur par un test statique :
-- PROPAGATION-MAX 1 + V x (2M + 3)
-- LOOP-MAX C + 1
-- Relations hors de la propagation, déclarées avec leur raison (conception CP6) : une colonne est au plus la somme des cellules d'épics des équipes du domaine dans les statuts de cette
-- colonne (relation avec la vue des statuts par équipe, vérifiée par l'oracle de la tâche 38.0) ; un épic déplacé d'un cycle à l'autre reste dans son cycle d'origine et compte « sans
-- confirmation » dans l'autre, relation non exacte donc hors propagation.
--
-- Droits (R-20261123-23, R-20261124-50 A1) : EXECUTE sur la fonction et SELECT sur les trois vues aux seuls rôles des vues de flow et des vues de Mothra ; aucun autre rôle, PUBLIC compris. Le rôle
-- des vues de Mothra reçoit en plus EXECUTE sur flow.d2_a1n et sur flow.propager_bornes (PostgreSQL vérifie EXECUTE pour le lecteur de la vue, la fonction du cycle les appelle) : trois
-- fonctions et trois vues, rien d'autre ; la matrice des droits les déclare. Ce n'est pas une levée du refus des vues.
-- Remplace : rien (vues et fonction neuves ; la photo et ses tests restent inchangés). Retrait : quand une unité générique (tâche 7.0a) absorbe le cycle, avec les cas partagés du cycle verts.

SET LOCAL ROLE pmzilla_owner;

CREATE FUNCTION flow.cycle_masque(resume bigint[], col_nom text[], col_role text[], col_epics bigint[],
                                  lim_boucle integer DEFAULT NULL, lim_balayages bigint DEFAULT NULL)
    RETURNS TABLE (vis_resume boolean[], vis_colonnes boolean[])
    LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    t constant integer := 5;
    nv constant integer := 13;
    roles constant text[] := ARRAY['candidates', 'other', 'ready', 'review', 'unmapped'];
    lob bigint[] := ARRAY[1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    tr integer[];
    tv integer[];
    tc smallint[];
    r_deb integer[] := ARRAY[1, 7, 11, 13, 15, 17];
    r_fin integer[] := ARRAY[6, 10, 12, 14, 16, 18];
    rk smallint[] := ARRAY[1, 1, 1, 1, 2, 2]::smallint[];
    rr bigint[] := ARRAY[0, 0, 0, 0, 0, 0]::bigint[];
    ord integer[] := ARRAY[]::integer[];
    utilise boolean[] := array_fill(false, ARRAY[5]);
    val bigint[] := array_fill(NULL::bigint, ARRAY[13]);
    vis boolean[] := array_fill(false, ARRAY[13]);
    regle smallint[] := array_fill(0::smallint, ARRAY[13]);
    p_ready integer;
    p_review integer;
    p_cand integer;
    nr integer;
    meilleur integer;
    i integer;
    j integer;
    k integer;
    p integer;
    q integer;
    r integer;
    v integer;
    cp integer;
    np integer;
    passe integer;
    iter integer := 0;
    pub integer;
    limite_b integer;
    limite_p bigint;
    borne_m bigint;
    somme_pub bigint;
    change boolean;
    fixe boolean;
    egal boolean;
    appartient boolean;
    autre_publiee boolean;
    hors boolean;
    vide boolean;
    trouve boolean;
    touche boolean;
    epingle integer;
    y integer;
    tpos integer[];
    tval bigint[];
    tvis boolean[];
    tlo bigint[];
    thi bigint[];
    res boolean[];
    lo0 bigint[];
    hi0 bigint[];
    lo1 bigint[];
    hi1 bigint[];
    vus boolean[];
    front boolean[];
    anneau boolean[];
    rec record;
BEGIN
    IF coalesce(array_length(resume, 1), 0) = 0 AND coalesce(array_length(col_nom, 1), 0) = 0 THEN
        RETURN;
    END IF;
    IF coalesce(array_length(resume, 1), 0) <> 8 OR coalesce(array_length(col_nom, 1), 0) <> 5 OR coalesce(array_length(col_role, 1), 0) <> 5
       OR coalesce(array_length(col_epics, 1), 0) <> 5 THEN
        RAISE EXCEPTION 'cycle_masque : forme inattendue du résumé ou des lignes de colonne';
    END IF;
    FOR i IN 1..5 LOOP
        IF cardinality(array_positions(col_role, roles[i])) <> 1 THEN
            RAISE EXCEPTION 'cycle_masque : forme inattendue du résumé ou des lignes de colonne';
        END IF;
    END LOOP;
    FOR p IN 1..5 LOOP
        meilleur := 0;
        FOR k IN 1..5 LOOP
            IF NOT utilise[k] THEN
                IF meilleur = 0
                   OR coalesce(col_nom[k], '') COLLATE "C" < coalesce(col_nom[meilleur], '') COLLATE "C"
                   OR (coalesce(col_nom[k], '') COLLATE "C" = coalesce(col_nom[meilleur], '') COLLATE "C"
                       AND col_role[k] COLLATE "C" < col_role[meilleur] COLLATE "C") THEN
                    meilleur := k;
                END IF;
            END IF;
        END LOOP;
        utilise[meilleur] := true;
        ord := ord || meilleur;
        val[8 + p] := col_epics[meilleur];
        IF col_role[meilleur] = 'ready' THEN
            p_ready := 8 + p;
        ELSIF col_role[meilleur] = 'review' THEN
            p_review := 8 + p;
        ELSIF col_role[meilleur] = 'candidates' THEN
            p_cand := 8 + p;
        END IF;
    END LOOP;
    FOR i IN 1..8 LOOP
        val[i] := resume[i];
    END LOOP;
    FOR i IN 1..nv LOOP
        IF val[i] IS NULL THEN
            regle[i] := 2;
        ELSIF val[i] < t THEN
            regle[i] := 1;
        ELSE
            vis[i] := true;
        END IF;
    END LOOP;
    tr := ARRAY[1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6];
    tv := ARRAY[1, 9, 10, 11, 12, 13, 1, 5, 6, 7, 2, p_ready, 3, p_review, 4, p_cand, 8, 1];
    tc := ARRAY[1, -1, -1, -1, -1, -1, 1, -1, -1, -1, 1, -1, 1, -1, 1, -1, 1, -1]::smallint[];
    nr := 6;

    <<externe>>
    LOOP
        fixe := false;
        FOR passe IN 1..nv + 1 LOOP
            change := false;
            FOR r IN 1..2 LOOP
                IF vis[1] THEN
                    IF r = 1 THEN
                        tpos := ARRAY[9, 10, 11, 12, 13];
                    ELSE
                        tpos := ARRAY[5, 6, 7];
                    END IF;
                    tval := ARRAY[]::bigint[];
                    tvis := ARRAY[]::boolean[];
                    tlo := ARRAY[]::bigint[];
                    thi := ARRAY[]::bigint[];
                    FOREACH q IN ARRAY tpos LOOP
                        tval := tval || val[q];
                        tvis := tvis || vis[q];
                        tlo := tlo || lob[q];
                        thi := thi || CASE WHEN regle[q] = 1 THEN (t - 1)::bigint ELSE NULL::bigint END;
                    END LOOP;
                    res := flow.d2_a1n(val[1], tval, tvis, tlo, thi, t);
                    FOR j IN 1..cardinality(tpos) LOOP
                        IF vis[tpos[j]] AND NOT res[j] THEN
                            vis[tpos[j]] := false;
                            regle[tpos[j]] := 3;
                            change := true;
                        END IF;
                    END LOOP;
                END IF;
            END LOOP;
            FOR q IN 1..3 LOOP
                cp := CASE q WHEN 1 THEN p_ready WHEN 2 THEN p_review ELSE p_cand END;
                np := CASE q WHEN 1 THEN 2 WHEN 2 THEN 3 ELSE 4 END;
                egal := q <= 2;
                IF NOT vis[cp] AND vis[np] THEN
                    vis[np] := false;
                    regle[np] := 4;
                    change := true;
                END IF;
                IF egal AND NOT vis[np] AND vis[cp] THEN
                    vis[cp] := false;
                    regle[cp] := 4;
                    change := true;
                END IF;
            END LOOP;
            IF NOT change THEN
                fixe := true;
                EXIT;
            END IF;
        END LOOP;
        IF NOT fixe THEN
            RAISE EXCEPTION 'cycle_masque : A1 et la paire ne se stabilisent pas';
        END IF;
        IF limite_b IS NULL THEN
            pub := 0;
            FOR i IN 1..nv LOOP
                IF vis[i] THEN
                    pub := pub + 1;
                END IF;
            END LOOP;
            limite_b := coalesce(lim_boucle, pub + 1);
            IF limite_b < 1 THEN
                RAISE EXCEPTION 'cycle_masque : la propagation des bornes ne se stabilise pas en % passes', limite_b;
            END IF;
        END IF;

        lo0 := array_fill(0::bigint, ARRAY[nv]);
        hi0 := array_fill(NULL::bigint, ARRAY[nv]);
        FOR v IN 1..nv LOOP
            IF vis[v] THEN
                lo0[v] := val[v];
                hi0[v] := val[v];
            ELSE
                lo0[v] := lob[v];
                IF regle[v] = 1 THEN
                    hi0[v] := t - 1;
                    FOR r IN 1..4 LOOP
                        appartient := false;
                        autre_publiee := false;
                        FOR k IN r_deb[r]..r_fin[r] LOOP
                            IF tv[k] = v THEN
                                appartient := true;
                            ELSIF vis[tv[k]] AND tv[k] <> 1 THEN
                                autre_publiee := true;
                            END IF;
                        END LOOP;
                        IF appartient AND NOT autre_publiee THEN
                            hi0[v] := NULL;
                            EXIT;
                        END IF;
                    END LOOP;
                END IF;
            END IF;
        END LOOP;
        somme_pub := 0;
        FOR v IN 1..nv LOOP
            IF vis[v] THEN
                somme_pub := somme_pub + val[v];
            END IF;
        END LOOP;
        borne_m := (somme_pub + t) * (nv + 1);
        limite_p := coalesce(lim_balayages, 1 + nv * (2 * borne_m + 3));
        lo1 := ARRAY[]::bigint[];
        hi1 := ARRAY[]::bigint[];
        vide := false;
        hors := false;
        FOR rec IN SELECT * FROM flow.propager_bornes(lo0, hi0, rk, rr, tr, tv, tc, borne_m, limite_p) LOOP
            lo1[rec.rang] := rec.borne_lo;
            hi1[rec.rang] := rec.borne_hi;
            vide := rec.vide;
            hors := rec.limite_atteinte;
        END LOOP;
        IF hors THEN
            RAISE EXCEPTION 'cycle_masque : la propagation atteint sa limite de balayages ou une borne au-dessus de M';
        END IF;
        IF vide THEN
            RAISE EXCEPTION 'cycle_masque : la propagation donne un intervalle vide';
        END IF;
        epingle := 0;
        FOR v IN 1..nv LOOP
            IF NOT vis[v] AND hi1[v] IS NOT NULL AND lo1[v] = hi1[v] THEN
                epingle := v;
                EXIT;
            END IF;
        END LOOP;
        IF epingle = 0 THEN
            vis_resume := vis[1:8];
            vis_colonnes := array_fill(false, ARRAY[5]);
            FOR p IN 1..5 LOOP
                vis_colonnes[ord[p]] := vis[8 + p];
            END LOOP;
            RETURN NEXT;
            RETURN;
        END IF;
        iter := iter + 1;
        IF iter >= limite_b THEN
            RAISE EXCEPTION 'cycle_masque : la propagation des bornes ne se stabilise pas en % passes', limite_b;
        END IF;
        vus := array_fill(false, ARRAY[nv]);
        front := array_fill(false, ARRAY[nv]);
        vus[epingle] := true;
        front[epingle] := true;
        y := 0;
        LOOP
            anneau := array_fill(false, ARRAY[nv]);
            FOR r IN 1..nr LOOP
                touche := false;
                FOR k IN r_deb[r]..r_fin[r] LOOP
                    IF front[tv[k]] THEN
                        touche := true;
                        EXIT;
                    END IF;
                END LOOP;
                IF touche THEN
                    FOR k IN r_deb[r]..r_fin[r] LOOP
                        IF NOT vus[tv[k]] AND NOT front[tv[k]] THEN
                            anneau[tv[k]] := true;
                        END IF;
                    END LOOP;
                END IF;
            END LOOP;
            FOR v IN 1..nv LOOP
                IF anneau[v] AND vis[v] THEN
                    y := v;
                    EXIT;
                END IF;
            END LOOP;
            IF y > 0 THEN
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
                RAISE EXCEPTION 'cycle_masque : une cellule épinglée sans cellule publiée à masquer';
            END IF;
            front := anneau;
        END LOOP;
        vis[y] := false;
        regle[y] := 5;
    END LOOP externe;
END
$$;

CREATE VIEW flow.v_cycle_keys AS
SELECT c.cycle_key AS cycle, c.start_date AS starts_on, c.end_date AS ends_on,
       CASE WHEN current_date < c.start_date THEN 'upcoming' WHEN current_date > c.end_date THEN 'ended' ELSE 'running' END AS state
FROM flow.ref_cycles c;

CREATE VIEW flow.v_cycle_summary AS
WITH RECURSIVE epics AS (
    SELECT i.key, i.status
    FROM flow.issues i
    WHERE i.type = 'Epic' AND i.out_of_export_at IS NULL
      AND EXISTS (SELECT 1 FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'pilot_domain'
                  WHERE p.issue_key = i.key AND p.added_at <= now() AND (p.removed_at IS NULL OR p.removed_at > now()))
), domaine AS (
    SELECT count(DISTINCT it.team_id) AS equipes
    FROM flow.issue_teams it JOIN epics e ON e.key = it.issue_key
), etiq AS (
    SELECT p.issue_key, l.cycle_key, p.added_at, (p.added_at AT TIME ZONE 'UTC')::date AS jour
    FROM flow.issue_label_periods p
    JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'cycle' AND l.cycle_key IS NOT NULL
    JOIN epics e ON e.key = p.issue_key
), premier AS (
    SELECT DISTINCT ON (x.issue_key) x.issue_key, x.cycle_key
    FROM etiq x
    ORDER BY x.issue_key, x.added_at, x.cycle_key
), suite (issue_key, courant, vus) AS (
    SELECT pr.issue_key, pr.cycle_key, ARRAY[pr.cycle_key]
    FROM premier pr
  UNION ALL
    SELECT s.issue_key, a.cycle_key, s.vus || a.cycle_key
    FROM suite s
    CROSS JOIN LATERAL (SELECT x.cycle_key
                        FROM etiq x JOIN flow.ref_cycles c ON c.cycle_key = s.courant
                        WHERE x.issue_key = s.issue_key AND x.jour < c.start_date
                        ORDER BY x.added_at DESC, x.cycle_key DESC LIMIT 1) a
    WHERE a.cycle_key <> ALL (s.vus)
), plan AS (
    SELECT DISTINCT ON (s.issue_key) s.issue_key, s.courant AS cycle_key, (s.courant <> pr.cycle_key) AS replanifie
    FROM suite s JOIN premier pr ON pr.issue_key = s.issue_key
    ORDER BY s.issue_key, cardinality(s.vus) DESC
), population AS (
    SELECT pl.issue_key, pl.cycle_key, pl.replanifie, e.status
    FROM plan pl
    JOIN epics e ON e.key = pl.issue_key
    JOIN premier pr ON pr.issue_key = pl.issue_key
    JOIN flow.ref_cycles cp ON cp.cycle_key = pr.cycle_key
    WHERE EXISTS (SELECT 1 FROM etiq x WHERE x.issue_key = pl.issue_key AND x.jour < cp.start_date)
), colonnes AS (
    SELECT d.name AS nom, d.position AS pos,
           CASE WHEN d.is_ready THEN 'ready' WHEN d.is_review_passed THEN 'review' WHEN d.is_start THEN 'candidates' ELSE 'other' END AS role
    FROM flow.ref_dw_columns d
), correspondance AS (
    SELECT (SELECT s.mapping_validated_on IS NOT NULL FROM flow.ref_state s)
           AND (SELECT count(*) = 4 AND count(DISTINCT c.role) = 4 FROM colonnes c) AS ok
), detail AS (
    SELECT po.cycle_key, po.replanifie, co.nom AS colonne, co.role AS role,
           EXISTS (SELECT 1 FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'epic_review'
                   WHERE p.issue_key = po.issue_key AND p.added_at <= now() AND (p.removed_at IS NULL OR p.removed_at > now())) AS revue_ouverte,
           (SELECT l.meaning FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'confirmation'
            WHERE p.issue_key = po.issue_key AND p.added_at < f.fin AND (p.removed_at IS NULL OR p.removed_at >= f.fin)
            ORDER BY p.added_at DESC LIMIT 1) AS sens,
           (SELECT l.cycle_key FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'cycle'
            WHERE p.issue_key = po.issue_key AND p.added_at < f.fin AND (p.removed_at IS NULL OR p.removed_at >= f.fin)
            ORDER BY p.added_at DESC LIMIT 1) AS cycle_a_fin
    FROM population po
    JOIN flow.ref_cycles cy ON cy.cycle_key = po.cycle_key
    CROSS JOIN LATERAL (SELECT ((least(cy.end_date, current_date) + 1)::timestamp AT TIME ZONE 'UTC') AS fin) f
    LEFT JOIN flow.ref_dw_statuses st ON st.status = po.status
    LEFT JOIN colonnes co ON co.nom = st.column_name
), brut AS (
    SELECT d.cycle_key,
           count(*) AS planned,
           count(*) FILTER (WHERE d.role = 'ready') AS ready,
           count(*) FILTER (WHERE d.role = 'review') AS in_epic_review,
           count(*) FILTER (WHERE d.role = 'candidates' AND NOT d.revue_ouverte) AS epic_review_candidates,
           count(*) FILTER (WHERE d.sens = 'taken_in' AND d.cycle_a_fin = d.cycle_key) AS confirmed_in,
           count(*) FILTER (WHERE d.sens = 'not_taken_in' AND d.cycle_a_fin = d.cycle_key) AS declined,
           count(*) FILTER (WHERE d.replanifie) AS replanned_before_start
    FROM detail d
    WHERE (SELECT k.ok FROM correspondance k) AND (SELECT m.equipes FROM domaine m) >= 3
    GROUP BY d.cycle_key
), lignes AS (
    SELECT b.cycle_key, k.nom, k.role, k.pos,
           (SELECT count(*) FROM detail d WHERE d.cycle_key = b.cycle_key AND d.colonne IS NOT DISTINCT FROM k.cle) AS epics
    FROM brut b
    CROSS JOIN (SELECT c.nom, c.role, c.pos, c.nom AS cle FROM colonnes c
                UNION ALL SELECT 'unmapped', 'unmapped', 1000000, NULL) k
), tableaux AS (
    SELECT l.cycle_key, array_agg(l.nom ORDER BY l.pos) AS noms, array_agg(l.role ORDER BY l.pos) AS roles, array_agg(l.epics ORDER BY l.pos) AS epics
    FROM lignes l
    GROUP BY l.cycle_key
), unite AS (
    SELECT b.cycle_key, b.planned, b.ready, b.in_epic_review, b.epic_review_candidates, b.confirmed_in, b.declined, b.replanned_before_start,
           a.noms, a.roles, a.epics, m.vis_resume, m.vis_colonnes
    FROM brut b
    JOIN tableaux a ON a.cycle_key = b.cycle_key
    CROSS JOIN LATERAL flow.cycle_masque(
        ARRAY[coalesce(b.planned, 0), coalesce(b.ready, 0), coalesce(b.in_epic_review, 0), coalesce(b.epic_review_candidates, 0),
              coalesce(b.confirmed_in, 0), coalesce(b.declined, 0), coalesce(b.planned - b.confirmed_in - b.declined, 0),
              coalesce(b.replanned_before_start, 0)]::bigint[],
        a.noms, a.roles, a.epics) m
)
SELECT u.cycle_key AS cycle,
       CASE WHEN u.vis_resume[1] THEN u.planned END AS planned,
       CASE WHEN u.vis_resume[2] THEN u.ready END AS ready,
       CASE WHEN u.vis_resume[3] THEN u.in_epic_review END AS in_epic_review,
       CASE WHEN u.vis_resume[4] THEN u.epic_review_candidates END AS epic_review_candidates,
       CASE WHEN u.vis_resume[5] THEN u.confirmed_in END AS confirmed_in,
       CASE WHEN u.vis_resume[6] THEN u.declined END AS declined,
       CASE WHEN u.vis_resume[7] THEN u.planned - u.confirmed_in - u.declined END AS without_confirmation,
       CASE WHEN u.vis_resume[8] THEN u.replanned_before_start END AS replanned_before_start
FROM unite u;

CREATE VIEW flow.v_cycle_columns AS
WITH RECURSIVE epics AS (
    SELECT i.key, i.status
    FROM flow.issues i
    WHERE i.type = 'Epic' AND i.out_of_export_at IS NULL
      AND EXISTS (SELECT 1 FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'pilot_domain'
                  WHERE p.issue_key = i.key AND p.added_at <= now() AND (p.removed_at IS NULL OR p.removed_at > now()))
), domaine AS (
    SELECT count(DISTINCT it.team_id) AS equipes
    FROM flow.issue_teams it JOIN epics e ON e.key = it.issue_key
), etiq AS (
    SELECT p.issue_key, l.cycle_key, p.added_at, (p.added_at AT TIME ZONE 'UTC')::date AS jour
    FROM flow.issue_label_periods p
    JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'cycle' AND l.cycle_key IS NOT NULL
    JOIN epics e ON e.key = p.issue_key
), premier AS (
    SELECT DISTINCT ON (x.issue_key) x.issue_key, x.cycle_key
    FROM etiq x
    ORDER BY x.issue_key, x.added_at, x.cycle_key
), suite (issue_key, courant, vus) AS (
    SELECT pr.issue_key, pr.cycle_key, ARRAY[pr.cycle_key]
    FROM premier pr
  UNION ALL
    SELECT s.issue_key, a.cycle_key, s.vus || a.cycle_key
    FROM suite s
    CROSS JOIN LATERAL (SELECT x.cycle_key
                        FROM etiq x JOIN flow.ref_cycles c ON c.cycle_key = s.courant
                        WHERE x.issue_key = s.issue_key AND x.jour < c.start_date
                        ORDER BY x.added_at DESC, x.cycle_key DESC LIMIT 1) a
    WHERE a.cycle_key <> ALL (s.vus)
), plan AS (
    SELECT DISTINCT ON (s.issue_key) s.issue_key, s.courant AS cycle_key, (s.courant <> pr.cycle_key) AS replanifie
    FROM suite s JOIN premier pr ON pr.issue_key = s.issue_key
    ORDER BY s.issue_key, cardinality(s.vus) DESC
), population AS (
    SELECT pl.issue_key, pl.cycle_key, pl.replanifie, e.status
    FROM plan pl
    JOIN epics e ON e.key = pl.issue_key
    JOIN premier pr ON pr.issue_key = pl.issue_key
    JOIN flow.ref_cycles cp ON cp.cycle_key = pr.cycle_key
    WHERE EXISTS (SELECT 1 FROM etiq x WHERE x.issue_key = pl.issue_key AND x.jour < cp.start_date)
), colonnes AS (
    SELECT d.name AS nom, d.position AS pos,
           CASE WHEN d.is_ready THEN 'ready' WHEN d.is_review_passed THEN 'review' WHEN d.is_start THEN 'candidates' ELSE 'other' END AS role
    FROM flow.ref_dw_columns d
), correspondance AS (
    SELECT (SELECT s.mapping_validated_on IS NOT NULL FROM flow.ref_state s)
           AND (SELECT count(*) = 4 AND count(DISTINCT c.role) = 4 FROM colonnes c) AS ok
), detail AS (
    SELECT po.cycle_key, po.replanifie, co.nom AS colonne, co.role AS role,
           EXISTS (SELECT 1 FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'epic_review'
                   WHERE p.issue_key = po.issue_key AND p.added_at <= now() AND (p.removed_at IS NULL OR p.removed_at > now())) AS revue_ouverte,
           (SELECT l.meaning FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'confirmation'
            WHERE p.issue_key = po.issue_key AND p.added_at < f.fin AND (p.removed_at IS NULL OR p.removed_at >= f.fin)
            ORDER BY p.added_at DESC LIMIT 1) AS sens,
           (SELECT l.cycle_key FROM flow.issue_label_periods p JOIN flow.ref_labels l ON l.label = p.label AND l.role = 'cycle'
            WHERE p.issue_key = po.issue_key AND p.added_at < f.fin AND (p.removed_at IS NULL OR p.removed_at >= f.fin)
            ORDER BY p.added_at DESC LIMIT 1) AS cycle_a_fin
    FROM population po
    JOIN flow.ref_cycles cy ON cy.cycle_key = po.cycle_key
    CROSS JOIN LATERAL (SELECT ((least(cy.end_date, current_date) + 1)::timestamp AT TIME ZONE 'UTC') AS fin) f
    LEFT JOIN flow.ref_dw_statuses st ON st.status = po.status
    LEFT JOIN colonnes co ON co.nom = st.column_name
), brut AS (
    SELECT d.cycle_key,
           count(*) AS planned,
           count(*) FILTER (WHERE d.role = 'ready') AS ready,
           count(*) FILTER (WHERE d.role = 'review') AS in_epic_review,
           count(*) FILTER (WHERE d.role = 'candidates' AND NOT d.revue_ouverte) AS epic_review_candidates,
           count(*) FILTER (WHERE d.sens = 'taken_in' AND d.cycle_a_fin = d.cycle_key) AS confirmed_in,
           count(*) FILTER (WHERE d.sens = 'not_taken_in' AND d.cycle_a_fin = d.cycle_key) AS declined,
           count(*) FILTER (WHERE d.replanifie) AS replanned_before_start
    FROM detail d
    WHERE (SELECT k.ok FROM correspondance k) AND (SELECT m.equipes FROM domaine m) >= 3
    GROUP BY d.cycle_key
), lignes AS (
    SELECT b.cycle_key, k.nom, k.role, k.pos,
           (SELECT count(*) FROM detail d WHERE d.cycle_key = b.cycle_key AND d.colonne IS NOT DISTINCT FROM k.cle) AS epics
    FROM brut b
    CROSS JOIN (SELECT c.nom, c.role, c.pos, c.nom AS cle FROM colonnes c
                UNION ALL SELECT 'unmapped', 'unmapped', 1000000, NULL) k
), tableaux AS (
    SELECT l.cycle_key, array_agg(l.nom ORDER BY l.pos) AS noms, array_agg(l.role ORDER BY l.pos) AS roles, array_agg(l.epics ORDER BY l.pos) AS epics
    FROM lignes l
    GROUP BY l.cycle_key
), unite AS (
    SELECT b.cycle_key, a.noms, a.roles, a.epics, m.vis_colonnes
    FROM brut b
    JOIN tableaux a ON a.cycle_key = b.cycle_key
    CROSS JOIN LATERAL flow.cycle_masque(
        ARRAY[coalesce(b.planned, 0), coalesce(b.ready, 0), coalesce(b.in_epic_review, 0), coalesce(b.epic_review_candidates, 0),
              coalesce(b.confirmed_in, 0), coalesce(b.declined, 0), coalesce(b.planned - b.confirmed_in - b.declined, 0),
              coalesce(b.replanned_before_start, 0)]::bigint[],
        a.noms, a.roles, a.epics) m
)
SELECT u.cycle_key AS cycle, x.nom AS "column", x.role, CASE WHEN u.vis_colonnes[x.k::integer] THEN x.epics END AS epics
FROM unite u
CROSS JOIN LATERAL unnest(u.noms, u.roles, u.epics) WITH ORDINALITY AS x(nom, role, epics, k);

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle

REVOKE ALL ON FUNCTION flow.cycle_masque(bigint[], text[], text[], bigint[], integer, bigint)
    FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT EXECUTE ON FUNCTION flow.cycle_masque(bigint[], text[], text[], bigint[], integer, bigint) TO pmzilla_flow_views, pmzilla_mothra_views;
GRANT EXECUTE ON FUNCTION flow.d2_a1n(bigint, bigint[], boolean[], bigint[], bigint[], integer) TO pmzilla_mothra_views;
GRANT EXECUTE ON FUNCTION flow.propager_bornes(bigint[], bigint[], smallint[], bigint[], integer[], integer[], smallint[], bigint, bigint) TO pmzilla_mothra_views;
REVOKE ALL ON flow.v_cycle_keys FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT ON flow.v_cycle_keys TO pmzilla_flow_views, pmzilla_mothra_views;
REVOKE ALL ON flow.v_cycle_summary FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT ON flow.v_cycle_summary TO pmzilla_flow_views, pmzilla_mothra_views;
REVOKE ALL ON flow.v_cycle_columns FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_quality_views, pmzilla_mothra_views;
GRANT SELECT ON flow.v_cycle_columns TO pmzilla_flow_views, pmzilla_mothra_views;
