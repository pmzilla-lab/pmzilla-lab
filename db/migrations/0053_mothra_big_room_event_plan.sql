-- Schéma touché : mothra (deux tables ajoutées, aucune donnée) ; rôle du cluster pmzilla_mothra (droits).
-- Besoin du plan d'événement du big room planning (mothra-bigroom-event-plan, tâche 4.4 ; design BR25, BR27 de mothra-bigroom-preparation) : la date
-- d'événement d'une release, datée, et le modèle de big room copié dans une release. Le numéro 0052 est porté par le besoin 1b, pas encore sur main.
--
-- Contenu :
--   mothra.big_room_event_dates     historique daté de la date d'événement d'une release : une ligne par enregistrement, la plus récente fait foi ;
--                                   insertion seulement, jamais réécrite.
--   mothra.big_room_release_models  le modèle de big room en vigueur, copié dans une release : une ligne au plus par release, posée une fois (à la
--                                   création de la release, ou à la première écriture de sa date d'événement quand elle a été créée sans modèle),
--                                   insertion seulement, jamais réécrite : une modification ultérieure du fichier de modèle ne touche aucune release.
--
-- Colonnes : ni clé de ticket, ni titre, ni description, ni nom de personne, ni adresse. La copie du modèle est un document JSON validé avant d'être
-- posé (schéma fermé : aucune personne, aucune adresse, aucun texte libre, BR25). Les lignes ne gardent que le rôle de compte de l'écrivain
-- (agile_lead), jamais l'identifiant du compte (règle de l'historique des seuils, R-20261116-52).
-- Aucune donnée de la couche des flux n'est lue ni écrite : la tranche ne lit aucune donnée de flux.
--
-- Droits : pmzilla_mothra reçoit SELECT et INSERT sur les deux tables, rien d'autre. Aucun autre rôle ne reçoit de droit. Aucun rôle, aucun mot de passe,
-- aucune connexion dans cette migration.

SET LOCAL ROLE pmzilla_owner;

CREATE TABLE mothra.big_room_event_dates (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id      bigint NOT NULL REFERENCES mothra.big_room_releases (id),
    event_on        date NOT NULL,
    recorded_by     text NOT NULL CHECK (recorded_by IN ('agile_lead')),
    recorded_at     timestamptz NOT NULL DEFAULT date_trunc('second', now())
);

CREATE INDEX big_room_event_dates_release ON mothra.big_room_event_dates (release_id, id);

CREATE TABLE mothra.big_room_release_models (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_id      bigint NOT NULL UNIQUE REFERENCES mothra.big_room_releases (id),
    model           jsonb NOT NULL,
    recorded_by     text NOT NULL CHECK (recorded_by IN ('agile_lead')),
    recorded_at     timestamptz NOT NULL DEFAULT date_trunc('second', now())
);

RESET ROLE;

GRANT SELECT, INSERT ON mothra.big_room_event_dates, mothra.big_room_release_models TO pmzilla_mothra;
