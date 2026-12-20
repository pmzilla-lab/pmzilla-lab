// The shape of the list of the closed views (design V1 of the refusal of the closed views, task 15.4a), published as
// contrats/schemas/vues-refusees.schema.json. The same file, contrats/vues-refusees.json, is read by the reader of the views and by the server.
// Replaces: nothing (the list lived as literal constants of tools/flow_views.py). Removal: with the file, when both lists are empty (V1).
import Type from "typebox";
import type { Static } from "typebox";

const IDENTIFIANT = "^[a-z][a-z0-9_]*$";
const GENRE_DE_ROLE = "^(flow|quality)$";
const CAUSE = "^(d2|t3|t13)$";

const SchemaEntreeRefusee = Type.Object(
  {
    view: Type.String({ pattern: IDENTIFIANT }),
    cause: Type.String({ pattern: CAUSE }),
    decisions: Type.Array(Type.String()),
    signature: Type.Array(Type.String({ pattern: IDENTIFIANT }), { minItems: 1 }),
    signatureExclusions: Type.Optional(Type.Array(Type.String({ pattern: IDENTIFIANT }))),
  },
  { additionalProperties: false },
);

const SchemaEntreeDeGarde = Type.Object(
  {
    view: Type.String({ pattern: IDENTIFIANT }),
    schema: Type.String({ pattern: GENRE_DE_ROLE }),
  },
  { additionalProperties: false },
);

export const SchemaVuesRefusees = Type.Object(
  {
    version: Type.Integer({ minimum: 1, maximum: 1 }),
    refused: Type.Array(SchemaEntreeRefusee),
    migrationGuard: Type.Array(SchemaEntreeDeGarde),
  },
  { additionalProperties: false },
);

export type ListeVuesRefusees = Static<typeof SchemaVuesRefusees>;
