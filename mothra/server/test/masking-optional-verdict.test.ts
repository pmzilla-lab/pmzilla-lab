// masking-optional, task 7.6 (D16), written first by the tester agent: the verdict `masked` when masking alone keeps a verdict from being given,
// `insufficient_sample` or `insufficient_data` kept for a real lack. Through the service layer and the routes, storage and view doubles,
// invented figures, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { compositionConviction } from "@mothra/contract/composition";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { identifiantEquipe as sheetIdentifier } from "@mothra/contract/equipe";

import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { AUTHOR, DATE, REVIEWER, SCOPE, call, mount, sheetViews, storageWithThresholds } from "./small-numbers-aide.ts";
import type { Setting } from "./small-numbers-aide.ts";

const ON = { enabled: true, threshold: 5 };
const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const THRESHOLDS: Array<[string, number]> = [
  ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["defects_team_coverage_min", 80],
  ["wip_inflow_ratio_min", 1.2], ["wip_inflow_ratio_balance_max", 1.1], ["wip_age_rise_min", 20], ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5], ["wip_start_coverage_min", 80], ["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1],
  ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6],
];

type Body = { verdict: string; reasons?: string[]; h1Reasons?: string[]; method?: { coverage?: unknown } };

async function compute(chart: string, rows: Record<string, LigneBase[]>, threshold: number | null, scope = SCOPE, sizes: Record<string, number> = {}): Promise<Body> {
  const store = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await store.ajouterSeuil({ code, value: sizes[code] ?? value, setOn: "2026-10-01", setBy: "author-1", setByRole: "author" });
  const access: AccesVues = { lireVue: async (view: Vue) => rows[view.name] ?? [] };
  const service = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => threshold, depot: store, identifiantEquipe: sheetIdentifier, mode: { jeu: "synthetic" } });
  return (await service.calculerCorps({ id: "s1", chart, scope, dataDate: DATE })) as unknown as Body;
}
// Hypothesis 1: the items of each quarter and of the pooled year, lead median 25 and cycle median 10 (not settled when readable).
function leadRows(counts: [number, number, number], pooled: number): Record<string, LigneBase[]> {
  const row = (start: string | null, n: number): LigneBase => ({
    team: "team-a", period: start === null ? "pooled_year" : "quarter", quarter_start: start, throughput: 30, items_lt: n, items_ct: n, items_old: 0,
    items_without_commitment: 0, lead_median_days: 25, lead_p85_days: 50, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 25, lead_p85_days_excl_old: 50, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const rows = Object.fromEntries([...sheetViews().rows]);
  rows.v_team_lead_time_throughput = [...QUARTERS.map((d, i) => row(d, counts[i]!)), row(null, pooled)];
  return rows;
}

test("Verdict impossible because of masking: hypothesis 1 with 12, 9 and 3 items is masked, the answer holds no hidden number nor verdict", async () => {
  const off = await compute("lead_cycle_h1", leadRows([12, 9, 3], 24), null);
  assert.equal(off.verdict, "not_settled", "control: with masking off the data give a verdict");
  const on = await compute("lead_cycle_h1", leadRows([12, 9, 3], 24), 5);
  assert.equal(on.verdict, "masked");
  assert.deepEqual(on.h1Reasons, ["median_masked"]);
  // The thresholds of the method are settings, not numbers of the team (h1_upper is 3).
  const sent = JSON.stringify(on, (key, v: unknown) => (key === "thresholds" ? undefined : v));
  assert.doesNotMatch(sent, /not_settled|h1_median|"(value|items)":(3|24)\b/);
  assert.equal(compositionConviction(on as never).state, "masked");
});

test("Real lack of data under masking: a pooled year of 4 items stays insufficient_sample, 4 masked", async () => {
  const on = await compute("lead_cycle_h1", leadRows([4, 0, 0], 4), 5);
  assert.equal(on.verdict, "insufficient_sample");
  assert.deepEqual(on.h1Reasons, ["median_insufficient_sample"]);
  assert.doesNotMatch(JSON.stringify(on), /"(value|items)":4\b/);
});

test("Real lack of data with masking off: insufficient_sample, 4 shown", async () => {
  const off = await compute("lead_cycle_h1", leadRows([4, 0, 0], 4), null);
  assert.equal(off.verdict, "insufficient_sample");
  assert.deepEqual(off.method?.coverage, { state: "value", value: 4 });
});

test("Verdict impossible because of masking, hypothesis 5: a judged quarter of 6 items under a threshold of 10", async () => {
  const rows = Object.fromEntries([...sheetViews().rows]);
  // Sample sizes of 5 here: the 6 items are enough to judge, so only masking takes the verdict away.
  const sizes = { sample_median_min_items: 5, sample_p85_min_items: 5 };
  const off = await compute("lead_cycle_h5", rows, null, SCOPE, sizes);
  assert.ok(!["masked", "insufficient_sample", "insufficient_data"].includes(off.verdict), "control: " + off.verdict);
  assert.equal((await compute("lead_cycle_h5", rows, 10, SCOPE, sizes)).verdict, "masked");
});

test("Verdict impossible because of masking, backlog: a masked share over a year gives masked, not insufficient_sample", async () => {
  const rows = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: 7919, age_mean_days: 420, age_median_days: 400, items_over_year: 3, share_percent: 0.04 })),
  };
  const off = await compute("backlog_h2", rows, null);
  assert.ok(off.verdict !== "insufficient_sample" && off.verdict !== "masked", "control: " + off.verdict);
  assert.equal((await compute("backlog_h2", rows, 5)).verdict, "masked");
});

