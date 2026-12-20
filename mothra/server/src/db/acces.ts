// What the server needs from the database: the rows of one view of the contract, nothing else. The service layer never sees a driver.
import { refuserSiFermee } from "@mothra/contract";
import type { ContexteRefus, Vue } from "@mothra/contract";

export type LigneBase = Record<string, unknown>;

export interface AccesVues {
  // Reads the rows of a view. The name comes from the contract (a view of the closed list), except one: the service also reads
  // `v_team_weekly_resolved`, a constant of service.ts that is never served, for the relation T3 (masking-sums D17).
  lireVue(vue: Vue): Promise<LigneBase[]>;
}

// Second lock of the refusal of the closed views (design V2, task 15.4a): the access created at the start is wrapped so that a `lireVue` of a
// closed view on real data throws the same refusal and sends no query, also for a path that would read a view without the service. The
// decision is the pure function of the contract package; a missing context closes every view (fail closed). Kept in this module, which
// the single masked read already lists for `lireVue`, so that no new exception is needed.
// Replaces: nothing. Removal: with the entries of the list (V1); the wrapper falls when the list is empty.
export function envelopperAcces(acces: AccesVues & { fermer?: () => Promise<void> }, refus: ContexteRefus | undefined): AccesVues & { fermer?: () => Promise<void> } {
  const enveloppe: AccesVues & { fermer?: () => Promise<void> } = {
    async lireVue(vue: Vue): Promise<LigneBase[]> {
      refuserSiFermee(refus, vue);
      return acces.lireVue(vue);
    },
  };
  if (typeof acces.fermer === "function") {
    enveloppe.fermer = () => (acces.fermer as () => Promise<void>)();
  }
  return enveloppe;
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
