-- Schéma touché : mothra (une table ajoutée, aucune donnée) ; rôle du cluster pmzilla_mothra (droits).
-- Numéro durable d'une équipe (change mothra-bigroom-team-labels, R-1114, design D1) : tiré au hasard à la première lecture qui en a besoin, puis gardé. Aucune
-- ligne n'est écrite ici. Jamais appliquée par une session à la base réelle.
-- Colonnes : l'identifiant opaque d'une équipe et son numéro ; ni nom, ni date. Droits : pmzilla_mothra lit et ajoute ; ni UPDATE, ni DELETE, ni TRUNCATE.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.team_numbers (
    team_id  text PRIMARY KEY CHECK (team_id ~ '^[a-z0-9_-]{1,59}$'),
    number   integer NOT NULL UNIQUE CHECK (number >= 1)
);

RESET ROLE;

GRANT SELECT, INSERT ON mothra.team_numbers TO pmzilla_mothra;
