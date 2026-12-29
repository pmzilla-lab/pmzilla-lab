// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Tasks 65.2 and 27: unplannedWorkExplanation with the coverage of the defects' team field (design D6). The verdict scenarios read h1Reasons-free
// verdictFinal: a confirming raw verdict is capped, a refuting one is kept.
import assert from "node:assert/strict";
import { test } from "node:test";

import { unplannedWorkExplanation, verdictFinal } from "../src/index.ts";

const val = (value: number) => ({ state: "value" as const, value });
const MASKED = { state: "masked" as const, threshold: 5 };
const INSUFFICIENT = "defects_team_coverage_insufficient";
type Sortie = { name: string; state: string; reason?: string };
const explain = unplannedWorkExplanation as unknown as (e: Record<string, unknown>) => Sortie;
const ask = (coverage: unknown, coverageThreshold?: number, teamState = "ruled_out"): Sortie =>
  explain({ scope: "team", coverage, ...(coverageThreshold === undefined ? {} : { coverageThreshold }), teamState, productState: "not_measurable" });

test("Coverage under the frozen threshold (slice 2), masked coverage, no coverage threshold frozen: not measurable with its reason", () => {
  for (const got of [ask(val(60), 80), ask(MASKED, 80), ask(val(99))]) {
    assert.deepEqual([got.state, got.reason], ["not_measurable", INSUFFICIENT]);
  }
});

test("Coverage at or above the frozen threshold (slice 2): the team's state is judged, never defects_without_team", () => {
  for (const coverage of [80, 95]) {
    for (const state of ["ruled_out", "not_ruled_out"]) {
      const got = ask(val(coverage), 80, state);
      assert.equal(got.state, state);
      assert.notEqual(got.reason, "defects_without_team");
    }
  }
});

test("Team verdict with its reason, and Refuting data while the coverage is not established", () => {
  const explications = [ask(val(60), 80), { name: "capacity", state: "ruled_out" }, { name: "dependencies", state: "ruled_out" }];
  const final = verdictFinal as unknown as (e: Record<string, unknown>) => { verdict: string };
  const base = { explanations: explications, hypothesis: "h1_first_half" };
  assert.equal(final({ ...base, raw: "confirmed" }).verdict, "not_settled");
  assert.equal(final({ ...base, raw: "refuted" }).verdict, "refuted");
});

test("Team share masked or absent under a sufficient coverage: not measurable with the reason of the caller", () => {
  for (const teamReason of ["masked", "no_data"]) {
    const got = explain({ scope: "team", coverage: val(90), coverageThreshold: 80, teamState: "not_measurable", teamReason, productState: "not_measurable" });
    assert.deepEqual([got.state, got.reason], ["not_measurable", teamReason]);
  }
});
