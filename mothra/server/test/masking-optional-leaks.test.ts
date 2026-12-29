// masking-optional D16 point 2 and D15, blockers P1 to P4 of the review of the branch, written first by the tester agent: the decision rests on the
// numbers sent alone, never on the real value of a hidden term. Each test gives a hidden number every value it may take and expects one answer.
// Storage and view doubles, invented figures, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { identifiantEquipe as sheetIdentifier } from "@mothra/contract/equipe";

import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import type { Setting } from "./small-numbers-aide.ts";

import { DATE, SCOPE, sheetViews } from "./small-numbers-aide.ts";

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

// WIP cycle time: a month with `few` finished items hides its median and so its pair.
function cycleRows(few: number[], noMedian: number[] = []): Record<string, LigneBase[]> {
  return {
    v_wip_age_monthly: ENDS.map((month_end, i) => ({ month_end, wip_n: 40 + i, start_unknown_n: 6 })),
    v_wip_cycle_time_monthly: ENDS.map((month_end, i) => ({ month_end, finished_n: few.includes(i) ? 3 : 25, median_cycle_days: noMedian.includes(i) ? null : 20 + i, p85_cycle_days: 40 })),
  };
}


const HIDDEN = [0, 1, 2, 3, 4];

// The part of the answer that speaks of the verdict: the verdict and every list of codes.
const said = (body: Body): string => JSON.stringify(Object.entries(body).filter(([key]) => key === "verdict" || /reasons$|Reasons$|Findings$/.test(key)));
function assertOneAnswer(answers: Body[], values: readonly unknown[]): void {
  assert.deepEqual(answers.map(said), answers.map(() => said(answers[0]!)), "one answer for the hidden values " + JSON.stringify(values));
}

// ---- P1, the coverage reason gives the masked count of unknown starts back ---------------------------------------------------------------
// 12 in progress at the last month end: 4 unknown starts give a coverage of 75 %, under the 80 % of the threshold; 0 to 3 do not.
function lastEnd(rows: Record<string, LigneBase[]>, patch: LigneBase): Record<string, LigneBase[]> {
  const ends = rows.v_wip_age_monthly!;
  return { ...rows, v_wip_age_monthly: ends.map((row, i) => (i === ends.length - 1 ? { ...row, ...patch } : row)) };
}

for (const [kind, rows] of [["wip_age", () => ageRows([19, 21])], ["wip_cycle_time", () => cycleRows([])]] as const) {
  test("P1, " + kind + ": the coverage reason never tells the masked count of unknown starts", async () => {
    const answers: Body[] = [];
    for (const unknown of HIDDEN) answers.push(await compute(kind, lastEnd(rows(), { wip_n: 12, start_unknown_n: unknown }), 5, "product"));
    assertOneAnswer(answers, HIDDEN);
    assert.deepEqual(answers.map((a) => a.verdict), HIDDEN.map(() => "masked"));
    assert.ok(!said(answers[4]!).includes("start_coverage_too_low"));
  });
}

// ---- P2, "masked" on a real lack tells that the hidden number is 0 --------------------------------------------------------------------------
// Five month ends, under the six a trend needs: the lack is real whatever the hidden count is.
const fiveEnds = (rows: Record<string, LigneBase[]>): Record<string, LigneBase[]> => ({
  ...rows,
  v_wip_age_monthly: rows.v_wip_age_monthly!.slice(0, 5),
  ...(rows.v_wip_cycle_time_monthly === undefined ? {} : { v_wip_cycle_time_monthly: rows.v_wip_cycle_time_monthly.slice(0, 5) }),
});

for (const [kind, column, rows] of [
  ["wip_age", "start_unknown_n", () => ageRows([19, 21])],
  ["wip_age", "wip_n", () => ageRows([19, 21])],
  ["wip_cycle_time", "start_unknown_n", () => cycleRows([])],
  ["wip_cycle_time", "wip_n", () => cycleRows([])],
] as const) {
  test("P2, " + kind + ", masked " + column + ": a real lack of month ends stays insufficient_data for 0 to 4", async () => {
    const answers: Body[] = [];
    for (const hidden of HIDDEN) answers.push(await compute(kind, lastEnd(fiveEnds(rows()), { [column]: hidden }), 5, "product"));
    assertOneAnswer(answers, HIDDEN);
    assert.deepEqual([answers[0]!.verdict, answers[0]!.reasons], ["insufficient_data", ["insufficient_sample"]]);
  });
}

// ---- P3, the upper bound: "masked" when only the size minus one term reaches the size ------------------------------------------------------
// Hypothesis 1, sample size of 10: the quarters given, no row for the others, the year their sum, no old item.
function shortYear(quarters: number[], itemsOld = 0, leadCounts = quarters): Record<string, LigneBase[]> {
  const rows = leadRows([quarters[0] ?? 0, quarters[1] ?? 0, quarters[2] ?? 0], quarters.reduce((a, b) => a + b, 0));
  const all = rows.v_team_lead_time_throughput!;
  const year = all.length - 1;
  rows.v_team_lead_time_throughput = all
    .map((row, i) => ({ ...row, items_lt: i === year ? leadCounts.reduce((a, b) => a + b, 0) : (leadCounts[i] ?? 0), items_old: i === year || i === 0 ? itemsOld : 0 }))
    .filter((_, i) => i === year || i < quarters.length);
  return rows;
}

test("P3, hypothesis 1: quarters of 6 and of a masked term, the answer is the same for 0 to 4", async () => {
  const answers: Body[] = [];
  for (const hidden of HIDDEN) answers.push(await compute("lead_cycle_h1", shortYear([6, hidden]), 5));
  assertOneAnswer(answers, HIDDEN);
  assert.equal(answers[0]!.verdict, "masked");
});

