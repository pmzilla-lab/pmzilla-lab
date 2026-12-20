// Replaces: nothing (new). Removal condition: permanent while Mothra has local accounts (design L8, #714, task 9.1); falls with single sign-on.
// The schemas of the account routes and the shape judge of an identifier, in the contract so that the server and the front read one definition.
// The five roles and the codes are in `roles.ts` (a browser-safe sub-path); the bodies and answers of `POST/GET /api/accounts`,
// `PUT /api/accounts/:id/roles`, `DELETE /api/accounts/:id` and `GET /api/me` are here. Codes only: an account is `{ id, roles, admin }` and nothing else.
import Type from "typebox";

import { ROLES, ROLES_ATTRIBUABLES } from "./roles.ts";

// The identifier pattern of `mothra.users.id` (migration 0024): lower case, digits, hyphen and underscore, 1 to 64 characters, not starting with
// a hyphen or an underscore. The source text without anchors, so that a schema and a test anchor it as they need.
export const MOTIF_IDENTIFIANT_COMPTE = "[a-z0-9][a-z0-9_-]{0,63}";

const SchemaIdentifiant = Type.String({ pattern: `^${MOTIF_IDENTIFIANT_COMPTE}$` });

const unRoleParmi = (roles: readonly string[]) => Type.Union(roles.map((role) => Type.Literal(role)));

// The roles of a body: the grantable ones only (`admin` is outside the model of a route: 400), each at most once. `management` passes the
// schema: it is refused by the condition of Hydra, after the guard, not by the model (L8, L13).
const SchemaRolesAttribuables = Type.Array(unRoleParmi(ROLES_ATTRIBUABLES), { uniqueItems: true, maxItems: ROLES_ATTRIBUABLES.length });

export const SchemaCreationCompte = Type.Object({ id: SchemaIdentifiant, roles: SchemaRolesAttribuables }, { additionalProperties: false });
export const SchemaChangementRoles = Type.Object({ roles: SchemaRolesAttribuables }, { additionalProperties: false });

// An account as the routes answer it: the roles held (`admin` included when held) and whether it holds the stored `admin`.
export const SchemaCompte = Type.Object(
  { id: SchemaIdentifiant, roles: Type.Array(unRoleParmi(ROLES), { uniqueItems: true, maxItems: ROLES.length }), admin: Type.Boolean() },
  { additionalProperties: false },
);
export const SchemaListeComptes = Type.Object({ accounts: Type.Array(SchemaCompte) }, { additionalProperties: false });
export const SchemaCompteSupprime = Type.Object({ deleted: Type.Literal(true) }, { additionalProperties: false });

const MOT = "A-Za-z0-9_";
// The shape of a ticket key, read on an identifier in lower case as well (as `FORME_CLE` of `tools/mothra_accounts.py`): a word that starts with a
// letter, a hyphen, digits. Found anywhere in the identifier, a word glued to a letter before it excepted.
const FORME_CLE = new RegExp(`(?<![${MOT}])[A-Za-z][A-Za-z0-9_]*-[0-9]+`);
// The shape of an e-mail address (as `FORME_COURRIEL` of the tool): a local part, `@`, a domain.
const FORME_COURRIEL = /[^\s@]+@[^\s@]+/;

// Whether an identifier has the shape of an e-mail address or of a ticket key: refused by the identifier judge of L8, the same shapes as the
// bootstrap tool. The names judged by the single source are a separate check (`ligneCorrespond` over the judged names); an identifier outside the
// pattern of `mothra.users` is refused by the request schema, before this judge.
export function identifiantRefuseParLaForme(identifiant: string): boolean {
  return FORME_COURRIEL.test(identifiant) || FORME_CLE.test(identifiant);
}