// WIP-age: two weeks and their pooled year, nine month ends.
const ENDS = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"];
function ageRows(finished: [number, number]): Record<string, LigneBase[]> {
  const week = (name: string, started_n: number, finished_n: number, abandoned_n: number) => ({ week: name, started_n, finished_n, abandoned_n });
  return {
    v_wip_flow_weekly: [week("2026-W38", 20, finished[0], 6), week("2026-W39", 20, finished[1], 6), week("pooled_year", 40, finished[0] + finished[1], 12)],
    v_wip_age_monthly: ENDS.map((month_end) => ({ month_end, wip_n: 40, atypical_n: 6, dormant_n: 6, start_unknown_n: 6, defects_wip_n: 6, median_age_days: 30, p85_age_days: 50, median_age_without_atypical_days: 28 })),
    v_wip_cycle_time_reference: [{ period: "pooled_year", p85_cycle_days: 40 }],
  };
}

test("Verdict impossible because of masking, WIP age: a masked weekly total gives masked with masked_totals", async () => {
  const off = await compute("wip_age", ageRows([3, 40]), null, "product");
  assert.ok(off.verdict !== "insufficient_data" && off.verdict !== "masked", "control: " + off.verdict);
  const on = await compute("wip_age", ageRows([3, 40]), 5, "product");
  assert.equal(on.verdict, "masked");
  assert.deepEqual(on.reasons, ["masked_totals"]);
});

test("Real lack of data that would give a masked number back: 19 shown and a masked week of 0, then 3, are both masked, without insufficient_sample", async () => {
  for (const hidden of [0, 3]) {
    const on = await compute("wip_age", ageRows([19, hidden]), 5, "product");
    assert.equal(on.verdict, "masked", "hidden " + hidden);
    assert.ok(!(on.reasons ?? []).includes("insufficient_sample"), "hidden " + hidden);
  }
});

// WIP cycle time: a month with `few` finished items hides its median and so its pair.
function cycleRows(few: number[], noMedian: number[] = []): Record<string, LigneBase[]> {
  return {
    v_wip_age_monthly: ENDS.map((month_end, i) => ({ month_end, wip_n: 40 + i, start_unknown_n: 6 })),
    v_wip_cycle_time_monthly: ENDS.map((month_end, i) => ({ month_end, finished_n: few.includes(i) ? 3 : 25, median_cycle_days: noMedian.includes(i) ? null : 20 + i, p85_cycle_days: 40 })),
  };
}

test("Too few visible terms because of masking: 8 pairs without masking, 5 visible with it, is masked", async () => {
  assert.notEqual((await compute("wip_cycle_time", cycleRows([1, 2, 3]), null, "product")).verdict, "insufficient_data");
  const on = await compute("wip_cycle_time", cycleRows([1, 2, 3]), 5, "product");
  assert.equal(on.verdict, "masked");
  assert.ok(!(on.reasons ?? []).includes("insufficient_sample"), JSON.stringify(on.reasons));
});

test("Too few terms without masking too: 5 pairs stay insufficient_data with insufficient_sample", async () => {
  const on = await compute("wip_cycle_time", cycleRows([], [1, 2, 3]), 5, "product");
  assert.deepEqual([on.verdict, on.reasons], ["insufficient_data", ["insufficient_sample"]]);
});

async function publish(setting: Setting | null) {
  const storage = await storageWithThresholds(setting);
  const text = { text: "Stored text.", lang: "en" as const };
  const create = () => storage.creer({ chart: "lead_cycle_h5" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR, managementQuestion: "predictability", effect: text, cause: text });
  const id = await create();
  const { app } = mount(storage, sheetViews());
  assert.equal((await call(app, "POST", "/api/sheets/" + id + "/review", REVIEWER, { managementQuestion: "predictability", effect: text, cause: text })).status, 200);
  const published = await call(app, "POST", "/api/sheets/" + id + "/publish", AUTHOR);
  assert.equal(published.status, 200, published.raw);
  return { app, storage, id, create };
}

test("Verdict stored while masking is on: still masked once masking is off, a new sheet gets its verdict", async () => {
  const { app, storage, id, create } = await publish({ enabled: true, threshold: 10 });
  assert.equal((storage.fiches.get(id)!.published!.content as { verdict: string }).verdict, "masked");
  storage.setting = { enabled: false, threshold: 10 };
  assert.equal((await call(app, "GET", "/api/sheets/" + id)).body.verdict, "masked");
  const fresh = await call(app, "GET", "/api/sheets/" + (await create()));
  assert.equal(fresh.status, 200, fresh.raw);
  assert.notEqual(fresh.body.verdict, "masked");
  await app.close();
});

test("Text and way to the setting, server side: a sheet with the verdict masked is served, not refused by the answer schema", async () => {
  const storage = await storageWithThresholds(ON);
  const id = await storage.creer({ chart: "lead_cycle_h1" as never, scope: SCOPE, dataDate: DATE, createdBy: AUTHOR });
  const views = sheetViews();
  views.rows = new Map(Object.entries(leadRows([12, 9, 3], 24)));
  const { app } = mount(storage, views);
  const r = await call(app, "GET", "/api/sheets/" + id);
  await app.close();
  assert.equal(r.status, 200, r.raw);
  assert.equal(r.body.verdict, "masked", r.raw);
});
