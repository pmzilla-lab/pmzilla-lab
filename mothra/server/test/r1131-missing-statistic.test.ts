// masking-one-sheet (R-1131), design D6 and D7: a missing statistic does not say a count of zero. One test per scenario, written before the code.
import assert from "node:assert/strict";
import { test } from "node:test";

import { mount } from "./r1131-aide.ts";
import type { Answer, Figures } from "./r1131-aide.ts";

const HIDDEN = { state: "masked", threshold: 5 };
const NO_LEAD = { lead_median_days: null, lead_p85_days: null, lead_median_days_excl_old: null, lead_p85_days_excl_old: null };
const NO_CYCLE = { cycle_median_days: null, cycle_p85_days: null, cycle_median_days_excl_old: null, cycle_p85_days_excl_old: null };

type Side = "lead" | "cycle";
type Points = Record<Side, unknown>;
interface Sheet extends Answer {
  chart: Answer["chart"] & { quarters: Points[]; pooledYear: Points };
  p85: { quarters: Points[]; pooledYear: Points };
  ratios: { pooledYear: { median: unknown; p85: unknown } };
  h1Reasons: string[];
  verdictReasons: unknown[];
  method: Answer["method"] & { insufficientSamples: unknown[] };
}

async function sheetAndDashboard(figures: Figures) {
  const app = await mount(figures);
  app.setting.value = 5;
  const sheet = (await app.read(await app.create("lead_cycle_h1"))) as unknown as Sheet;
  const dashboard = await app.dashboard();
  await app.close();
  return { sheet, dashboard };
}

// The first quarter of the sheet and of the table of the dashboard, one side.
async function firstQuarter(figures: Figures, side: Side) {
  const { sheet, dashboard } = await sheetAndDashboard(figures);
  return [sheet.chart.quarters[0]![side], sheet.p85.quarters[0]![side], dashboard.teams[0]!.points[0]![side]];
}

const firstRow = (figures: Figures["quarters"], columns: Record<string, number | null> = {}): Figures => ({ quarters: figures, patch: (row) => (row === 0 ? columns : {}) });

test("No item with a cycle time in a quarter: 0 reads as 3 does, masked, on the sheet and in the dashboard", async () => {
  const none = await firstQuarter(firstRow([[12, 0], [30, 20], [30, 20]], NO_CYCLE), "cycle");
  const three = await firstQuarter(firstRow([[12, 3], [30, 20], [30, 20]]), "cycle");
  assert.deepEqual(none, [HIDDEN, HIDDEN, HIDDEN]);
  assert.deepEqual(three, [HIDDEN, HIDDEN, HIDDEN]);
});

test("The same for the lead time: a quarter with a lead time count of 0 reads as one of 3 does", async () => {
  const none = await firstQuarter(firstRow([[0, 0], [30, 20], [30, 20]], { ...NO_LEAD, ...NO_CYCLE }), "lead");
  const three = await firstQuarter(firstRow([[3, 3], [30, 20], [30, 20]]), "lead");
  assert.deepEqual(none, [HIDDEN, HIDDEN, HIDDEN]);
  assert.deepEqual(three, [HIDDEN, HIDDEN, HIDDEN]);
});

// 20 items with a lead time and with a cycle time in the year, `old` of them old, shared over the quarters.
const year = (old: [number, number, number]): Figures => {
  const total = old[0] + old[1] + old[2];
  return {
    quarters: [[7, 7], [7, 7], [6, 6]],
    patch: (row) => ({ items_old: row === "year" ? total : old[row]!, ...(row === "year" && total === 20 ? { lead_median_days_excl_old: null, lead_p85_days_excl_old: null, cycle_median_days_excl_old: null, cycle_p85_days_excl_old: null } : {}) }),
  };
};

test("Only old items in the year: 0 recent items and 3 give the same masked statistics, verdict, reasons and insufficient samples", async () => {
  const [all, most] = [(await sheetAndDashboard(year([7, 7, 6]))).sheet, (await sheetAndDashboard(year([6, 6, 5]))).sheet];
  for (const sheet of [all, most]) {
    for (const cell of [sheet.chart.pooledYear.lead, sheet.chart.pooledYear.cycle, sheet.p85.pooledYear.lead, sheet.p85.pooledYear.cycle, sheet.ratios.pooledYear.median, sheet.ratios.pooledYear.p85]) {
      assert.deepEqual(cell, HIDDEN);
    }
    assert.equal(sheet.verdict, "insufficient_sample");
    assert.deepEqual(sheet.h1Reasons, ["median_insufficient_sample"]);
  }
  assert.deepEqual(all.method.insufficientSamples, most.method.insufficientSamples);
  assert.deepEqual(all.verdictReasons, most.verdictReasons);
});

test("Missing statistic in a frozen sheet: masked with the verdict and the fingerprint at 5, no data and the stored verdict off", async () => {
  const app = await mount(year([7, 7, 6]));
  const id = await app.create("lead_cycle_h1");
  await app.publish(id);
  const before = (await app.read(id)) as unknown as Sheet;
  app.setting.value = 5;
  const read = (await app.read(id)) as unknown as Sheet;
  app.setting.value = null;
  const after = (await app.read(id)) as unknown as Sheet;
  await app.close();
  for (const series of [read.chart, read.p85]) assert.deepEqual([series.pooledYear.lead, series.pooledYear.cycle], [HIDDEN, HIDDEN]);
  assert.equal(read.verdict, "masked");
  assert.equal(read.method.fingerprint, "masked");
  for (const series of [after.chart, after.p85]) {
    assert.deepEqual([series.pooledYear.lead, series.pooledYear.cycle].map((c) => (c as { state: string }).state), ["no_data", "no_data"]);
  }
  assert.equal(after.verdict, before.verdict);
});

test("Quarter without a row, declared limit: no data in the dashboard, the other quarters and the year as without this rule", async () => {
  const figures: Figures = { quarters: [[40, 30], [40, 30], [40, 30]], absent: 1 };
  const app = await mount(figures);
  const off = (await app.dashboard()).teams[0]!.points;
  app.setting.value = 5;
  const on = (await app.dashboard()).teams[0]!.points;
  await app.close();
  assert.equal(on[1]!.state, "no_data");
  assert.deepEqual(on, off);
});
