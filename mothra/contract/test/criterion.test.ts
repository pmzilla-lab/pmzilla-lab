// Change mothra-conviction-hypothesis-criterion, slice 0, tasks 2.2 to 2.4 (design D1 to D4), written before the code. Pure functions of
// `mothra/contract/src/criterion.ts`, invented figures, no team, no key, no name. The module is loaded at the call, so that each test is red on its own
// while the file is absent. Assumptions of the tester, to confirm and never to weaken (reported with the return): `criterion.ts` exports
// `CONVICTION_HYPOTHESES`, `CONVICTION_CRITERIA`, `CRITERION_KINDS`, `VERDICT_RULE` and `criterionOfSheet(kind, history, firstReadOn)`, a pure function
// of three positional arguments; `VERDICT_RULE` gives no entry or null for a verdict with no rule.
// Scenarios: "Kind without a counter-hypothesis", "Kind without a criterion", "Required threshold absent from the criterion", "Criterion naming a code
// the kind does not require", "Rules of the governance wait" (slice 1, not here), "Every code adopted", "One code missing", "Value replaced",
// "Criterion before / on the day of / after the reading", "Confirmed", "Not settled", "Insufficient sample".
// Replaces: nothing. Removal: the tests of `CRITERION_KINDS` fall once every served kind declares its rules and the checks run on `SHEET_CHARTS`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SeuilsNonFixes, lireSeuils } from "../src/corps-fiche.ts";
import type { EntreeHistorique } from "../src/corps-fiche.ts";
import { codesRequis } from "../src/listes-fiche.ts";

const CHEMIN = "../src/criterion.ts";
interface Regle {
  key: string;
  codes: string[];
}
interface Critere {
  state: "set" | "not_set";
  rules: Record<"holds" | "fails" | "sample", { key?: string; values?: Record<string, number> }>;
  setOn: string | null;
  setAfterReading: boolean;
  missing: string[];
}
interface Module {
  CONVICTION_HYPOTHESES: Record<string, { statement: string; counterHypothesis: string }>;
  CONVICTION_CRITERIA: Record<string, Record<"holds" | "fails" | "sample", Regle>>;
  CRITERION_KINDS: readonly string[];
  VERDICT_RULE: Record<string, string | null | undefined>;
  criterionOfSheet(kind: string, history: readonly EntreeHistorique[], firstReadOn: string | null): Critere;
}
const charger = async (): Promise<Module> => (await import(CHEMIN)) as Module;

const ecrit = (code: string, value: number, setOn: string): EntreeHistorique => ({ code, value, setOn });
// Hypothesis 1: the two ratios on 2026-11-02, the two sample sizes on 2026-11-05 (scenario "Every code adopted").
const H1: EntreeHistorique[] = [
  ecrit("h1_lower", 1.5, "2026-11-02"),
  ecrit("h1_upper", 3, "2026-11-02"),
  ecrit("sample_median_min_items", 10, "2026-11-05"),
  ecrit("sample_p85_min_items", 20, "2026-11-05"),
];
const sans = (historique: readonly EntreeHistorique[], ...codes: string[]) => historique.filter((h) => !codes.includes(h.code));

// ---- the declarations (design D1, D2) ------------------------------------------------------------------------------------------------

// The check of the contract test (messages of design D6), written once and run on the real declarations and on fixtures.
function anomalies(
  kinds: readonly string[],
  hypotheses: Record<string, { statement: string; counterHypothesis: string } | undefined>,
  criteres: Record<string, Record<"holds" | "fails" | "sample", Regle> | undefined>,
  requis: (kind: string) => string[],
): string[] {
  const sortie: string[] = [];
  for (const kind of kinds) {
    if (hypotheses[kind]?.counterHypothesis === undefined) sortie.push("conviction sans contre-hypothèse : " + kind);
    const critere = criteres[kind];
    if (critere === undefined) {
      sortie.push("conviction sans critère : " + kind);
      continue;
    }
    const nommes = new Set([...critere.holds.codes, ...critere.fails.codes, ...critere.sample.codes]);
    for (const code of requis(kind)) if (!nommes.has(code)) sortie.push("seuil requis absent du critère : " + kind + " " + code);
    for (const code of nommes) if (!requis(kind).includes(code)) sortie.push("critère hors des seuils requis : " + kind + " " + code);
  }
  return sortie;
}

test("the transition list holds the kinds that declare their rules: hypothesis 1, hypothesis 5, the governance wait and the WIP and cycle time", async () => {
  const { CRITERION_KINDS } = await charger();
  assert.deepEqual([...CRITERION_KINDS], ["lead_cycle_h1", "lead_cycle_h5", "epic_governance_wait", "wip_cycle_time"]);
});

