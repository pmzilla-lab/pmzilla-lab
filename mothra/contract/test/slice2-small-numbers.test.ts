// The simple rule (masking-optional D6) on the two views of slice 2 and on the frozen figures of a sheet of hypothesis 2. Synthetic rows only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat } from "../src/chargeur.ts";
import { appliquerRegle, masquerCorps } from "../src/regle-petits-nombres.ts";

const CONTRACT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));
const view = (name: string) => CONTRACT.views.find((v) => v.name === name)!;
const value = (n: number) => ({ state: "value" as const, value: n });
const masked = { state: "masked" as const, threshold: 5 };

test("backlog age view: ages rest on items, the share on the count over a year and on items", () => {
  const row = (items: number, over: number) => ({ team: "team-a", kind: "backlog", quarter_start: "2026-07-01", items, age_mean_days: 420, age_median_days: 400, items_over_year: over, share_percent: 50 });
  const [shown, few, small] = appliquerRegle(view("v_team_backlog_age"), [row(10, 5), row(10, 4), row(4, 4)], 5);
  assert.deepEqual([shown.age_mean_days, shown.share_percent], [value(420), value(50)]);
  assert.deepEqual([few.age_median_days, few.share_percent], [value(400), masked]);
  assert.deepEqual([small.age_mean_days, small.share_percent], [masked, masked]);
});

test("team unplanned view: the share rests on unplanned and done; the coverage has no count and stays masked", () => {
  const row = (unplanned: number) => ({ team: null, quarter_start: "2026-07-01", done: 100, unplanned, share_percent: 10, coverage_percent: 75 });
  const [shown, small] = appliquerRegle(view("v_team_unplanned_share"), [row(10), row(4)], 5);
  assert.deepEqual([shown.share_percent, small.share_percent], [value(10), masked]);
  assert.deepEqual(shown.coverage_percent, masked);
});

test("a share of 0 or 100 and its count are masked at the read with masking on, shown with it off", () => {
  for (const [share, count] of [[0, 0], [100, 10]]) {
    const row = { team: "team-a", quarter_start: "2026-07-01", done: 10, unplanned: count, share_percent: share, coverage_percent: null };
    const [on] = appliquerRegle(view("v_team_unplanned_share"), [row], 5);
    assert.deepEqual([on.unplanned, on.share_percent, on.done], [masked, masked, value(10)]);
    const [off] = appliquerRegle(view("v_team_unplanned_share"), [row], null);
    assert.deepEqual([off.unplanned, off.share_percent], [value(count), value(share)]);
  }
});

test("frozen backlog figures: masked at reading on their counts, a zero or full share with them", () => {
  const body = (items: number, over: number, share: number) => ({
    method: { coverage: value(items) },
    explanations: [],
    backlog: { quarter: "2026-Q3", ageMeanDays: value(420), ageMedianDays: value(400), items: value(items), itemsOverYear: value(over), sharePercent: value(share) },
  });
  const read = (items: number, over: number, share: number) => masquerCorps(body(items, over, share) as unknown as Parameters<typeof masquerCorps>[0], 5).backlog!;
  assert.deepEqual(read(10, 5, 50), body(10, 5, 50).backlog);
  for (const [items, over, share] of [[10, 4, 40], [10, 10, 100]]) {
    const got = read(items, over, share);
    assert.deepEqual([got.itemsOverYear, got.sharePercent, got.ageMeanDays, got.ageMedianDays], [masked, masked, masked, masked]);
    assert.deepEqual(got.items, value(items));
  }
  assert.deepEqual(read(4, 4, 100).items, masked);
});

test("coverage of the defects' team field: judged on its two counts, masked without one of them", () => {
  const read = (done: number | undefined, withTeam: number | undefined, coverage: number | null, threshold: number | null = 5) => {
    const row = { team: null, quarter_start: "2026-07-01", done: 100, unplanned: 10, share_percent: 10, coverage_percent: coverage, ...(done === undefined ? {} : { defects_done: done }), ...(withTeam === undefined ? {} : { defects_with_team: withTeam }) };
    const [got] = appliquerRegle(view("v_team_unplanned_share"), [row], threshold);
    return [got.defects_done, got.defects_with_team, got.coverage_percent];
  };
  assert.deepEqual(read(8, 6, 75), [value(8), value(6), value(75)]);
  assert.deepEqual(read(8, 4, 50), [value(8), masked, masked]);
  for (const [withTeam, coverage] of [[0, 0], [8, 100]]) {
    assert.deepEqual(read(8, withTeam, coverage), [value(8), masked, masked]);
    assert.deepEqual(read(8, withTeam, coverage, null), [value(8), value(withTeam), value(coverage)]);
  }
  assert.deepEqual(read(undefined, 6, 75)[2], masked);
  assert.deepEqual(read(8, undefined, 75)[2], masked);
  assert.deepEqual(read(0, 0, null)[2], { state: "no_data" });
});