test("P3, hypothesis 1: two masked terms at the number 4, the answer is the same for every pair", async () => {
  const pairs = [0, 1, 2, 3].flatMap((a) => [0, 1, 2, 3].map((b) => [a, b] as const));
  const answers: Body[] = [];
  for (const [a, b] of pairs) answers.push(await compute("lead_cycle_h1", shortYear([4, a, b]), 4));
  assertOneAnswer(answers, pairs);
  assert.equal(answers[0]!.verdict, "masked");
});

test("P3, WIP age: 16 finished shown and a masked week, sample size of 20, the answer is the same for 0 to 4", async () => {
  const answers: Body[] = [];
  for (const hidden of HIDDEN) answers.push(await compute("wip_age", ageRows([16, hidden]), 5, "product"));
  assertOneAnswer(answers, HIDDEN);
  assert.equal(answers[0]!.verdict, "masked");
});

// ---- P4, the verdict of hypothesis 1 gives the old items back ------------------------------------------------------------------------------
for (const [count, quarters, lead] of [[10, [5, 5], [5, 5]], [13, [7, 6], [10, 10]]] as const) {
  test("P4, hypothesis 1, a shown cycle time count of " + count + " for the year: the answer is the same for 0 to 4 old items", async () => {
    const answers: Body[] = [];
    for (const old of HIDDEN) answers.push(await compute("lead_cycle_h1", shortYear([...quarters], old, [...lead]), 5));
    assertOneAnswer(answers, HIDDEN);
    assert.equal(answers[0]!.verdict, "masked");
  });
}

// ---- Question Q1 of the review, NOT DECIDED (the author's): the year cell of hypothesis 1. Written in the most protective direction: the same
// cell, masked, whatever the masked old items are. To be revisited if the author answers otherwise.
test("Q1 (pending the author), hypothesis 1: with a shown count of 8, the year cell is masked for 0 to 4 old items", async () => {
  type Year = { chart: { pooledYear: { lead: { state: string }; cycle: { state: string } } } };
  const cells: unknown[] = [];
  for (const old of HIDDEN) {
    const body = (await compute("lead_cycle_h1", shortYear([8], old), 5)) as unknown as Year;
    cells.push([body.chart.pooledYear.lead.state, body.chart.pooledYear.cycle.state]);
  }
  assert.deepEqual(cells, HIDDEN.map(() => ["masked", "masked"]));
});

// ---- B1 (second review), a real lack stays said when the old items are shown ----------------------------------------------------------------
// Sample size of 10, 12 old items shown, cycle time count of 20: the size without them is 8, readable on the cells sent.
test("B1, hypothesis 1: 12 old items shown and 8 items left, under the size of 10, is insufficient_sample, not masked", async () => {
  const rows = leadRows([7, 7, 6], 20);
  rows.v_team_lead_time_throughput = rows.v_team_lead_time_throughput!.map((row, i) => ({ ...row, items_lt: i === 3 ? 30 : 10, items_old: [6, 6, 0, 12][i]! }));
  const body = await compute("lead_cycle_h1", rows, 5);
  assert.deepEqual(body.method?.coverage, { state: "value", value: 20 }, "control: the count of the year is shown");
  assert.deepEqual([body.verdict, body.h1Reasons], ["insufficient_sample", ["median_insufficient_sample"]]);
});

// ---- B2 (second review), the smallest size is the number of the setting minus one ------------------------------------------------------------
// Number 11, median size 10: the count is masked from 0 to 10, and 10 alone reaches the size.
const UP_TO_TEN = Array.from({ length: 11 }, (_, n) => n);

test("B2, backlog: 0 to 10 items at the number 11, median size 10, the answer is the same", async () => {
  const answers: Body[] = [];
  for (const items of UP_TO_TEN) {
    const over = Math.floor(items / 2);
    const rows = {
      v_team_backlog_age: QUARTERS.map((quarter_start) => ({
        team: "team-a", kind: "backlog", quarter_start, items, items_over_year: over,
        age_mean_days: items === 0 ? null : 420, age_median_days: items === 0 ? null : 400, share_percent: items === 0 ? null : (100 * over) / items,
      })),
    };
    answers.push(await compute("backlog_h2", rows, 11));
  }
  assertOneAnswer(answers, UP_TO_TEN);
  assert.equal(answers[10]!.verdict, "masked");
});

test("B2, hypothesis 5: a judged quarter of 0 to 10 items at the number 11, both sizes 10, the answer is the same", async () => {
  const answers: Body[] = [];
  for (const items of UP_TO_TEN) {
    const views = Object.fromEntries([...sheetViews().rows]);
    views.v_team_lead_time_throughput = views.v_team_lead_time_throughput!.map((row) => {
      if (row.quarter_start === QUARTERS[2]) {
        const empty = items === 0 ? Object.fromEntries(Object.keys(row).filter((k) => k.includes("_days")).map((k) => [k, null])) : {};
        return { ...row, items_lt: items, items_ct: items, ...empty };
      }
      return row.period === "pooled_year" ? { ...row, items_lt: 60 + items, items_ct: 60 + items } : row;
    });
    answers.push(await compute("lead_cycle_h5", views, 11, SCOPE, { sample_median_min_items: 10, sample_p85_min_items: 10 }));
  }
  assertOneAnswer(answers, UP_TO_TEN);
  assert.equal(answers[10]!.verdict, "masked");
});
