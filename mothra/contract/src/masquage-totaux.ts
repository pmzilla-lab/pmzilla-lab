// The rule of the total of a range of closed periods: it needs `cellule.ts`, which holds a schema, so it needs typebox at run time and cannot live in
// `masquage-totaux-pur.ts`. Moved here, body unchanged, from `filtres.ts` by the guard of the automatic pass (tasks 5.3 to 5.6, R-20261123-20 B4,
// R-20261123-30): the file name holds `masquage`, so the list of the masking paths covers it and a branch that weakens the rule is an author's train.
// The two quarter helpers stay in `filtres.ts` (exported there): this file imports them, `filtres.ts` never imports this file (no cycle).
// Replaces: nothing. Removal: permanent while a range total exists.
import type { Cellule } from "./cellule.ts";
import { indexTrimestre, libelleTrimestre } from "./filtres.ts";
import type { PeriodeCompte } from "./filtres.ts";

// The total of a range of closed periods (task 31.2, D3): the sum of the counts when no period of the range is masked, otherwise a
// structured masked cell. Nothing of a masked period is estimated: the masked total carries the highest threshold met. A period of the
// range absent from the data is a caller error (TypeError), not a masked cell. The periods outside the range are ignored.
// PRECONDITION: the input cells are the output of the masking function of 15.3 (primary and complementary masking, R-144), never the raw
// counts of a view: the rule "no total when a period is masked" closes the difference attack only on cells masked that way.
// Wiring (group 37): input = that function's output.
export function totalDePlage(periodes: readonly PeriodeCompte[], from: string, to: string): Cellule {
  const debut = indexTrimestre(from);
  const fin = indexTrimestre(to);
  if (debut === null || fin === null || debut > fin) throw new TypeError("plage : trimestres attendus, dans l'ordre");
  const parPeriode = new Map<string, Cellule>();
  for (const p of periodes) {
    if (parPeriode.has(p.period)) throw new TypeError("plage : période en double");
    parPeriode.set(p.period, p.count);
  }
  let somme = 0;
  let seuil: number | null = null;
  let absent = false;
  for (let i = debut; i <= fin; i += 1) {
    const c = parPeriode.get(libelleTrimestre(i));
    if (c === undefined) throw new TypeError("plage : période manquante");
    if (c.state === "masked") {
      seuil = Math.max(seuil ?? 0, c.threshold);
    } else if (c.state === "no_data") {
      absent = true;
    } else {
      somme += c.value;
    }
  }
  if (seuil !== null) return { state: "masked", threshold: seuil };
  return absent ? { state: "no_data" } : { state: "value", value: somme };
}
