// The one rule of the team names (change mothra-team-names-agile-lead, R-912): a name is served when the setting is on and the caller holds the
// account role `agile_lead`. Decided at each request. Setting off, or no storage of the roles: no name, and the roles are not read.
// Replaces: the setting alone on the two dashboards and the views route. Removal: with single sign-on, which proves the identifier declared here.
import type { FastifyRequest } from "fastify";

import type { DepotUtilisateurs } from "../fiches/depot.ts";
import { utilisateurDe } from "./fiches.ts";

export type RolesSource = Pick<DepotUtilisateurs, "rolesDe">;

// Throws what `rolesDe` throws: roles that cannot be read never give a name.
export async function mayServeTeamNames(request: FastifyRequest, settingOn: boolean, roles: RolesSource | undefined): Promise<boolean> {
  if (!settingOn || roles === undefined) return false;
  const caller = utilisateurDe(request);
  return caller !== null && (await roles.rolesDe(caller)).includes("agile_lead");
}
