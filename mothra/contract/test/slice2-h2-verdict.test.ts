// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Task 27.1: h2Verdict (design D3, "Hypothesis 2: size and age of the backlog together"). Shares are percents.
import assert from "node:assert/strict";
import { test } from "node:test";

import * as contrat from "../src/index.ts";
import { chargerCasVerdict, jouerCasVerdict } from "../src/parite-verdict.ts";

const val = (value: number) => ({ state: "value" as const, value });
const MASKED = { state: "masked" as const, threshold: 5 };
const THRESHOLDS = { h2_size: 100, h2_size_lower: 50, h2_age: 40, h2_age_lower: 20 };
const OUT = ["unplanned_work", "capacity", "dependencies"].map((name) => ({ name, state: "ruled_out" }));

function verdict(count: ReturnType<typeof val> | typeof MASKED, share: ReturnType<typeof val> | typeof MASKED, explanations = OUT): string {
  const h2 = (contrat as unknown as Record<string, unknown>).h2Verdict as undefined | ((e: unknown) => { verdict: string });
  assert.equal(typeof h2, "function", "h2Verdict is exported by the contract");
  return h2!({ backlog: { count, shareOverYear: share }, thresholds: THRESHOLDS, medianMinItems: 10, explanations }).verdict;
}

test("Large but recent backlog: never confirmed", () => {
  assert.notEqual(verdict(val(200), val(10)), "confirmed");
});

test("Large and old backlog, every explanation ruled out: confirmed", () => {
  assert.equal(verdict(val(200), val(60)), "confirmed");
});

test("Large and old backlog with one explanation not ruled out: not settled", () => {
  const open = OUT.map((e, i) => (i === 0 ? { ...e, state: "not_measurable" } : e));
  assert.equal(verdict(val(200), val(60), open), "not_settled");
});

test("Small backlog, at or above the median reliability size and under the lower size bound: refuted whatever the share", () => {
  for (const share of [1, 60, 99]) assert.equal(verdict(val(10), val(share)), "refuted");
});

test("Between the bounds, bounds and thresholds included: not settled", () => {
  for (const [count, share] of [[75, 30], [50, 20], [100, 40]]) assert.equal(verdict(val(count), val(share)), "not_settled", count + "/" + share);
});

test("Backlog under the reliability size: insufficient sample", () => {
  for (const share of [1, 99]) assert.equal(verdict(val(9), val(share)), "insufficient_sample");
});

test("Masked backlog: insufficient sample", () => {
  assert.equal(verdict(MASKED, MASKED), "insufficient_sample");
});

test("Masked share over a year: refuted only under the lower size bound, else insufficient sample", () => {
  assert.equal(verdict(val(30), MASKED), "refuted");
  for (const count of [50, 75, 200]) assert.equal(verdict(val(count), MASKED), "insufficient_sample", String(count));
});

// Spec 1ee188945 (R-20261222-130): a zero or full share is read as masked, by the function itself.
test("Zero or full share over a year: same verdict and same reasons as a masked share", () => {
  const h2 = (contrat as unknown as { h2Verdict: (e: unknown) => { verdict: string; reasons: unknown[] } }).h2Verdict;
  const open = OUT.map((e, i) => (i === 0 ? { ...e, state: "not_measurable" } : e));
  const judge = (count: number, share: unknown, explanations: unknown) => h2({ backlog: { count: val(count), shareOverYear: share }, thresholds: THRESHOLDS, medianMinItems: 10, explanations });
  for (const explanations of [OUT, open]) {
    for (const count of [30, 49, 50, 75, 100, 101, 200]) {
      const masked = judge(count, MASKED, explanations);
      assert.equal(masked.verdict, count < 50 ? "refuted" : "insufficient_sample", String(count));
      for (const share of [0, 100]) assert.deepEqual(judge(count, val(share), explanations), masked, count + "/" + share);
    }
  }
});

// The common verdict cases (design D3, "parity cases"): hypothesis 2 is in the shared file and the player runs it.
test("the shared verdict cases hold hypothesis 2, one rule each, and the player gives every expected result", () => {
  const cases = chargerCasVerdict(new URL("../test-data/cas-verdict.json", import.meta.url)).filter((c) => c.fn === "h2Verdict");
  assert.equal(cases.length, 16);
  const verdicts = new Set(cases.map((c) => (c.expected as { verdict: string }).verdict));
  assert.deepEqual([...verdicts].sort(), ["confirmed", "insufficient_sample", "not_settled", "refuted"]);
  jouerCasVerdict(cases);
});
