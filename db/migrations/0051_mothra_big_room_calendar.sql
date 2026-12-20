-- Schéma touché : mothra (quatre tables créées, aucune donnée) ; rôle du cluster pmzilla_mothra (droits).
-- Besoin 1a du big room planning (mothra-bigroom-release-calendar, tâche 3.2 ; design BR2, BR4, BR48 de mothra-bigroom-preparation) : le calendrier
-- d'une release et de ses itérations, l'historique daté de leurs dates, et la table des réglages de l'organisation (échelle de tailles, seuil de
-- charge) que la release copie à sa création.
--
-- Contenu :
--   mothra.big_room_releases           une release ; porte la copie des réglages en vigueur à sa création (colonnes size_s, size_m, size_l,
--                                      load_threshold) ; insertion seulement, jamais réécrite : une modification ultérieure des réglages ne touche
--                                      aucune release déjà créée.
--   mothra.big_room_release_dates      historique daté des dates d'une release (début, fin) : une ligne par enregistrement, la plus récente
--                                      fait foi ; insertion seulement.
--   mothra.big_room_iteration_dates    les itérations d'un enregistrement de dates (numéro d'ordre, début, fin) ; insertion seulement. Le nombre d'itérations
--                                      se déduit des lignes, il n'est jamais saisi ni stocké.
--   mothra.organisation_settings       réglages de l'organisation : valeurs courantes seulement, aucun historique, une ligne au plus, vide à la
--                                      création (les défauts neutres s'appliquent tant qu'aucune valeur n'est posée). Lecture seule pour le rôle de
--                                      stockage du module : son écrivain est le changement d'administration ultérieur (BR48), qui lui accordera ses droits.
--
-- Colonnes : ni clé de ticket, ni titre, ni description, ni nom de personne. Les lignes ne gardent que le rôle de compte de
-- l'écrivain (agile_lead), jamais l'identifiant du compte (règle de l'historique des seuils, R-20261116-52).
-- Le référentiel des cycles (schéma flow) n'est ni lu ni écrit : les deux calendriers coexistent (BR2).
--
-- Droits : pmzilla_mothra reçoit SELECT et INSERT sur les trois tables du module, jamais UPDATE, DELETE ni TRUNCATE, et SELECT seul sur
-- mothra.organisation_settings. Aucun autre rôle ne reçoit de droit. Aucun rôle, aucun mot de passe, aucune connexion dans cette migration.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.organisation_settings (
    size_s_value            numeric CHECK (size_s_value > 0),
    size_m_value            numeric CHECK (size_m_value > 0),
    size_l_value            numeric CHECK (size_l_value > 0),
    default_load_threshold  numeric CHECK (default_load_threshold > 0)
);

-- Une ligne au plus : l'expression constante rend l'unicité de la table entière.
CREATE UNIQUE INDEX organisation_settings_une_ligne ON mothra.organisation_settings ((true));

CREATE TABLE mothra.big_room_releases (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    size_s          numeric NOT NULL CHECK (size_s > 0),
    size_m          numeric NOT NULL CHECK (size_m > 0),
    size_l          numeric NOT NULL CHECK (size_l > 0),
    load_threshold  numeric NOT NULL CHECK (load_threshold > 0),
    created_by      text NOT NULL CHECK (created_by IN ('agile_lead')),
    created_at      timestamptz NOT NULL DEFAULT date_trunc('second', now())
);

CREATE TABLE mothra.big_room_release_dates (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id      bigint NOT NULL REFERENCES mothra.big_room_releases (id),
    starts_on       date NOT NULL,
    ends_on         date NOT NULL,
    recorded_by     text NOT NULL CHECK (recorded_by IN ('agile_lead')),
    recorded_at     timestamptz NOT NULL DEFAULT date_trunc('second', now()),
    CHECK (ends_on >= starts_on)
);

CREATE INDEX big_room_release_dates_release ON mothra.big_room_release_dates (release_id, id);

CREATE TABLE mothra.big_room_iteration_dates (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_dates_id  bigint NOT NULL REFERENCES mothra.big_room_release_dates (id),
    iteration_no      integer NOT NULL CHECK (iteration_no >= 1),
    starts_on         date NOT NULL,
    ends_on           date NOT NULL,
    UNIQUE (release_dates_id, iteration_no),
    CHECK (ends_on >= starts_on)
);

RESET ROLE;

GRANT SELECT, INSERT ON mothra.big_room_releases, mothra.big_room_release_dates, mothra.big_room_iteration_dates TO pmzilla_mothra;
GRANT SELECT ON mothra.organisation_settings TO pmzilla_mothra;
