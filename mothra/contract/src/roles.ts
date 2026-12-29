// Replaces: nothing (new). Removal condition: permanent, the roles and the action table are the closed lists of the local accounts (L1, L3).
// The five roles, the action table and the pure guard function (#714, task 4.1). Browser-safe subpath `@mothra/contract/roles`: data and
// pure functions only, no schema, no import. The server's guard and the front call `roleAutorise`; the database checks the same five codes.

// The closed list of the roles (L1). A user holds zero or more of them; zero is a valid, suspended account.
export const ROLES = Object.freeze(["agile_lead", "management", "author", "reviewer", "admin"] as const);
export type Role = (typeof ROLES)[number];

// The roles the administrator can grant: `admin` is never granted through the account routes (a single holder, L5).
export const ROLES_ATTRIBUABLES = Object.freeze(["agile_lead", "management", "author", "reviewer"] as const);
export type RoleAttribuable = (typeof ROLES_ATTRIBUABLES)[number];

// The action codes of L1, one per guarded route.
export const ACTIONS = Object.freeze([
  "create_sheet",
  "complete_draft",
  "review_sheet",
  "publish_sheet",
  "set_threshold",
  "manage_accounts",
  "read_self",
  // The big room planning (mothra-bigroom-release-calendar, BR5, BR36): the organiser's actions, granted to the account role `agile_lead` only.
  "manage_big_room_calendar",
  "read_big_room_release",
  // The documents of the event of a release (mothra-bigroom-event-documents, BR32): the same organiser, one more element of the closed list.
  "export_big_room_documents",
  // The reach of the work by release (mothra-reach-by-release, D2, D3): declaring and reading it, the account role `agile_lead` only.
  "declare_reach",
  "read_reach",
  // The contest of a published version (mothra-slice-2, design D7); its correction is `create_sheet`.
  "contest_sheet",
] as const);
export type Action = (typeof ACTIONS)[number];

// The role each action requires (L1). `any_known_user` means no role: any known user, with or without roles.
// `agile_lead` grants the actions of the big room planning (BR5), `management` none; `admin` grants `manage_accounts` only.
export const DROIT_REQUIS: Readonly<Record<Action, Role | "any_known_user">> = Object.freeze({
  create_sheet: "author",
  complete_draft: "author",
  review_sheet: "reviewer",
  publish_sheet: "author",
  set_threshold: "author",
  manage_accounts: "admin",
  read_self: "any_known_user",
  manage_big_room_calendar: "agile_lead",
  read_big_room_release: "agile_lead",
  export_big_room_documents: "agile_lead",
  declare_reach: "agile_lead",
  read_reach: "agile_lead",
  contest_sheet: "agile_lead",
});

// The codes of the account routes and of the guard (summary of the codes). Strings equal to their key.
export const CODES_COMPTES = Object.freeze({
  ROLE_REQUIRED: "ROLE_REQUIRED",
  UNKNOWN_ACCOUNT: "UNKNOWN_ACCOUNT",
  ACCOUNT_EXISTS: "ACCOUNT_EXISTS",
  ADMIN_PROTECTED: "ADMIN_PROTECTED",
  IDENTIFIER_REFUSED: "IDENTIFIER_REFUSED",
  ROLE_REFUSED_IN_HYDRA: "ROLE_REFUSED_IN_HYDRA",
} as const);

// The action of the organisation page of the big room planning (mothra-bigroom-release-calendar, need 1b, BR45, BR48): the designated administrator only,
// like `manage_accounts`. Kept out of the table of the actions above, whose lists the tests of the earlier needs pin.
export const ACTION_ORGANISATION = "manage_organisation" as const;
export type ActionOrganisation = typeof ACTION_ORGANISATION;

// The action of the "Small numbers" page (masking-optional D6): the designated administrator only, like the organisation page.
export const ACTION_PETITS_NOMBRES = "manage_small_numbers" as const;
export type ActionPetitsNombres = typeof ACTION_PETITS_NOMBRES;

// Whether the roles of a known user allow the action (L3). `manage_accounts` also needs the caller to be the designated administrator
// (`estAdministrateur`, L5): holding `admin` is not enough on its own. An unknown role or action allows nothing.
export function roleAutorise(roles: readonly string[], action: Action | ActionOrganisation | ActionPetitsNombres, estAdministrateur: boolean): boolean {
  if (action === ACTION_ORGANISATION || action === ACTION_PETITS_NOMBRES) return estAdministrateur && roles.includes("admin");
  if (!Object.hasOwn(DROIT_REQUIS, action)) return false;
  const requis = DROIT_REQUIS[action];
  if (requis === "any_known_user") return true;
  if (action === "manage_accounts" && !estAdministrateur) return false;
  return roles.includes(requis);
}
