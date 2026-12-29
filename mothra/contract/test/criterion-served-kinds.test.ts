// Change mothra-conviction-hypothesis-criterion, slice 1, task 5.1 (design D1, D2), written before the code. Invented figures, no team, no key, no name.
// Scenarios: "Rules of the governance wait", "Every code adopted", "One code missing" on hypothesis 5 and the governance wait, "Kind entering the list
// without a criterion", "Kind still held outside the list". Every kind of SHEET_CHARTS declares a criterion, except wip_age and backlog_h2,
// served and given no rule by the design: the exception is held here, exactly (reported to the orchestrator). Replaces: nothing. Removal: permanent while Mothra serves these convictions.
import assert from "node:assert/strict";
import { test } from "node:test";

import { CONVICTION_CRITERIA, CONVICTION_HYPOTHESES, criterionOfSheet } from "../src/criterion.ts";
import { SHEET_CHARTS, codesRequis } from "../src/listes-fiche.ts";
import type { SheetChart } from "../src/listes-fiche.ts";

const SAMPLE = ["sample_median_min_items", "sample_p85_min_items"];
const D2: Array<[SheetChart, string[], string[]]> = [
  ["lead_cycle_h5", ["h5_band", "h5_floor", "attachment_threshold_points"], ["h5_double_band", "h5_run_rises", "h5_run_min_cumulative_rise", "h5_low_floor"]],
  ["epic_governance_wait", ["c2_governance_days_max", "c2_governance_share_max"], ["c2_governance_days_max", "c2_governance_share_max"]],
];
const history = (kind: SheetChart) => codesRequis(kind).map((code, i) => ({ code, value: i + 1, setOn: "2026-11-02" }));

for (const [kind, holds, fails] of D2) {
  test(kind + " declares its statement and counter-hypothesis keys", () => {
    assert.deepEqual(CONVICTION_HYPOTHESES[kind], { statement: "conviction.statement." + kind, counterHypothesis: "conviction.counterHypothesis." + kind }, "conviction sans contre-hypothèse : " + kind);
  });

  test(kind + " declares the rules of the design (D2), no value, and their union is exactly the required codes", () => {
    const rule = (name: string, codes: string[]) => ({ key: "conviction.criterion." + kind + "." + name, codes });
    assert.deepEqual(CONVICTION_CRITERIA[kind], { holds: rule("holds", holds), fails: rule("fails", fails), sample: rule("sample", SAMPLE) }, "conviction sans critère : " + kind);
    assert.deepEqual([...new Set([...holds, ...fails, ...SAMPLE])].sort(), [...codesRequis(kind)].sort());
  });

  test(kind + ": the criterion is set with every code adopted, not_set with no value nor date when one is missing", () => {
    const full = criterionOfSheet(kind, history(kind), null);
    assert.equal(full.state, "set");
    assert.equal(full.setOn, "2026-11-02");
    assert.deepEqual(Object.keys(full.rules.holds.values), holds);
    assert.deepEqual(Object.keys(full.rules.fails.values), fails);
    const missing = holds[0]!;
    const partial = criterionOfSheet(kind, history(kind).filter((e) => e.code !== missing), null);
    assert.equal(partial.state, "not_set");
    assert.deepEqual(partial.missing, [missing]);
    assert.equal(partial.setOn, null);
    for (const name of ["holds", "fails", "sample"] as const) assert.deepEqual(partial.rules[name].values, {}, name);
  });
}

// Design D5 of mothra-conviction-wip-cycle-time: holds = steps 5, 7; fails = steps 5, 6; sample = steps 2, 3. No explanation is a threshold.
test("wip_cycle_time declares its statement, counter-hypothesis and the three rules of the verdict steps, whose union is the required codes", () => {
  assert.deepEqual(CONVICTION_HYPOTHESES.wip_cycle_time, { statement: "conviction.statement.wip_cycle_time", counterHypothesis: "conviction.counterHypothesis.wip_cycle_time" });
  const rule = (name: string, codes: string[]) => ({ key: "conviction.criterion.wip_cycle_time." + name, codes });
  const holds = ["wip_cycle_rank_min", "wip_level_spread_min"];
  const fails = ["wip_cycle_rank_null_max", "wip_level_spread_min"];
  const sample = ["wip_cycle_pairs_min", "wip_start_coverage_min"];
  assert.deepEqual(CONVICTION_CRITERIA.wip_cycle_time, { holds: rule("holds", holds), fails: rule("fails", fails), sample: rule("sample", sample) });
  assert.deepEqual([...new Set([...holds, ...fails, ...sample])].sort(), [...codesRequis("wip_cycle_time")].sort());
});

test("scenarios Kind entering the list without a criterion, Kind still held outside: only a kind of the checked list is named", () => {
  const without = (kinds: readonly string[]) => kinds.filter((k) => !Object.hasOwn(CONVICTION_CRITERIA, k)).map((k) => "conviction sans critère : " + k);
  const served = ["lead_cycle_h1", "lead_cycle_h5", "epic_governance_wait"];
  assert.deepEqual(without(served), []);
  // mothra-conviction-wip-cycle-time, task 5.2: wip_cycle_time now declares its criterion; the row that named it moves to a kind that declares none.
  assert.deepEqual(without([...served, "wip_cycle_time"]), []);
  assert.deepEqual(without([...served, "a_kind_with_no_rule"]), ["conviction sans critère : a_kind_with_no_rule"]);
  const exempt = ["wip_age", "backlog_h2"];
  assert.deepEqual(without(SHEET_CHARTS.filter((k) => !exempt.includes(k))), []);
  assert.deepEqual(without(SHEET_CHARTS), exempt.map((k) => "conviction sans critère : " + k));
});
