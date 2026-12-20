-- Schéma touché : flow (trois vues et une fonction du cycle ; flow.ref_dw_columns, une colonne et son index ; flow.ref_labels, une colonne et deux contraintes ; flow.ref_cycles, la table) ; aucune donnée écrite, aucun rôle créé ou modifié, aucun mot de passe.
-- Retrait du cycle de huit semaines et de la page de préparation d'un cycle (change mothra-cycle-preparation-removal, tâche 5.1, conception D2 ;
-- décisions de l'auteur R-20261205-02, R-20261205-05 et R-20261205-06).
--
-- Ordre, dans une seule transaction, sous le rôle propriétaire :
--   1. garde : si flow.ref_cycles porte une ligne, si flow.ref_labels porte une étiquette de rôle « cycle » ou avec une clé de cycle, ou si une colonne porte un rôle de colonne,
--      la migration s'arrête avec la phrase ci-dessous et la transaction est annulée : aucune perte silencieuse de ligne. Sur la base réelle la partie cycle du référentiel est vide ;
--   2. retrait des droits sur les trois vues et sur la fonction flow.cycle_masque, puis suppression des trois vues et de la fonction ;
--   3. suppression de l'index ref_dw_columns_one_role puis de la colonne column_role ;
--   4. flow.ref_labels : suppression de la colonne cycle_key (sa clé étrangère et le CHECK qui la lie au rôle partent avec elle), puis la contrainte de rôle générée par PostgreSQL pour
--      la contrainte en ligne de 0023 (ref_labels_role_check) est supprimée et remplacée par une contrainte nommée sur les cinq rôles restants ;
--   5. retrait des droits sur flow.ref_cycles puis suppression de la table, sans suppression en cascade : une dépendance restante est un échec, pas une suppression silencieuse.
-- Ne touche à aucune table, colonne, vue ou fonction gardée : flow.ref_labels (autres rôles), flow.ref_dw_columns (is_epic_commitment), flow.ref_dw_statuses (is_governance),
-- flow.ref_state, les tables de définitions, flow.v_epic_governance_wait, flow.d2_a1n, flow.propager_bornes.
--
-- Remplace : migrations 0023 (table des cycles, clé de cycle des étiquettes), 0047 (en entier), 0048 (column_role et son index).
-- Retrait : permanent.

SET LOCAL ROLE pmzilla_owner;

DO $garde$
BEGIN
    IF EXISTS (SELECT 1 FROM flow.ref_cycles)
       OR EXISTS (SELECT 1 FROM flow.ref_labels WHERE role = 'cycle' OR cycle_key IS NOT NULL)
       OR EXISTS (SELECT 1 FROM flow.ref_dw_columns WHERE column_role IS NOT NULL)
    THEN
        RAISE EXCEPTION '%', $m$retrait du cycle : le référentiel porte encore des cycles, rien n'est retiré$m$;
    END IF;
END
$garde$;

REVOKE ALL ON flow.v_cycle_keys, flow.v_cycle_summary, flow.v_cycle_columns
    FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_flow_views, pmzilla_mothra_views, pmzilla_quality_views;
REVOKE ALL ON FUNCTION flow.cycle_masque(bigint[], text[], text[], bigint[], integer, bigint)
    FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_flow_views, pmzilla_mothra_views, pmzilla_quality_views;

DROP VIEW flow.v_cycle_keys, flow.v_cycle_summary, flow.v_cycle_columns;
DROP FUNCTION flow.cycle_masque(bigint[], text[], text[], bigint[], integer, bigint);

DROP INDEX flow.ref_dw_columns_one_role;
ALTER TABLE flow.ref_dw_columns DROP COLUMN column_role;

ALTER TABLE flow.ref_labels DROP COLUMN cycle_key;
ALTER TABLE flow.ref_labels DROP CONSTRAINT ref_labels_role_check;
ALTER TABLE flow.ref_labels ADD CONSTRAINT ref_labels_role_sans_cycle
    CHECK (role IN ('up_merge', 'epic_review', 'pilot_domain', 'ready', 'confirmation'));

REVOKE ALL ON flow.ref_cycles
    FROM PUBLIC, pmzilla_flow, pmzilla_flow_ro, pmzilla_flow_views, pmzilla_mothra_views, pmzilla_quality_views;
DROP TABLE flow.ref_cycles;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
