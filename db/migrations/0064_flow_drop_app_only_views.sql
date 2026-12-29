-- Schéma touché : flow (six vues et les fonctions qu'elles seules appelaient, retirées) ; aucune donnée, aucune table, aucun rôle créé ou modifié, aucun mot de passe.
-- Change masking-optional, conception D9, tâches 5.1 et 5.3 : l'application lit flow_app (migration des vues de l'application), ces vues de flow n'ont plus de lecteur.
--   v_team_flow_inout, v_epic_governance_wait, v_wip_flow_weekly, v_team_lead_time_throughput, v_team_weekly_resolved et v_t3_withheld (interne, lue par les deux précédentes).
--   flow.fuite_serie et flow.mask_count_zero : appelées par les seules vues retirées.
-- Sans CASCADE : une dépendance restante est un échec de la migration, jamais une suppression silencieuse. Les droits des vues et des fonctions retirées partent avec elles.
-- Gardé : les autres vues de flow et leur masquage, flow.mask_count, flow.d2_a1n, flow.status_stays, flow.closed_quarter_starts (lues aussi par flow_app).
--
-- Remplace : les définitions de ces vues (0002, 0026, 0030, 0031, 0049, 0058 et leurs redéfinitions jusqu'à 0062) ; aucune ancienne migration n'est modifiée.
-- Retrait : permanent.

SET LOCAL ROLE pmzilla_owner;

DROP VIEW flow.v_team_flow_inout, flow.v_epic_governance_wait, flow.v_wip_flow_weekly, flow.v_team_lead_time_throughput, flow.v_team_weekly_resolved, flow.v_t3_withheld;
DROP FUNCTION flow.fuite_serie(bigint[], boolean[]);
DROP FUNCTION flow.mask_count_zero(bigint);

RESET ROLE;     -- l'exécuteur écrit ensuite dans public.schema_migrations avec son propre rôle
