-- Schéma touché : flow (tables flow.ref_dw_columns, deux colonnes et deux index uniques partiels ; flow.ref_dw_statuses, une colonne) ; aucune donnée, aucun rôle créé ou modifié, aucun mot de passe.
-- Rôles de colonne, colonne d'engagement des epics et drapeau de gouvernance du référentiel du Discovery Workflow (change des rôles de colonne du référentiel, tâche 3.2, conception R2 à R4 ;
-- décisions de l'auteur R-20261124-50 A2 (b), R-20261124-58 D2 à D4 et R-20261124-60).
--
-- Trois colonnes :
--   flow.ref_dw_columns.column_role         text NULL, CHECK dans ('review', 'candidates'), index unique partiel sur column_role WHERE column_role IS NOT NULL : au plus une colonne par rôle,
--                                           une colonne avec au plus un rôle ; l'absence de rôle est permise (R2) ;
--   flow.ref_dw_columns.is_epic_commitment  boolean NOT NULL, index unique partiel sur is_epic_commitment WHERE is_epic_commitment : au plus une colonne d'engagement des epics (R4) ;
--   flow.ref_dw_statuses.is_governance      boolean NOT NULL : le statut est un statut de gouvernance, quelle que soit sa colonne (R3).
-- Les deux drapeaux sont ajoutés avec DEFAULT false (les tables peuvent porter des lignes sur la base jetable), puis le défaut est retiré dans cette même migration : chaque insertion nomme les
-- deux drapeaux (flow_referential.ecrire le fait). Aucune colonne de date : la date de validation unique reste flow.ref_state.mapping_validated_on (R1).
--
-- Droits : aucun droit changé (aucun GRANT ni REVOKE) ; les droits de table des deux tables, SELECT, INSERT et DELETE pour pmzilla_flow, SELECT pour pmzilla_flow_ro, aucun pour les autres
-- rôles dont le rôle des vues de flux, restent ceux de 0023 et de tests/db/matrice_droits.json (inchangé).
--
-- Remplace : rien d'écrit dans cette capacité (les rôles provisoires de la page de préparation du cycle sont réécrits par la branche de spec de ce changement ; le drapeau de gouvernance et la colonne
-- d'engagement des epics remplacent governance_statuses et commitment_column du bloc epic_convictions et la table flow.epic_status_roles des convictions, non créée). Retrait : permanent tant que
-- la page lit le référentiel pour les rôles, et tant que la conviction 2 lit Jira pour les deux drapeaux.

SET LOCAL ROLE pmzilla_owner;

ALTER TABLE flow.ref_dw_columns
    ADD COLUMN column_role text CHECK (column_role IN ('review', 'candidates')),
    ADD COLUMN is_epic_commitment boolean NOT NULL DEFAULT false;
ALTER TABLE flow.ref_dw_columns ALTER COLUMN is_epic_commitment DROP DEFAULT;
CREATE UNIQUE INDEX ref_dw_columns_one_role ON flow.ref_dw_columns (column_role) WHERE column_role IS NOT NULL;
CREATE UNIQUE INDEX ref_dw_columns_one_epic_commitment ON flow.ref_dw_columns (is_epic_commitment) WHERE is_epic_commitment;

ALTER TABLE flow.ref_dw_statuses ADD COLUMN is_governance boolean NOT NULL DEFAULT false;
ALTER TABLE flow.ref_dw_statuses ALTER COLUMN is_governance DROP DEFAULT;

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
