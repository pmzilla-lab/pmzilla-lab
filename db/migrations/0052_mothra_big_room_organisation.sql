-- Schéma touché : mothra (six tables créées, aucune donnée) ; rôle du cluster pmzilla_mothra (droits).
-- Besoin 1b du big room planning (mothra-bigroom-release-calendar, tâche 3.14 ; design BR45, BR46, BR50 de mothra-bigroom-preparation ; ADR 0011) : les produits,
-- leurs value streams, le rattachement d'une équipe vue dans l'import à un value stream, et, avec une release, son nom d'affichage (daté), ses value streams et
-- ses équipes gardés à la création. Les trois noms libres (produit, value stream, release) sont des valeurs réelles gardées dans le schéma mothra seulement.
--
-- Contenu :
--   mothra.products                      un produit : nom (60 caractères au plus), retiré ou non ; état courant, sans historique.
--   mothra.value_streams                 un value stream d'un produit : nom (60 caractères au plus), retiré ou non ; état courant, sans historique.
--   mothra.team_attachments              le rattachement d'une équipe (identifiant opaque) à un value stream : une ligne par équipe, donc un value stream
--                                        au plus ; rattacher de nouveau déplace la ligne ; état courant, sans historique.
--   mothra.big_room_release_names        le nom d'affichage d'une release (40 caractères au plus) : une ligne datée par enregistrement, la plus récente fait
--                                        foi ; insertion seulement. Une release du besoin 1a n'en a aucune : elle est à compléter (D1b-3).
--   mothra.big_room_release_value_streams   les value streams couverts par une release, gardés à sa création (ou à sa complétion) ; insertion seulement ;
--                                        le produit de la release est celui de ces value streams.
--   mothra.big_room_release_teams        les équipes de la release, déduites à ce moment de ses value streams dans le périmètre ; insertion seulement :
--                                        un rattachement fait plus tard ne les change pas.
--
-- Colonnes : ni clé de ticket, ni titre, ni description, ni nom de personne. Les lignes d'une release ne gardent que le rôle de compte de l'écrivain
-- (agile_lead), jamais l'identifiant du compte (R-20261116-52).
--
-- Droits : pmzilla_mothra reçoit SELECT, INSERT et UPDATE sur les trois tables d'état courant (jamais DELETE ni TRUNCATE) et SELECT et INSERT sur les trois
-- tables d'une release (jamais UPDATE, DELETE ni TRUNCATE). Aucun autre rôle ne reçoit de droit. Aucun rôle, aucun mot de passe, aucune connexion.
-- Les releases du besoin 1a gardent leurs lignes telles quelles : aucune donnée n'est écrite ni changée ici.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.products (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
    retired     boolean NOT NULL DEFAULT false
);

-- Un produit actif par nom (un produit retiré ne garde pas le sien).
CREATE UNIQUE INDEX products_nom_actif ON mothra.products (name) WHERE NOT retired;

CREATE TABLE mothra.value_streams (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id  bigint NOT NULL REFERENCES mothra.products (id),
    name        text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
    retired     boolean NOT NULL DEFAULT false
);

-- Un value stream actif par nom dans un même produit.
CREATE UNIQUE INDEX value_streams_nom_actif ON mothra.value_streams (product_id, name) WHERE NOT retired;

CREATE TABLE mothra.team_attachments (
    team_id          text PRIMARY KEY CHECK (team_id ~ '^[a-z0-9_-]{1,59}$'),
    value_stream_id  bigint NOT NULL REFERENCES mothra.value_streams (id)
);

CREATE TABLE mothra.big_room_release_names (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id   bigint NOT NULL REFERENCES mothra.big_room_releases (id),
    name         text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 40),
    recorded_by  text NOT NULL CHECK (recorded_by IN ('agile_lead')),
    recorded_at  timestamptz NOT NULL DEFAULT date_trunc('second', now())
);

CREATE INDEX big_room_release_names_release ON mothra.big_room_release_names (release_id, id);

CREATE TABLE mothra.big_room_release_value_streams (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id       bigint NOT NULL REFERENCES mothra.big_room_releases (id),
    value_stream_id  bigint NOT NULL REFERENCES mothra.value_streams (id),
    recorded_at      timestamptz NOT NULL DEFAULT date_trunc('second', now()),
    UNIQUE (release_id, value_stream_id)
);

CREATE TABLE mothra.big_room_release_teams (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id   bigint NOT NULL REFERENCES mothra.big_room_releases (id),
    team_id      text NOT NULL CHECK (team_id ~ '^[a-z0-9_-]{1,59}$'),
    recorded_at  timestamptz NOT NULL DEFAULT date_trunc('second', now()),
    UNIQUE (release_id, team_id)
);

RESET ROLE;

GRANT SELECT, INSERT, UPDATE ON mothra.products, mothra.value_streams, mothra.team_attachments TO pmzilla_mothra;
GRANT SELECT, INSERT ON mothra.big_room_release_names, mothra.big_room_release_value_streams, mothra.big_room_release_teams TO pmzilla_mothra;
