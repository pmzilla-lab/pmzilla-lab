// Unit rows of task 5.1 on the start coverage input of the verdict (design D5, steps 1 and 3). Synthetic inputs.
import assert from "node:assert/strict";
import { test } from "node:test";
import { wipCycleTimeVerdict, type WipCycleTimeVerdictInput } from "../src/wip-cycle-time.ts";

const input: WipCycleTimeVerdictInput = {
  visiblePairs: 8,
  rho: 0.05,
  spreadPercent: 40,
  startCoveragePercent: 90,
  totalsMasked: false,
  definitionChanged: false,
  explanations: {
    shared_time_trend: "ruled_out",
    reverse_direction: "ruled_out",
    larger_items_started: "ruled_out",
    dormant_items_inflate_wip: "ruled_out",
    seasonal_dip: "ruled_out",
    capacity_change: "ruled_out",
  },
  thresholds: { wip_cycle_rank_min: 0.5, wip_cycle_rank_null_max: 0.1, wip_level_spread_min: 20, wip_cycle_pairs_min: 6, wip_start_coverage_min: 80 },
};

test("no item to share: insufficient_sample, never start_coverage_too_low", () => {
  const result = wipCycleTimeVerdict({ ...input, startCoveragePercent: "no_item" });
  assert.deepEqual([result.verdict, result.reasons, result.rho], ["insufficient_data", ["insufficient_sample"], null]);
});

test("a share of 0 % is a share: start_coverage_too_low", () => {
  assert.deepEqual(wipCycleTimeVerdict({ ...input, startCoveragePercent: 0 }).reasons, ["start_coverage_too_low"]);
});

test("a null coverage is a masked total: masked_totals, before the count of pairs", () => {
  const result = wipCycleTimeVerdict({ ...input, startCoveragePercent: null, visiblePairs: 2 });
  assert.deepEqual([result.verdict, result.reasons, result.rho], ["insufficient_data", ["masked_totals"], null]);
});
