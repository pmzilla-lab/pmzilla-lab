// Unit rows of task 5.3: the default thresholds of the kind `wip_cycle_time`, an offer the verdict never reads.
import assert from "node:assert/strict";
import { test } from "node:test";
import { seuilDansLesBornes } from "@mothra/contract";
import { WIP_CYCLE_TIME_DEFAULT_THRESHOLDS } from "../src/fiches/seuils-defaut.ts";

test("the five defaults, each once and inside its bounds, the rank pair ordered", () => {
  const values = Object.fromEntries(WIP_CYCLE_TIME_DEFAULT_THRESHOLDS.map((t) => [t.code, t.value]));
  assert.equal(WIP_CYCLE_TIME_DEFAULT_THRESHOLDS.length, 5);
  assert.deepEqual(values, { wip_cycle_rank_min: 0.5, wip_cycle_rank_null_max: 0.1, wip_level_spread_min: 20, wip_cycle_pairs_min: 6, wip_start_coverage_min: 80 });
  for (const t of WIP_CYCLE_TIME_DEFAULT_THRESHOLDS) assert.ok(seuilDansLesBornes(t.code, t.value), t.code);
});
