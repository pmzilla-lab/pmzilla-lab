// Reading of a view through the server's one route, GET /api/views/:view (design D7). Every request goes to the local server by a
// relative path; the API answers codes only, and the front translates them through its catalogues (design D6).
import { estReponseVue, schemaReponseDeVue } from "@mothra/contract/reponse";
import type { Cellule, Contrat, ReponseVue, ValeurSimple } from "@mothra/contract";
import Value from "typebox/value";

// The shared views contract, embedded at build time (column names only, no data): it gives the strict schema of each declared view, so that
// a count column holds a count cell (value at the floor or more, or masked), a statistic or share a measure cell, a plain column a plain
// value, and nothing else. The server validates the same contract at start; the loader (node:fs) is not imported here.
import contratBrut from "../../../../contrats/vues.json" with { type: "json" };
import { enTeteCle } from "./cleAcces.ts";
import { callerHeader, lireIdentifiant } from "./identifiant.ts";

// Two shapes per view: with the team names (an Agile Lead, setting on) and without them (any other answer).
const SCHEMAS_PAR_VUE = new Map((contratBrut as unknown as Contrat).views.map((v) => [v.name, [schemaReponseDeVue(v), schemaReponseDeVue(v, { sansNom: true })]]));

export type { ReponseVue };

// A cell of a row, as the contract types it: a plain value, or a structured count cell (value or masked).
export type Valeur = Cellule | ValeurSimple;

// The last three are the refusals of the sheet routes (D29): the author reviewing their own sheet, publishing an unreviewed sheet,
// changing a published version.
export const CODES_ERREUR = [
  "UNKNOWN_VIEW",
  "DATABASE_UNAVAILABLE",
  // Code of the front only (chimera#18): the fetch failed, no answer of the server arrived. The server never sends it.
  "SERVER_UNREACHABLE",
  "INTERNAL",
  "NOT_FOUND",
  "BUNDLE_MISSING",
  "SELF_REVIEW_REFUSED",
  "NOT_REVIEWED",
  "VERSION_FROZEN",
  // Completion of a draft (PATCH) and review refusals (D29, task 19.3).
  "UNKNOWN_USER",
  "NOT_AUTHOR",
  "NOT_DRAFT",
  // The draft was changed after the reviewer read it.
  "SHEET_CHANGED",
  "EFFECT_OR_CAUSE_MISSING",
  "NO_MANAGEMENT_QUESTION",
  // Refusals of the sheet and dashboard routes (task 19.7).
  "INVALID_REQUEST",
  "UNKNOWN_SHEET",
  "THRESHOLDS_NOT_SET",
  // The data date of a sheet (A-66, R-20261112-30, D29): refused at creation (422), stale draft refused at review and publication (409).
  "DATA_DATE_OUT_OF_RANGE",
  "DATA_DATE_STALE",
  // Role guard of the writing routes, #714 L4.
  "ROLE_REQUIRED",
  // The account routes, #714 L8 (task 11.1).
  "UNKNOWN_ACCOUNT",
  "ACCOUNT_EXISTS",
  "ADMIN_PROTECTED",
  "IDENTIFIER_REFUSED",
  "ROLE_REFUSED_IN_HYDRA",
  // Real data asked without the key of this start (masking-optional D5).
  "ACCESS_KEY_REQUIRED",
] as const;
export type CodeErreur = (typeof CODES_ERREUR)[number];

export function estCodeErreur(valeur: unknown): valeur is CodeErreur {
  return typeof valeur === "string" && (CODES_ERREUR as readonly string[]).includes(valeur);
}

// The code read from the BODY of an answer that arrived (chimera#18, review B4): SERVER_UNREACHABLE is born only when no answer arrived, so a body
// that claims it (a proxy, a future server) is the internal error. Any other known code is kept; an unknown one is the internal error too.
export function codeDeReponse(valeur: unknown): CodeErreur {
  return estCodeErreur(valeur) && valeur !== "SERVER_UNREACHABLE" ? valeur : "INTERNAL";
}

