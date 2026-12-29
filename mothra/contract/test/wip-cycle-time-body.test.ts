// Unit rows of task 5.1: wipCycleTimeBody from synthetic rows of v_wip_age_monthly and v_wip_cycle_time_monthly. Invented figures, no team, no key.
// Written before the code. Interface the rows expect (mirrors corpsAgeTravailEnCours; new names in English, design D13), exported by ../src/wip-cycle-time.ts:
//   wipCycleTimeBody({ chart, scope, dataDate, firstReading, history, ageView, cycleView, fingerprint }) returns
//   { verdict, reasons, rho, masked_pairs_left_out, months: [{ monthEnd, wip, finished, medianCycle, p85Cycle }] (cells), explanations, thresholds, limits, dataDate, fingerprint }.
// Not written here: the verdict `masked` (masking-optional D16, task 7.6, not on main): the second of the two changes to reach main writes that row.
import assert from "node:assert/strict";
import { test } from "node:test";

import { appliquerRegle, masquerCorps } from "../src/regle-petits-nombres.ts";
import { wipCycleTimeBody } from "../src/wip-cycle-time.ts";

const value = (x: number) => ({ state: "value", value: x });
const noData = { state: "no_data" };
const cell = (x: number | null) => (x === null ? noData : value(x));
const ENDS = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"];
const HISTORY = ([["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]] as const)
  .map(([code, v]) => ({ code, value: v, setOn: "2026-07-01" }));
const WIP = [10, 11, 12, 13, 14, 15, 16, 17, 18];
const MEDIANS: Array<number | null> = [20, 21, 22, 23, 24, 25, 26, 27, 28];

interface Rows {
  medians?: Array<number | null>;
  p85?: Array<number | null>;
  finished?: number[];
  wip?: number[];
  lastUnknown?: number;
}

function body({ medians = MEDIANS, p85 = medians.map(() => 40), finished = medians.map(() => 25), wip = WIP, lastUnknown = 0 }: Rows = {}) {
  const ageRows = ENDS.map((month_end, i) => ({ month_end, wip_n: value(wip[i]!), start_unknown_n: value(i === ENDS.length - 1 ? lastUnknown : 0) }));
  // The rows come in the reverse order: the body orders them by month end.
  const cycleRows = ENDS.map((month_end, i) => ({ month_end, finished_n: value(finished[i]!), median_cycle_days: cell(medians[i]!), p85_cycle_days: cell(p85[i]!) })).reverse();
  const view = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as never;
  return wipCycleTimeBody({
    chart: "wip_cycle_time", scope: "product", dataDate: "2026-07-05", firstReading: null, history: HISTORY,
    ageView: view("v_wip_age_monthly", ageRows), cycleView: view("v_wip_cycle_time_monthly", cycleRows), fingerprint: "f".repeat(64),
  });
}

test("scenario Body built in the service layer: each month holds its count beside its median and P85; pairs, rho, explanations and verdict come from the body", () => {
  const b = body();
  assert.deepEqual(b.months.map((m) => m.monthEnd), ENDS);
  assert.deepEqual(b.months[1], { monthEnd: "2025-11-30", wip: value(11), finished: value(25), medianCycle: value(21), p85Cycle: value(40) });
  assert.equal(b.masked_pairs_left_out, 0);
  assert.equal(b.rho, 1);
  assert.equal(b.verdict, "inconclusive");
  assert.deepEqual([...b.reasons].sort(), ["capacity_change", "dormant_items_inflate_wip", "larger_items_started", "reverse_direction", "seasonal_dip", "shared_time_trend"]);
  assert.equal(b.explanations.length, 6);
  assert.ok(b.limits.includes("correlation_not_causation"));
  assert.deepEqual(b.thresholds.map((t) => t.code).sort(), HISTORY.map((t) => t.code).sort());
  assert.equal(b.fingerprint, "f".repeat(64));
});

test("the finished items without a known start are said to be left out (design D2)", () => {
  assert.ok(body().limits.includes("start_unknown_left_out"));
});

test("a pair reads the work in progress of the previous month end: a month without a median leaves one pair out", () => {
  const b = body({ medians: [20, 21, 22, 23, null, 25, 26, 27, 28] });
  assert.equal(b.masked_pairs_left_out, 1);
  assert.deepEqual(b.months[4]!.medianCycle, noData);
});

test("scenario P85 under its reliability threshold: a P85 the view does not give stays no_data beside its count", () => {
  const b = body({ finished: MEDIANS.map(() => 19), p85: MEDIANS.map(() => null) });
  assert.deepEqual(b.months[0]!.p85Cycle, noData);
  assert.deepEqual(b.months[0]!.finished, value(19));
});

test("scenario No share of known start: nothing in progress and none unknown gives insufficient_sample; 3 unknown gives start_coverage_too_low", () => {
  const empty = [10, 11, 12, 13, 14, 15, 16, 17, 0];
  const none = body({ wip: empty });
  assert.deepEqual([none.verdict, none.reasons, none.rho], ["insufficient_data", ["insufficient_sample"], null]);
  const unknown = body({ wip: empty, lastUnknown: 3 });
  assert.deepEqual([unknown.verdict, unknown.reasons, unknown.rho], ["insufficient_data", ["start_coverage_too_low"], null]);
});

test("five pairs with masking off: insufficient_data, insufficient_sample", () => {
  const b = body({ medians: [20, 21, null, 23, null, 25, null, 27, 28] });
  assert.equal(b.masked_pairs_left_out, 3);
  assert.deepEqual([b.verdict, b.reasons, b.rho], ["insufficient_data", ["insufficient_sample"], null]);
});

test("scenario Month under the chosen number: at the one read, the median and the P85 rest on finished_n", () => {
  const view = { name: "v_wip_cycle_time_monthly", plainColumns: ["month_end"], countColumns: ["finished_n"], maskableColumns: ["median_cycle_days", "p85_cycle_days"] } as never;
  const row = (n: number, median: number | null, p85: number | null) => ({ month_end: "2026-01-31", finished_n: n, median_cycle_days: median, p85_cycle_days: p85 });
  const read = (n: number, median: number | null, p85: number | null, threshold: number | null) => appliquerRegle(view, [row(n, median, p85)], threshold)[0]!;
  const masked = (t: number) => ({ state: "masked", threshold: t });
  assert.deepEqual(read(4, null, null, 5), { month_end: "2026-01-31", finished_n: masked(5), median_cycle_days: noData, p85_cycle_days: noData });
  assert.deepEqual(read(12, 8, null, 15), { month_end: "2026-01-31", finished_n: masked(15), median_cycle_days: masked(15), p85_cycle_days: noData });
  assert.deepEqual(read(20, 8, 10.2, 15), { month_end: "2026-01-31", finished_n: value(20), median_cycle_days: value(8), p85_cycle_days: value(10.2) });
  assert.deepEqual(read(4, null, null, null).finished_n, value(4));
});

test("scenario Month under the chosen number: a sheet frozen before the activation is masked the same way at reading", () => {
  const frozen = body({ finished: [12, 20, 20, 20, 20, 20, 20, 20, 20], p85: [null, 40, 40, 40, 40, 40, 40, 40, 40] });
  const read = masquerCorps(frozen as never, 15) as unknown as typeof frozen;
  const masked = { state: "masked", threshold: 15 };
  assert.deepEqual([read.months[0]!.finished, read.months[0]!.medianCycle, read.months[0]!.p85Cycle], [masked, masked, noData]);
  assert.deepEqual([read.months[1]!.finished, read.months[1]!.medianCycle, read.months[1]!.p85Cycle], [value(20), value(21), value(40)]);
});
