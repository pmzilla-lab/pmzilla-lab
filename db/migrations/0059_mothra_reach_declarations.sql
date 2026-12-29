-- Schéma touché : mothra (une table ajoutée, aucune donnée) ; rôle du cluster pmzilla_mothra (droits).
-- Portée du travail par release (change mothra-reach-by-release, tâche 4.1, design D2) : le nombre d'epics d'une release à chaque niveau, déclaré à la main.
-- Le numéro 0058 est porté par un autre besoin, pas encore sur main : `db.lister_migrations` refuse un trou, le dossier ne se lit qu'une fois 0058 fusionnée.
-- Écrite dans la branche, jamais appliquée par une session ; jouée sur une base jetable seulement (H-13).
--
-- Contenu : mothra.reach_declarations, une ligne par déclaration (release, trois comptes, date), insertion seulement : la plus récente d'une release fait foi.
-- Colonnes : ni équipe, ni compte, ni epic, ni clé de ticket, ni nom. Les lignes suivent la vie de leur release.
-- Droits : pmzilla_mothra reçoit SELECT et INSERT, rien d'autre. Aucun autre rôle ne reçoit de droit. Aucun rôle, aucun mot de passe, aucune connexion ici.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.reach_declarations (
    release_id   bigint NOT NULL REFERENCES mothra.big_room_releases (id),
    solution     integer NOT NULL CHECK (solution >= 0),
    need         integer NOT NULL CHECK (need >= 0),
    outcome      integer NOT NULL CHECK (outcome >= 0),
    declared_at  timestamptz NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT reach_declarations_not_empty CHECK (solution + need + outcome >= 1)
);

CREATE INDEX reach_declarations_release ON mothra.reach_declarations (release_id, declared_at);

RESET ROLE;

GRANT SELECT, INSERT ON mothra.reach_declarations TO pmzilla_mothra;
