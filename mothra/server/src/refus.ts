// Start refusals of the server (mothra-slices D7 and D17): one code, one exit status, one console phrase.
// The phrase holds the code and, for a configuration refusal, the variable's name: never a value, never a path, never a file's content.
export type CodeContrat = "CONTRACT_MISSING" | "CONTRACT_INVALID";
export type CodeEnvironnement = "NOT_LOOPBACK" | "SESSION_WITHOUT_THROWAWAY_DB" | "DATASET_MISMATCH" | "ADMIN_UNKNOWN" | "ACCESS_KEY_NO_TERMINAL";
// The two codes of the names producer (design L14, R-20261115-89 (3), task 9.4): the interpreter cannot be used or the run fails before the child
// starts, or the producer itself failed. Both are configuration refusals and never name a path, a name or the child's output.
export type CodeConfiguration = "SECRET_MISSING" | "SETTING_MISSING" | "SETTING_INVALID" | "NAMES_INTERPRETER_MISSING" | "NAMES_SOURCE_UNAVAILABLE";
export type CodeRefus = CodeContrat | CodeEnvironnement | CodeConfiguration;

export const SORTIE_USAGE = 2;
export const SORTIE_CONTRAT = 3;
export const SORTIE_ENVIRONNEMENT = 4;
export const SORTIE_CONFIGURATION = 5;
// The database does not answer at start (chimera#18): its own exit code, the smallest free one above the families above.
export const SORTIE_BASE_INDISPONIBLE = 6;

// Start-only message, not a refusal code of the API: kept out of CodeRefus, which is the closed list of the contract, configuration and environment refusals.
export type CodeDemarrageBase = "DATABASE_UNAVAILABLE";

// The one table of the start refusals: each phrase maps to one exit code only (author's decision of 2026-10-28, design D17; the uniqueness
// test is test/refus.test.ts). DATASET_MISMATCH is an environment check (4); SETTING_MISSING and SETTING_INVALID, the dataset setting
// included, are configuration refusals (5).
export const CODES_DE_SORTIE: Record<CodeRefus | CodeDemarrageBase, number> = {
  CONTRACT_MISSING: SORTIE_CONTRAT,
  CONTRACT_INVALID: SORTIE_CONTRAT,
  NOT_LOOPBACK: SORTIE_ENVIRONNEMENT,
  SESSION_WITHOUT_THROWAWAY_DB: SORTIE_ENVIRONNEMENT,
  DATASET_MISMATCH: SORTIE_ENVIRONNEMENT,
  // The administrator setting names no user that holds `admin` (design L5): checked at start, after DATASET_MISMATCH; it names neither the
  // identifier nor the database.
  ADMIN_UNKNOWN: SORTIE_ENVIRONNEMENT,
  // On real data the address holding the access key can only be written to the terminal (masking-optional D5).
  ACCESS_KEY_NO_TERMINAL: SORTIE_ENVIRONNEMENT,
  SECRET_MISSING: SORTIE_CONFIGURATION,
  SETTING_MISSING: SORTIE_CONFIGURATION,
  SETTING_INVALID: SORTIE_CONFIGURATION,
  NAMES_INTERPRETER_MISSING: SORTIE_CONFIGURATION,
  NAMES_SOURCE_UNAVAILABLE: SORTIE_CONFIGURATION,
  DATABASE_UNAVAILABLE: SORTIE_BASE_INDISPONIBLE,
};

export function codeDeSortie(code: CodeRefus | CodeDemarrageBase): number {
  return CODES_DE_SORTIE[code];
}

export class RefusDemarrage extends Error {
  code: CodeRefus | CodeDemarrageBase;
  variable: string | undefined;

  constructor(code: CodeRefus | CodeDemarrageBase, variable?: string) {
    super(variable === undefined ? `mothra: refused (${code})` : `mothra: refused (${code}) ${variable}`);
    this.name = "RefusDemarrage";
    this.code = code;
    this.variable = variable;
  }

  get sortie(): number {
    return codeDeSortie(this.code);
  }

  // The console phrase: the message itself.
  get phrase(): string {
    return this.message;
  }
}