test("scenarios Kind without a counter-hypothesis, Kind without a criterion, Required threshold absent, Criterion naming a code the kind does not require: the real declarations raise none", async () => {
  const { CONVICTION_HYPOTHESES, CONVICTION_CRITERIA, CRITERION_KINDS } = await charger();
  assert.deepEqual(anomalies(CRITERION_KINDS, CONVICTION_HYPOTHESES, CONVICTION_CRITERIA, (k) => codesRequis(k as never)), []);
});

test("the check names each anomaly with the messages of the design (fixture lists)", () => {
  const regle = (codes: string[]): Regle => ({ key: "k", codes });
  const requis = () => ["a", "b"];
  assert.deepEqual(anomalies(["x"], {}, {}, requis), ["conviction sans contre-hypothèse : x", "conviction sans critère : x"]);
  assert.deepEqual(
    anomalies(["x"], { x: { statement: "s", counterHypothesis: "c" } }, { x: { holds: regle(["a"]), fails: regle(["z"]), sample: regle([]) } }, requis),
    ["seuil requis absent du critère : x b", "critère hors des seuils requis : x z"],
  );
});

test("hypothesis 1 declares its statement key, its counter-hypothesis key and its three rules with the codes of the design (D2), and no value", async () => {
  const { CONVICTION_HYPOTHESES, CONVICTION_CRITERIA } = await charger();
  assert.deepEqual(CONVICTION_HYPOTHESES.lead_cycle_h1, {
    statement: "conviction.statement.lead_cycle_h1",
    counterHypothesis: "conviction.counterHypothesis.lead_cycle_h1",
  });
  assert.deepEqual(CONVICTION_CRITERIA.lead_cycle_h1, {
    holds: { key: "conviction.criterion.lead_cycle_h1.holds", codes: ["h1_upper"] },
    fails: { key: "conviction.criterion.lead_cycle_h1.fails", codes: ["h1_lower"] },
    sample: { key: "conviction.criterion.lead_cycle_h1.sample", codes: ["sample_median_min_items", "sample_p85_min_items"] },
  });
  for (const regle of Object.values(CONVICTION_CRITERIA.lead_cycle_h1)) assert.deepEqual(Object.keys(regle).sort(), ["codes", "key"], "a rule holds a key and codes, never a value");
});

test("the union of the codes of the three rules of hypothesis 1 is exactly the codes the kind requires from the threshold history", async () => {
  const { CONVICTION_CRITERIA } = await charger();
  const c = CONVICTION_CRITERIA.lead_cycle_h1;
  const union = [...c.holds.codes, ...c.fails.codes, ...c.sample.codes].sort();
  assert.deepEqual(union, [...codesRequis("lead_cycle_h1")].sort());
});

// ---- criterionOfSheet (design D3) ----------------------------------------------------------------------------------------------------

test("scenario Every code adopted: set, each rule carries its adopted values, the criterion date is the latest adoption date (2026-11-05)", async () => {
  const { criterionOfSheet } = await charger();
  const c = criterionOfSheet("lead_cycle_h1", H1, null);
  assert.equal(c.state, "set");
  assert.deepEqual(c.missing, []);
  assert.equal(c.setOn, "2026-11-05");
  assert.deepEqual(c.rules.holds.values, { h1_upper: 3 });
  assert.deepEqual(c.rules.fails.values, { h1_lower: 1.5 });
  assert.deepEqual(c.rules.sample.values, { sample_median_min_items: 10, sample_p85_min_items: 20 });
  assert.equal(c.rules.holds.key, "conviction.criterion.lead_cycle_h1.holds");
  assert.equal(c.setAfterReading, false);
});

test("scenario One code missing: not_set, the missing code named in the order of the rules, no value, no date, no mark", async () => {
  const { criterionOfSheet } = await charger();
  const c = criterionOfSheet("lead_cycle_h1", sans(H1, "h1_upper"), "2026-11-10");
  assert.equal(c.state, "not_set");
  assert.deepEqual(c.missing, ["h1_upper"]);
  assert.equal(c.setOn, null);
  assert.equal(c.setAfterReading, false);
  for (const regle of ["holds", "fails", "sample"] as const) assert.deepEqual(Object.keys(c.rules[regle].values ?? {}), [], regle);
  // Two codes missing: listed in the order of the rules (holds, fails, sample), not in the order of the history.
  const deux = criterionOfSheet("lead_cycle_h1", sans(H1, "sample_median_min_items", "h1_lower"), null);
  assert.deepEqual(deux.missing, ["h1_lower", "sample_median_min_items"]);
  assert.equal(criterionOfSheet("lead_cycle_h1", [], null).missing.length, 4);
});

