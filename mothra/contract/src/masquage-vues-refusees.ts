// The decision "is this view closed?" of the refusal of the closed views (design V2, task 15.4a; R-20261123-26, R-20261123-29 G1 and G2).
// One pure function over the loaded list, a view of the contract and the dataset; the service, the wrapped access and the body builder call it,
// no route and no component decides. The name of the file holds `masquage` so that the guard of the automatic pass covers it (R-20261123-20 B4).
// Rule: a view is closed by its name (`refused`); else by its columns (plain, maskable and count) holding every column of the signature of a
// refused entry and none of its exclusions, the same rule as `vue_refusee` of the reader; else by its name in `migrationGuard` (V3).
// Real data only (G1): a dataset value other than `synthetic` is read as real. Without the list every view is closed, whatever the dataset.
// Replaces: nothing (Mothra had no refusal of these views). Removal: with the entries of the list (V1); the function falls when the list is empty.
import type { ListeVuesRefusees } from "./vues-refusees.ts";
import type { Vue } from "./vues.ts";

// What the service, the access and the body builders receive at the start: the list and the dataset, fixed, never re-read at a request.
export interface ContexteRefus {
  liste: ListeVuesRefusees | undefined;
  jeu: string | undefined;
}

type VueLue = Pick<Vue, "name" | "plainColumns" | "countColumns" | "maskableColumns">;

export function vueFermee(liste: ListeVuesRefusees | undefined, vue: VueLue, jeu: string | undefined): boolean {
  if (liste === undefined) return true;
  if (jeu === "synthetic") return false;
  if (liste.refused.some((entree) => entree.view === vue.name)) return true;
  const colonnes = new Set([...vue.plainColumns, ...(vue.maskableColumns ?? []), ...vue.countColumns]);
  const parSignature = liste.refused.some(
    (entree) => entree.signature.every((c) => colonnes.has(c)) && !(entree.signatureExclusions ?? []).some((c) => colonnes.has(c)),
  );
  return parSignature || liste.migrationGuard.some((garde) => garde.view === vue.name);
}

// The base of the refusal: a code and a reason of a closed list, no text (invariant 11). Its message holds the code and the reason only: no count,
// no threshold value and no view name. Not exported: only RefusVueFermee leaves this file.
class RefusMasquage extends Error {
  readonly code = "MASKING_REFUSED";
  readonly reason: "masking_not_guaranteed";
  constructor(reason: "masking_not_guaranteed") {
    super(`MASKING_REFUSED: ${reason}`);
    this.name = "RefusMasquage";
    this.reason = reason;
  }
}

// The refusal of CP5 with its reason masking_not_guaranteed; its message holds the code and the reason only, never a view name.
export class RefusVueFermee extends RefusMasquage {
  constructor() {
    super("masking_not_guaranteed");
    this.name = "RefusVueFermee";
  }
}

// Throws the refusal when the view is closed for this context; a missing context is a closed view (fail closed).
export function refuserSiFermee(refus: ContexteRefus | undefined, vue: VueLue): void {
  if (vueFermee(refus?.liste, vue, refus?.jeu)) throw new RefusVueFermee();
}
