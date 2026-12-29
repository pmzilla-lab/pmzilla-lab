// masking-one-sheet (R-1131): two numbers of one sheet do not give back a count under the number. One test per scenario, written before the code.
import assert from "node:assert/strict";
import { test } from "node:test";

import { blockedShare, mount, thrice } from "./r1131-aide.ts";
import type { Answer, Figures } from "./r1131-aide.ts";

const masked = (items: number) => ({ state: "masked", threshold: 5, items });
const whole = (value: number) => ({ state: "value", value, countsHiddenAt: 5 });
const percent = (part: number, items: number) => ({ state: "value", value: (100 * part) / items, items, part });

async function created(figures: Figures, threshold: number | null = 5): Promise<Answer> {
  const app = await mount(figures);
  app.setting.value = threshold;
  const answer = await app.read(await app.create("lead_cycle_h1"));
  await app.close();
  return answer;
}

// Publishes a backlog sheet with masking off, reads it at 5 and off again.
async function backlogRead(figures: Figures) {
  const app = await mount(figures);
  const id = await app.create("backlog_h2");
  await app.publish(id);
  const before = await app.read(id);
  app.setting.value = 5;
  const read = await app.read(id);
  app.setting.value = null;
  const after = await app.read(id);
  await app.close();
  return { before, read, after };
}

const FIRST: Figures = { quarters: [[20, 20], [20, 18], [20, 18]], blocked: thrice<[number, number]>([6, 20]) };
const SECOND: Figures = { quarters: [[30, 20], [20, 12], [20, 18]], blocked: [[7, 30], [7, 20], [7, 20]] };
const without = (cycle: number, blocked: Array<[number, number]>): Figures => ({ quarters: thrice<[number, number]>([20, cycle]), blocked });
const NEARLY_ALL = without(15, [[20, 20], [20, 20], [18, 20]]);
const ALL = without(15, thrice<[number, number]>([20, 20]));
const ALL_UNPLANNED: Figures = { product: [18, 20] };
const PRODUCT_AND_TEAM: Figures = { quarters: thrice<[number, number]>([65, 65]), product: [12, 80] };

test("Case 1, blocked total and cycle time count of the year: 30 without its counts, 56 shown", async () => {
  // 6 old items of the 56: with none, the year without them equals the cycle time count and reads masked (masking-optional D15).
  const answer = await created({ ...FIRST, patch: (row) => ({ items_old: row === "year" ? 6 : 2 }) });
  assert.deepEqual(blockedShare(answer), whole(30));
  assert.deepEqual(answer.method.coverage, { state: "value", value: 56 });
  assert.equal(answer.chart.pooledYear.cycle.items, 50);
  const dependencies = answer.explanations.find((e) => e.name === "dependencies");
  assert.deepEqual([dependencies?.state, dependencies?.reason], ["not_ruled_out", "at_or_above_threshold"]);
  assert.equal(answer.verdictHidden, undefined);
  const sent = JSON.stringify(answer);
  assert.ok(!sent.includes('"items":60') && !sent.includes('"part":18'));
});

test("Case 2, blocked total and counts of the quarters: 30 without its counts, the counts of the quarters shown", async () => {
  const answer = await created(SECOND);
  assert.deepEqual(blockedShare(answer), whole(30));
  assert.deepEqual([answer.chart.quarters[0]!.lead.items, answer.chart.quarters[1]!.lead.items, answer.chart.quarters[2]!.cycle.items], [30, 20, 18]);
  const sent = JSON.stringify(answer);
  assert.ok(!sent.includes('"items":70') && !sent.includes('"part":21'));
});

test("Case 3, nearly all items blocked: 58 of 60 and 60 of 60 read masked with the total, the explanation unchanged", async () => {
  for (const figures of [NEARLY_ALL, ALL]) {
    const answer = await created(figures);
    assert.deepEqual(blockedShare(answer), masked(60));
    const dependencies = answer.explanations.find((e) => e.name === "dependencies");
    assert.deepEqual([dependencies?.state, dependencies?.reason], ["not_ruled_out", "at_or_above_threshold"]);
  }
});

