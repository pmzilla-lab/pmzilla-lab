// The shape of the views contract (mothra-slices D2), published as contrats/schemas/vues.schema.json.
// It holds no threshold: the number under which the application masks is a setting of the installation (masking-optional D6).
import Type from "typebox";
import type { Static } from "typebox";

const IDENTIFIANT = "^[a-z][a-z0-9_]*$";
const GENRE_DE_ROLE = "^(flow|quality)$";
// The schema a view is read from: `flow_app` holds the unmasked views of the application (masking-optional D1), read by its flow role.
const SCHEMA_DE_VUE = "^(flow|flow_app|quality)$";

const SchemaVue = Type.Object(
  {
    name: Type.String({ pattern: IDENTIFIANT }),
    schema: Type.String({ pattern: SCHEMA_DE_VUE }),
    roleKind: Type.String({ pattern: GENRE_DE_ROLE }),
    // Empty only for a view that serves statistics alone (a P85 with no count, design D11 of mothra-conviction-wip-age): the loader refuses a view with neither.
    countColumns: Type.Array(Type.String({ pattern: IDENTIFIANT })),
    plainColumns: Type.Array(Type.String({ pattern: IDENTIFIANT })),
    // Statistics and shares of a view (a median, a P85, a percentage): numbers masked with their count, served as a cell (R-20261030-49).
    maskableColumns: Type.Optional(Type.Array(Type.String({ pattern: IDENTIFIANT }))),
  },
  { additionalProperties: false },
);

export const SchemaVues = Type.Object(
  {
    views: Type.Array(SchemaVue, { minItems: 1 }),
  },
  { additionalProperties: false },
);

export type Vue = Static<typeof SchemaVue>;
export type Contrat = Static<typeof SchemaVues>;
