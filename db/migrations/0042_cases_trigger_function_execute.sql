-- Schéma touché : cases (les droits d'une seule fonction trigger), plus les extensions pg_ivm et postgis_topology supprimées avec leurs objets
-- (schéma pgivm, tables de topology), puis le schéma topology ; aucune donnée du projet, aucun rôle, aucun mot de passe.
-- R-20261120-02 (décision de l'auteur après la revue de la branche feat/jeu-payant-base-jetable, B1) : la migration 0006 crée
-- cases.forbid_success_criterion_update() sans retirer EXECUTE à PUBLIC, défaut de PostgreSQL. Le périmètre du rôle de lecture seule de knowledge
-- (design A10 du change posture-evals-session-pass, resté strict : aucun droit sur une fonction hors extension, PUBLIC compris) le signalait.
-- Cette migration retire ce droit ; les deux déclencheurs de cases, qui appellent la fonction, ne dépendent pas du droit EXECUTE de PUBLIC.
--
-- R-20261120-07 (décision de l'auteur) : le rôle de lecture seule de knowledge reçoit USAGE sur le schéma et SELECT sur des relations de pgivm
-- (pg_ivm) et de topology (PostGIS), héritage de PUBLIC. Ces deux extensions sont préinstallées par l'image ParadeDB et inutilisées par le dépôt :
-- elles sont supprimées, sans CASCADE (un objet qui en dépend fait échouer la migration au lieu d'être supprimé). Schémas touchés : pgivm, topology.

REVOKE EXECUTE ON FUNCTION cases.forbid_success_criterion_update() FROM PUBLIC;

DROP EXTENSION IF EXISTS pg_ivm;
DROP EXTENSION IF EXISTS postgis_topology;

-- R-20261120-08 (décision de l'auteur) : dans la base jetable, le schéma topology survit au DROP EXTENSION (vide, USAGE pour PUBLIC). Il est supprimé
-- sans CASCADE : un schéma non vide fait échouer la migration, et la question revient à l'auteur.
DROP SCHEMA IF EXISTS topology;
