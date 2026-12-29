// The hypothesis a conviction tests and its validation criterion (mothra-conviction-hypothesis-criterion, design D1 to D4). Declarations of catalogue keys
// and threshold codes only: no value, no wording, no verdict. The values come from the threshold history (`criterionOfSheet`), the texts from the
// catalogues, the verdict from the verdict functions of verdict.ts: nothing here compares a measure with a threshold.
// The declarations live in listes-fiche.ts (browser-safe subpath the front reads) and are re-exported here. Replaces: nothing. Removal: permanent while
// Mothra serves convictions.
import type { EntreeHistorique } from "./corps-fiche.ts";
import { CONVICTION_CRITERIA, CRITERION_RULES } from "./listes-fiche.ts";
import type { CriterionRule, SheetChart } from "./listes-fiche.ts";

export { CONVICTION_CRITERIA, CONVICTION_HYPOTHESES, CRITERION_KINDS, CRITERION_RULES, VERDICT_RULE } from "./listes-fiche.ts";
export type { CriterionDeclaration, CriterionRule, HypothesisDeclaration, RuleDeclaration } from "./listes-fiche.ts";

export interface RuleOfSheet {
  key: string;
  values: Record<string, number>;
}

export interface CriterionOfSheet {
  state: "set" | "not_set";
  rules: Record<CriterionRule, RuleOfSheet>;
  setOn: string | null;
  setAfterReading: boolean;
  missing: string[];
}

// The criterion of a sheet, from the threshold history (design D3). Pure. The value in force of a code is the latest of its history; a code with no
// entry makes the criterion `not_set` (the refusal THRESHOLDS_NOT_SET gives no verdict either). `setAfterReading` uses the bound of
// `thresholdModifiedAfterReading`: a date on the day of the first reading counts as after it (ISO dates compared as text).
export function criterionOfSheet(kind: SheetChart, history: readonly EntreeHistorique[], firstReadOn: string | null): CriterionOfSheet {
  const declaration = CONVICTION_CRITERIA[kind];
  if (declaration === undefined) throw new Error("no criterion declared for " + kind);
  const inForce = new Map<string, EntreeHistorique>();
  for (const entry of history) {
    const current = inForce.get(entry.code);
    if (current === undefined || entry.setOn >= current.setOn) inForce.set(entry.code, entry);
  }
  const missing: string[] = [];
  for (const rule of CRITERION_RULES) {
    for (const code of declaration[rule].codes) if (!inForce.has(code) && !missing.includes(code)) missing.push(code);
  }
  const rules = {} as Record<CriterionRule, RuleOfSheet>;
  for (const rule of CRITERION_RULES) {
    const values: Record<string, number> = {};
    if (missing.length === 0) for (const code of declaration[rule].codes) values[code] = (inForce.get(code) as EntreeHistorique).value;
    rules[rule] = { key: declaration[rule].key, values };
  }
  if (missing.length > 0) return { state: "not_set", rules, setOn: null, setAfterReading: false, missing };
  let setOn = "";
  for (const rule of CRITERION_RULES) for (const code of declaration[rule].codes) {
    const date = (inForce.get(code) as EntreeHistorique).setOn;
    if (date > setOn) setOn = date;
  }
  return { state: "set", rules, setOn, setAfterReading: firstReadOn !== null && setOn >= firstReadOn, missing: [] };
}
