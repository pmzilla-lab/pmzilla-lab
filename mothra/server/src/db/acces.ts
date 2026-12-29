// What the server needs from the database: the rows of one view of the contract, nothing else. The service layer never sees a driver.
import type { Vue } from "@mothra/contract";

export type LigneBase = Record<string, unknown>;

export interface AccesVues {
  // Reads the rows of a view. The name comes from the contract (a view of the closed list).
  lireVue(vue: Vue): Promise<LigneBase[]>;
}

// Any failure of the database (refused connection, timeout, privilege): no detail is kept, the answer is DATABASE_UNAVAILABLE.
export class BaseIndisponible extends Error {
  // The code of the fault (five characters, the SQLSTATE), kept for the log of a refused write of the big room planning (BR50): never a text.
  readonly codeBase?: string;
  constructor(codeBase?: string) {
    super("database unavailable");
    this.name = "BaseIndisponible";
    if (codeBase !== undefined && /^[0-9A-Z]{5}$/.test(codeBase)) this.codeBase = codeBase;
  }
}