test("Case 4, nearly all the work of the product unplanned: masked with the total 20, the verdict unchanged", async () => {
  const answer = await created(ALL_UNPLANNED);
  assert.deepEqual(answer.unplannedProductShare, masked(20));
  assert.equal(answer.verdict, (await created({ product: [10, 80] })).verdict);
});

test("Case 5, unplanned share of the product and count of the team: 15 without its counts, 65 shown", async () => {
  const answer = await created(PRODUCT_AND_TEAM);
  assert.deepEqual(answer.unplannedProductShare, whole(15));
  assert.equal(answer.chart.quarters[2]!.cycle.items, 65);
  assert.equal(answer.verdict, (await created({ ...PRODUCT_AND_TEAM, product: [12, 200] })).verdict);
});

const HIDDEN = { state: "masked", threshold: 5 };

test("Case 6, backlog nearly all over a year: 40 shown, the count over a year, the share, both ages and the verdict masked", async () => {
  const { before, read, after } = await backlogRead({ backlog: { items: 40, overYear: 38 }, blocked: thrice<[number, number]>([6, 100]) });
  assert.deepEqual(read.backlog.items, { state: "value", value: 40 });
  for (const figure of ["itemsOverYear", "sharePercent", "ageMeanDays", "ageMedianDays"]) assert.deepEqual(read.backlog[figure], HIDDEN, figure);
  assert.equal(read.verdict, "masked");
  assert.deepEqual(after.backlog, before.backlog);
});

test("Case 7, nearly all items of the judged quarter blocked: masked with the total 20", async () => {
  const { read } = await backlogRead({ blocked: thrice<[number, number]>([18, 20]) });
  assert.deepEqual(blockedShare(read), masked(20));
});

test("A percentage that a single total fits is masked, with no count", async () => {
  const answer = await created({ quarters: [[10, 5], [10, 5], [10, 8]], blocked: thrice<[number, number]>([6, 10]) });
  assert.deepEqual(blockedShare(answer), HIDDEN);
});

test("A percentage kept without its counts is rounded: 17 of 60 sends 28", async () => {
  assert.deepEqual(blockedShare(await created({ ...FIRST, blocked: [[6, 20], [6, 20], [5, 20]] })), whole(28));
});

test("Control, differences at or over the number: 55 of 60 and 12 of 80 are shown as before", async () => {
  const answer = await created({ ...without(15, [[19, 20], [18, 20], [18, 20]]), product: [12, 80] });
  assert.deepEqual(blockedShare(answer), percent(55, 60));
  assert.deepEqual(answer.unplannedProductShare, percent(12, 80));
});

test("Control, backlog of 40 items with 30 over a year: unchanged at 5", async () => {
  const { before, read } = await backlogRead({ backlog: { items: 40, overYear: 30 }, blocked: thrice<[number, number]>([6, 100]) });
  assert.deepEqual(read.backlog, before.backlog);
});

test("Control, masking off: every count and percentage is shown, not rounded", async () => {
  const shares: Array<[Figures, number, number]> = [[FIRST, 18, 60], [SECOND, 21, 70], [NEARLY_ALL, 58, 60]];
  for (const [figures, part, items] of shares) assert.deepEqual(blockedShare(await created(figures, null)), percent(part, items));
  assert.deepEqual((await created(ALL_UNPLANNED, null)).unplannedProductShare, percent(18, 20));
  assert.deepEqual((await created(PRODUCT_AND_TEAM, null)).unplannedProductShare, percent(12, 80));
  const { after } = await backlogRead({ backlog: { items: 40, overYear: 38 } });
  assert.deepEqual(after.backlog.itemsOverYear, { state: "value", value: 38 });
  assert.deepEqual(after.backlog.sharePercent, { state: "value", value: 95 });
});
