-- Schéma touché : mothra (état `replaced` des fiches, lien de correction, deux tables de contestation, aucune donnée).
-- Change mothra-slice-2, design D7 : une version publiée se conteste, se retire ou se corrige. Une correction est une nouvelle fiche liée par
-- `replaces` ; à sa publication l'ancienne passe à l'état `replaced`. L'état « contestée » n'est jamais stocké : il se lit d'une contestation
-- ouverte. Les deux tables sont en insertion seulement : une fermeture est une ligne à part, une seule par contestation.
-- Colonnes : identifiants pseudonymes copiés, sans clé étrangère vers users (comme les tables figées de la migration 0024) ; le texte est le
-- seul texte libre, vérifié à l'écriture, 500 caractères au plus.
-- Droits : pmzilla_mothra lit et insère les deux tables, ni mise à jour ni suppression (ADR 0006).

SET LOCAL ROLE pmzilla_owner;

ALTER TABLE mothra.sheets DROP CONSTRAINT sheets_state_check;
ALTER TABLE mothra.sheets
    ADD CONSTRAINT sheets_state_check CHECK (state IN ('draft', 'reviewed', 'published', 'replaced')),
    ADD COLUMN replaces bigint REFERENCES mothra.sheets (id);

CREATE TABLE mothra.contests (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sheet_id        bigint NOT NULL REFERENCES mothra.sheets (id),
    version         integer NOT NULL CHECK (version >= 1),
    contester       text NOT NULL,
    contester_role  text NOT NULL CHECK (contester_role IN ('agile_lead')),
    reason          text NOT NULL CHECK (reason IN ('data_error', 'method_error', 'scope_error', 'other')),
    body            text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 500),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE mothra.contest_closings (
    contest_id      bigint PRIMARY KEY REFERENCES mothra.contests (id),
    cause           text NOT NULL CHECK (cause IN ('corrected', 'withdrawn')),
    closed_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX contests_sheet ON mothra.contests (sheet_id);

RESET ROLE;

GRANT SELECT, INSERT ON mothra.contests, mothra.contest_closings TO pmzilla_mothra;
