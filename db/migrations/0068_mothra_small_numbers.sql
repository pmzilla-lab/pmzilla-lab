-- Schéma touché : mothra (une table ajoutée, aucune donnée) ; rôle du cluster pmzilla_mothra (droits).
-- Masquage optionnel des petits nombres (change masking-optional, tâche 7.1, design D6) : le réglage d'une installation, une ligne au plus.
-- Aucune ligne n'est écrite ici : sans ligne, le masquage est désactivé (design D6). Jamais appliquée par une session à la base réelle.
-- Colonnes : ni équipe, ni compte, ni clé de ticket, ni nom. Droits : pmzilla_mothra lit, ajoute et modifie ; aucun autre rôle.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.small_numbers (
    enabled     boolean NOT NULL,
    threshold   integer NOT NULL CHECK (threshold BETWEEN 2 AND 20),
    changed_on  date NOT NULL
);

CREATE UNIQUE INDEX small_numbers_one_row ON mothra.small_numbers ((true));

RESET ROLE;

GRANT SELECT, INSERT, UPDATE ON mothra.small_numbers TO pmzilla_mothra;
