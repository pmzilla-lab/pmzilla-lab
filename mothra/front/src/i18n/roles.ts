// Replaces: nothing (new). Removal condition: permanent while the catalogues carry the labels of the five roles (#714, L11).
// The catalogue key of each role of the contract. The type is imported as a type only: the closed list of runtime contract imports of the
// front stays as it is, and the typecheck keeps this table exhaustive.
import type { Role } from "@mothra/contract/roles";

export const CLES_ROLES: Record<Role, string> = {
  agile_lead: "role.agile_lead",
  management: "role.management",
  author: "role.author",
  reviewer: "role.reviewer",
  admin: "role.admin",
};