test("a not_set criterion matches the refusal of the thresholds: the same history gives no verdict (SeuilsNonFixes)", async () => {
  const { criterionOfSheet } = await charger();
  const historique = sans(H1, "h1_upper");
  assert.equal(criterionOfSheet("lead_cycle_h1", historique, null).state, "not_set");
  assert.throws(() => lireSeuils(historique, codesRequis("lead_cycle_h1"), null), SeuilsNonFixes);
});

test("scenario Value replaced: the rules carry the value of 2026-11-20 and the criterion date is 2026-11-20", async () => {
  const { criterionOfSheet } = await charger();
  const c = criterionOfSheet("lead_cycle_h1", [...H1, ecrit("h1_upper", 4, "2026-11-20")], null);
  assert.equal(c.state, "set");
  assert.deepEqual(c.rules.holds.values, { h1_upper: 4 });
  assert.equal(c.setOn, "2026-11-20");
  // The order of the history does not matter: the latest date wins.
  const renverse = criterionOfSheet("lead_cycle_h1", [ecrit("h1_upper", 4, "2026-11-20"), ...H1], null);
  assert.deepEqual(renverse.rules.holds.values, { h1_upper: 4 });
});

test("the function is pure: the history it is given is not modified, and the same input gives the same answer", async () => {
  const { criterionOfSheet } = await charger();
  const historique = structuredClone(H1);
  const premier = criterionOfSheet("lead_cycle_h1", historique, "2026-11-10");
  assert.deepEqual(historique, H1);
  assert.deepEqual(criterionOfSheet("lead_cycle_h1", historique, "2026-11-10"), premier);
});

// ---- the mark after the first reading (design D3, H-13) ----------------------------------------------------------------------------

test("scenarios Criterion before / on the day of / after the reading: the mark is set when the criterion date is on or after the first reading", async () => {
  const { criterionOfSheet } = await charger();
  assert.equal(criterionOfSheet("lead_cycle_h1", H1, "2026-11-10").setAfterReading, false, "2026-11-05 before 2026-11-10");
  const jourMeme = [...H1, ecrit("h1_upper", 3.5, "2026-11-10")];
  assert.equal(criterionOfSheet("lead_cycle_h1", jourMeme, "2026-11-10").setAfterReading, true, "the day of the reading counts as after it");
  const apres = [...H1, ecrit("h1_upper", 4, "2026-11-20")];
  assert.equal(criterionOfSheet("lead_cycle_h1", apres, "2026-11-10").setAfterReading, true);
  assert.equal(criterionOfSheet("lead_cycle_h1", apres, null).setAfterReading, false, "no first reading, no mark");
});

test("the mark follows the bound of the existing mention of a modified threshold: one date, one bound (H-13)", async () => {
  const { criterionOfSheet } = await charger();
  const { thresholdModifiedAfterReading } = await import("../src/verdict.ts");
  for (const [setOn, lecture] of [["2026-11-05", "2026-11-10"], ["2026-11-10", "2026-11-10"], ["2026-11-20", "2026-11-10"]]) {
    const c = criterionOfSheet("lead_cycle_h1", [...sans(H1, "h1_upper"), ecrit("h1_upper", 3, setOn)], lecture);
    const mention = thresholdModifiedAfterReading({ history: [{ value: 3, setOn }], firstReadOn: lecture }).modified;
    assert.equal(c.setAfterReading, setOn >= lecture);
    assert.equal(c.setAfterReading, mention, setOn);
  }
});

// ---- VERDICT_RULE (design D4) ---------------------------------------------------------------------------------------------------------

test("scenarios Confirmed, Not settled, Insufficient sample: the closed table gives holds, fails or none, for every verdict code of the contract", async () => {
  const { VERDICT_RULE } = await charger();
  const regle = (code: string) => VERDICT_RULE[code] ?? null;
  for (const code of ["confirmed", "supported"]) assert.equal(regle(code), "holds", code);
  for (const code of ["refuted", "contradicted"]) assert.equal(regle(code), "fails", code);
  for (const code of ["not_settled", "inconclusive", "insufficient_sample", "insufficient_data", "masked", "not_comparable", "not_measurable"]) {
    assert.equal(regle(code), null, code);
  }
  // A code the table does not know marks nothing, and the table holds no other rule than the three of the criterion.
  assert.equal(regle("a_verdict_nobody_wrote"), null);
  for (const valeur of Object.values(VERDICT_RULE)) assert.ok(valeur === null || valeur === undefined || ["holds", "fails"].includes(valeur));
});