// The catalogue key of each API error code.
export const CLES_ERREUR: Record<CodeErreur, string> = {
  UNKNOWN_VIEW: "error.UNKNOWN_VIEW",
  DATABASE_UNAVAILABLE: "error.DATABASE_UNAVAILABLE",
  SERVER_UNREACHABLE: "error.SERVER_UNREACHABLE",
  INTERNAL: "error.INTERNAL",
  NOT_FOUND: "error.NOT_FOUND",
  BUNDLE_MISSING: "error.BUNDLE_MISSING",
  SELF_REVIEW_REFUSED: "error.SELF_REVIEW_REFUSED",
  NOT_REVIEWED: "error.NOT_REVIEWED",
  VERSION_FROZEN: "error.VERSION_FROZEN",
  UNKNOWN_USER: "error.UNKNOWN_USER",
  NOT_AUTHOR: "error.NOT_AUTHOR",
  NOT_DRAFT: "error.NOT_DRAFT",
  SHEET_CHANGED: "error.SHEET_CHANGED",
  EFFECT_OR_CAUSE_MISSING: "error.EFFECT_OR_CAUSE_MISSING",
  NO_MANAGEMENT_QUESTION: "error.NO_MANAGEMENT_QUESTION",
  INVALID_REQUEST: "error.INVALID_REQUEST",
  UNKNOWN_SHEET: "error.UNKNOWN_SHEET",
  THRESHOLDS_NOT_SET: "error.THRESHOLDS_NOT_SET",
  DATA_DATE_OUT_OF_RANGE: "error.DATA_DATE_OUT_OF_RANGE",
  DATA_DATE_STALE: "error.DATA_DATE_STALE",
  ROLE_REQUIRED: "error.ROLE_REQUIRED",
  UNKNOWN_ACCOUNT: "error.UNKNOWN_ACCOUNT",
  ACCOUNT_EXISTS: "error.ACCOUNT_EXISTS",
  ADMIN_PROTECTED: "error.ADMIN_PROTECTED",
  IDENTIFIER_REFUSED: "error.IDENTIFIER_REFUSED",
  ROLE_REFUSED_IN_HYDRA: "error.ROLE_REFUSED_IN_HYDRA",
  ACCESS_KEY_REQUIRED: "error.ACCESS_KEY_REQUIRED",
};

// An unknown code is shown as the internal error: the front never shows a code or a message it does not translate.
export function cleErreur(code: string): string {
  return estCodeErreur(code) ? CLES_ERREUR[code] : CLES_ERREUR.INTERNAL;
}

export class ErreurApi extends Error {
  code: CodeErreur;

  constructor(code: CodeErreur) {
    super(code);
    this.name = "ErreurApi";
    this.code = code;
  }
}

export type LecteurVue = (vue: string) => Promise<ReponseVue>;

async function codeDe(reponse: Response): Promise<CodeErreur> {
  try {
    const corps: unknown = await reponse.json();
    const code = typeof corps === "object" && corps !== null ? (corps as { error?: unknown }).error : undefined;
    return codeDeReponse(code);
  } catch {
    return "INTERNAL";
  }
}

export async function lireVue(vue: string, appeler: typeof fetch = fetch, caller: () => string | undefined = () => lireIdentifiant()): Promise<ReponseVue> {
  let reponse: Response;
  try {
    reponse = await appeler(`/api/views/${encodeURIComponent(vue)}`, { headers: { accept: "application/json", ...callerHeader(caller), ...enTeteCle() } });
  } catch {
    throw new ErreurApi("SERVER_UNREACHABLE");
  }
  if (!reponse.ok) throw new ErreurApi(await codeDe(reponse));
  let corps: unknown;
  try {
    corps = await reponse.json();
  } catch {
    throw new ErreurApi("INTERNAL");
  }
  // The answer is the contract's, and it is the view asked for: anything else is an internal fault, never shown as data.
  // A view declared in the contract is also checked with its own strict schema (generic union alone would accept a count cell holding 3).
  if (!estReponseVue(corps) || corps.view !== vue) throw new ErreurApi("INTERNAL");
  const schemaDeLaVue = SCHEMAS_PAR_VUE.get(vue);
  if (schemaDeLaVue !== undefined && !schemaDeLaVue.some((schema) => Value.Check(schema, corps))) throw new ErreurApi("INTERNAL");
  return corps;
}

// The TanStack Query options of a view: one key per view, no retry (an error code is an answer, not a fault to hide).
export function optionsVue(vue: string, lire: LecteurVue = lireVue) {
  return {
    queryKey: ["view", vue],
    queryFn: () => lire(vue),
    retry: false,
    refetchOnWindowFocus: false,
  };
}
