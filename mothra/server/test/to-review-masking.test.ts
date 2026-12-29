// R-814, end-of-slice review of slice 2, finding B1 (design D8; spec mothra-home: a sheet is listed when its verdict would change with today's data).
// Changing the small numbers setting changes no data: it lists no sheet, in either direction. Through the routes and the real service, storage and view
// doubles, invented figures, no database. With the threshold at 10, the judged quarter of 6 items makes the hypothesis 5 verdict `masked`.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ADMIN, AUTHOR, DATE, REVIEWER, ROUTE, SCOPE, Storage, Views, call, mount, sheetViews, storageWithThresholds } from "./small-numbers-aide.ts";
import type { Setting } from "./small-numbers-aide.ts";
import { readContent } from "./review-read.ts";

const OFF = { enabled: false, threshold: 10 };
const ON = { enabled: true, threshold: 10 };

async function publishThenSwitch(atPublication: Setting, after: Setting) {
  const storage = await storageWithThresholds(atPublication);
  const { app } = mount(storage, sheetViews());
  const created = await call(app, "POST", "/api/sheets", AUTHOR, { chart: "lead_cycle_h5", scope: SCOPE, dataDate: DATE, managementQuestion: "predictability", effect: { text: "E.", lang: "en" }, cause: { text: "C.", lang: "en" } });
  const id = created.body.id as string;
  assert.ok(id, created.raw);
  assert.equal((await call(app, "POST", "/api/sheets/" + id + "/review", REVIEWER, readContent("E.", "C."))).status, 200);
  assert.equal((await call(app, "POST", "/api/sheets/" + id + "/publish", AUTHOR)).status, 200);
  const frozen = String((storage.fiches.get(id)!.published!.content as { verdict: string }).verdict);
  const listed = async () => {
    const r = await call(app, "GET", "/api/sheets/to-review", AUTHOR);
    assert.equal(r.status, 200, r.raw);
    return r.body.sheets as unknown[];
  };
  assert.deepEqual(await listed(), [], "control: same data and same setting list nothing");
  assert.equal((await call(app, "PUT", ROUTE, ADMIN, after)).status, 200);
  return { frozen, listed };
}

test("masking turned on after the publication: same data, the list stays empty", async () => {
  const { frozen, listed } = await publishThenSwitch(OFF, ON);
  assert.notEqual(frozen, "masked", "control: published with a verdict shown");
  assert.deepEqual(await listed(), []);
});

test("masking turned off after the publication: same data, the list stays empty", async () => {
  const { frozen, listed } = await publishThenSwitch(ON, OFF);
  assert.equal(frozen, "masked", "control: published under masking");
  assert.deepEqual(await listed(), []);
});

// B1 bis (review before push): for wip_cycle_time and wip_age the verdict is judged on the visible months alone, so masking can change it without ever
// reading `masked`. Same data, the list stays empty, in both directions. Both verdicts are checked first: they differ and neither is `masked`.
const MONTH_ENDS = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"];

// Eight pairs (work in progress at a month end, median cycle time of the next): rho -0.17 with all of them. The last two medians rest on 7 finished
// items, under 10: six pairs are left, rho 1. Start known for 143 items of 153 at the last month end.
function cycleViews(): Views {
  const wip = [100, 105, 110, 115, 120, 125, 130, 135, 143];
  const median = [10, 10, 11, 12, 13, 14, 15, 3, 2];
  const views = new Views();
  views.rows.set("v_wip_age_monthly", MONTH_ENDS.map((month_end, i) => ({ month_end, wip_n: wip[i]!, start_unknown_n: 10 })));
  views.rows.set("v_wip_cycle_time_monthly", MONTH_ENDS.map((month_end, i) => ({ month_end, finished_n: i < 7 ? 30 : 7, median_cycle_days: median[i]!, p85_cycle_days: 40 })));
  return views;
}

// A flow in balance. Eight month ends: with all of them the median age falls from 50 to 30 days; the first two rest on 8 items in progress, under 10,
// and the six left rise from 20 to 30.
function ageViews(): Views {
  const views = new Views();
  const median = [50, 50, 20, 22, 24, 26, 28, 30];
  views.rows.set("v_wip_flow_weekly", [{ week: "pooled_year", started_n: 25, finished_n: 25, abandoned_n: 10, defects_started_n: 10, defects_finished_n: 10, defects_abandoned_n: 10 }]);
  views.rows.set("v_wip_age_monthly", median.map((days, i) => ({
    month_end: MONTH_ENDS[i + 1]!, wip_n: i < 2 ? 8 : 90, atypical_n: i < 2 ? 0 : 10, dormant_n: 10, start_unknown_n: 10, defects_wip_n: 10,
    median_age_days: days, p85_age_days: days + 10, median_age_without_atypical_days: days,
  })));
  views.rows.set("v_wip_cycle_time_reference", [{ period: "pooled_year", p85_cycle_days: 40 }]);
  return views;
}

const KINDS: Array<{ chart: string; views: () => Views; thresholds: Array<[string, number]>; off: string; on: string }> = [
  {
    chart: "wip_cycle_time", views: cycleViews, off: "contradicted", on: "inconclusive",
    thresholds: [["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]],
  },
  {
    chart: "wip_age", views: ageViews, off: "contradicted", on: "inconclusive",
    thresholds: [["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6], ["wip_age_trend_rank_min", 0.5], ["sample_p85_min_items", 20], ["wip_start_coverage_min", 80]],
  },
];

for (const kind of KINDS) {
  for (const [direction, before, after] of [["on", OFF, ON], ["off", ON, OFF]] as const) {
    test(`${kind.chart}, masking turned ${direction} after the publication: same data, a different verdict that is not masked, the list stays empty`, async () => {
      const storage = new Storage(before);
      for (const [code, value] of kind.thresholds) await storage.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
      const { app } = mount(storage, kind.views());
      const draft = async () => {
        const created = await call(app, "POST", "/api/sheets", AUTHOR, { chart: kind.chart, scope: "product", dataDate: DATE, managementQuestion: "predictability", effect: { text: "E.", lang: "en" }, cause: { text: "C.", lang: "en" } });
        assert.ok(created.body.id ?? [...storage.fiches.keys()].at(-1), created.raw);
        return [...storage.fiches.keys()].at(-1)!;
      };
      const id = await draft();
      assert.equal((await call(app, "POST", "/api/sheets/" + id + "/review", REVIEWER, readContent("E.", "C."))).status, 200);
      assert.equal((await call(app, "POST", "/api/sheets/" + id + "/publish", AUTHOR)).status, 200);
      const listed = async () => {
        const r = await call(app, "GET", "/api/sheets/to-review", AUTHOR);
        assert.equal(r.status, 200, r.raw);
        return r.body.sheets as unknown[];
      };
      assert.deepEqual(await listed(), [], "control: same data and same setting list nothing");
      assert.equal((await call(app, "PUT", ROUTE, ADMIN, after)).status, 200);

      const atPublication = (storage.fiches.get(id)!.published!.content as { verdict: string }).verdict;
      const today = await call(app, "GET", "/api/sheets/" + (await draft()), AUTHOR);
      assert.equal(today.status, 200, today.raw);
      assert.equal(atPublication, before.enabled ? kind.on : kind.off, "control: verdict at publication");
      assert.equal(today.body.verdict, after.enabled ? kind.on : kind.off, "control: verdict under the new setting");

      assert.deepEqual(await listed(), []);
    });
  }
}
