// The pure rules of total and share: a total or a share is given only when no term is masked, otherwise it is the masked cell of the highest
// threshold met (they close the difference attack). Moved here, body unchanged, from
// `panneaux.ts` (`partDeDebitEnCorrection`) by the guard of the automatic pass (tasks 5.3 to 5.6, R-20261123-20 B4, R-20261123-30): the file name holds
// `masquage`, so the list of the masking paths covers it and a branch that weakens one of these rules is an author's train.
// Pure: no run-time import of typebox, of a schema or of `cellule.ts` (which holds a schema); types only from it (erased).
// Replaces: nothing. Removal: permanent while a total or a share of cells exists.
import type { Cellule } from "./cellule.ts";

// The share of throughput in correction, in percent: done defects over done defects plus done stories, from the product row. Given only
// when neither term is masked, otherwise the masked cell of the highest threshold met; nothing of a masked term is estimated.
export function partDeDebitEnCorrection(defautsFinis: Cellule, histoiresFinies: Cellule): Cellule | { state: "value"; value: number } {
  if (defautsFinis.state === "masked" || histoiresFinies.state === "masked") {
    const seuils = [defautsFinis, histoiresFinies].flatMap((c) => (c.state === "masked" ? [c.threshold] : []));
    return { state: "masked", threshold: Math.max(...seuils) };
  }
  if (defautsFinis.state !== "value" || histoiresFinies.state !== "value" || defautsFinis.value + histoiresFinies.value === 0) {
    return { state: "no_data" };
  }
  // Rounded to one decimal, like `share_percent` of the views (author's decision R-20261031-28, Q60).
  return { state: "value", value: Math.round((1000 * defautsFinis.value) / (defautsFinis.value + histoiresFinies.value)) / 10 };
}
