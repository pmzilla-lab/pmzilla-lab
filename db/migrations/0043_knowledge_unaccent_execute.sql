-- Schéma touché : knowledge (le droit EXECUTE d'une seule fonction) ; aucune donnée, aucun rôle créé, aucun mot de passe.
-- R-20261122-06 (décision de l'auteur, option B) : la migration 0004 crée knowledge.immutable_unaccent(text) sans retirer EXECUTE à PUBLIC,
-- défaut de PostgreSQL. EXECUTE est retiré à PUBLIC, puis accordé aux deux rôles de knowledge : PostgreSQL contrôle ce droit pour l'utilisateur
-- courant, y compris dans l'expression de la colonne générée search_vector (insertion sous le rôle d'accès) et dans les requêtes plein texte
-- (rôle de lecture seule). Sans CASCADE, sans privilège par défaut, aucune autre fonction.

REVOKE EXECUTE ON FUNCTION knowledge.immutable_unaccent(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION knowledge.immutable_unaccent(text) TO pmzilla_knowledge, pmzilla_knowledge_ro;
