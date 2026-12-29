// The small numbers rule on the month-end views of WIP-age, on the totals of a view and on frozen bodies (masking-optional D14, D15, tasks 7.3, 7.4
// and 7.5). Written by the tester before the code. Synthetic rows only.
// Assumptions not settled by the design (one place each to correct, never weaken a test): regle-petits-nombres.ts exports `TOTALS`, keyed by view name,
// with an entry (possibly empty) for every view of the contract; the masked label of a frozen fingerprint is the string "masked".
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat } from "../src/chargeur.ts";
import { corpsAgeTravailEnCours } from "../src/corps-age-travail-en-cours.ts";
import { fiche } from "./fiche-de-vues.ts";
import * as rule from "../src/regle-petits-nombres.ts";

const { appliquerRegle, masquerCorps } = rule;
const CONTRACT = chargerContrat(new URL("../../../contrats/vues.json", import.meta.url));
const view = (name: string) => CONTRACT.views.find((v) => v.name === name)!;
const value = (n: number) => ({ state: "value" as const, value: n });
const masked = { state: "masked" as const, threshold: 5 };
const read = (name: string, rows: Record<string, number | string | null>[], threshold: number | null = 5) => appliquerRegle(view(name), rows, threshold) as any[];
const frozen = (body: unknown, threshold: number | null = 5) => masquerCorps(body as Parameters<typeof masquerCorps>[0], threshold) as any;

// ---- 7.3, the month-end views ------------------------------------------------------------------------------------------------------------
const month = (wip: number, atypical: number) => ({
  month_end: "2026-09-30", wip_n: wip, atypical_n: atypical, dormant_n: 6, start_unknown_n: 6, defects_wip_n: 6,
  median_age_days: 40, p85_age_days: 90, median_age_without_atypical_days: 33,
});

test("Neighbour stays visible: 10 in progress and 0 atypical, the 0 is masked, 10 and the median without the atypical items are shown", () => {
  const [row] = read("v_wip_age_monthly", [month(10, 0)]);
  assert.deepEqual([row.atypical_n, row.wip_n, row.median_age_days, row.p85_age_days, row.median_age_without_atypical_days], [masked, value(10), value(40), value(90), value(33)]);
});

test("month-end view: the median without the atypical items rests on the items in progress minus the atypical ones", () => {
  const [row] = read("v_wip_age_monthly", [month(12, 9)]);
  assert.deepEqual([row.wip_n, row.atypical_n, row.median_age_days, row.median_age_without_atypical_days], [value(12), value(9), value(40), masked]);
});

test("month-end view: the reference P85 has no count and is shown, even at the highest number", () => {
  for (const threshold of [5, 20]) assert.deepEqual(read("v_wip_cycle_time_reference", [{ period: "pooled_year", p85_cycle_days: 21 }], threshold)[0].p85_cycle_days, value(21));
});

// ---- 7.4, totals of a view ---------------------------------------------------------------------------------------------------------------
const flowTime = (period: "quarter" | "pooled_year", quarter: string | null, ct: number, lt = ct) => ({
  team: "team-a", period, quarter_start: quarter, throughput: 30, items_lt: lt, items_ct: ct, items_old: 0, items_without_commitment: lt - ct,
  lead_median_days: 15, lead_p85_days: 30, cycle_median_days: 10, cycle_p85_days: 20,
  lead_median_days_excl_old: 15, lead_p85_days_excl_old: 30, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
});
const year = (cts: number[], total: number) => [...cts.map((n, i) => flowTime("quarter", "2026-0" + (i * 3 + 1) + "-01", n)), flowTime("pooled_year", null, total)];

test("Year with a small quarter: the small quarter and the pooled year are masked with their statistics, the others are shown", () => {
  const [q1, q2, q3, pooled] = read("v_team_lead_time_throughput", year([12, 9, 3], 24));
  assert.deepEqual([q1.items_ct, q2.items_ct, q1.cycle_median_days, q2.cycle_median_days], [value(12), value(9), value(10), value(10)]);
  assert.deepEqual([q3.items_ct, q3.cycle_median_days, q3.cycle_p85_days], [masked, masked, masked]);
  assert.deepEqual([pooled.items_ct, pooled.cycle_median_days, pooled.cycle_p85_days], [masked, masked, masked]);
  assert.deepEqual(q3.throughput, masked, "a throughput is masked with the cycle time count of its row");
});

test("Year with a small week: the started count of the week and of the year are masked, the finished count of the year is shown", () => {
  const week = (name: string, started: number, finished: number) => ({ week: name, started_n: started, finished_n: finished, abandoned_n: 6, defects_started_n: 6, defects_finished_n: 6, defects_abandoned_n: 6 });
  const rows = Array.from({ length: 52 }, (_, i) => week("w" + i, i === 7 ? 2 : 9, 9));
  const got = read("v_wip_flow_weekly", [...rows, week("pooled_year", 461, 468)]);
  const pooled = got[52];
  assert.deepEqual([got[7].started_n, pooled.started_n, pooled.finished_n], [masked, masked, value(468)]);
  assert.deepEqual(got.slice(0, 52).filter((_, i) => i !== 7).map((r) => r.started_n), Array(51).fill(value(9)));
});

const inout = (team: string, created: number, type: "story" | "defect" = "story") => ({ team, quarter_start: "2026-07-01", type_group: type, created, done: 30 });

test("Product with a small team: the small count and the product total are masked, the other team is shown", () => {
  const [small, big, , product] = read("v_team_flow_inout", [inout("team-a", 4), inout("team-b", 20), inout("(sans équipe)", 6), inout("(produit)", 30)]);
  assert.deepEqual([small.created, big.created, product.created], [masked, value(20), masked]);
});

test("Items without a team given back by subtraction: the product total is masked", () => {
  const [a, b, none, product] = read("v_team_flow_inout", [inout("team-a", 20), inout("team-b", 10), inout("(sans équipe)", 3), inout("(produit)", 33)]);
  assert.deepEqual([a.created, b.created, none.created, product.created], [value(20), value(10), masked, masked]);
});

test("Defects of the product: the product row follows its own value", () => {
  const [, , product] = read("v_team_flow_inout", [inout("team-a", 2, "defect"), inout("team-b", 9, "defect"), inout("(produit)", 11, "defect")]);
  assert.deepEqual(product.created, value(11));
});

test("Total that is itself a term: the lead time count that gives back the items without commitment is masked, then the year", () => {
  const rows = [flowTime("quarter", "2026-01-01", 8, 10), flowTime("quarter", "2026-04-01", 20), flowTime("quarter", "2026-07-01", 14), flowTime("pooled_year", null, 42, 44)];
  const got = read("v_team_lead_time_throughput", rows);
  for (const row of [got[0], got[3]]) assert.deepEqual([row.items_lt, row.lead_median_days, row.lead_p85_days], [masked, masked, masked]);
  assert.deepEqual(got.map((r) => r.items_ct), [value(8), value(20), value(14), value(42)]);
});

test("More items with a cycle time than with a lead time: the difference is judged in absolute value", () => {
  const row = (ct: number) => ({ ...flowTime("quarter", "2026-01-01", ct, 20), throughput: 40, items_without_commitment: 40 - ct });
  const [under, at] = read("v_team_lead_time_throughput", [row(23), { ...row(25), team: "team-b" }]);
  assert.deepEqual([under.items_lt, under.lead_median_days, under.lead_p85_days, under.items_ct], [masked, masked, masked, value(23)]);
  assert.deepEqual([at.items_lt, at.lead_median_days, at.items_ct], [value(20), value(15), value(25)]);
});

test("No masked term: the pooled year is shown", () => {
  assert.deepEqual(read("v_team_lead_time_throughput", year([12, 9, 7], 28)).map((r) => r.items_ct), [value(12), value(9), value(7), value(28)]);
});

test("Quarter without a row: an absent row is no masked term", () => {
  assert.deepEqual(read("v_team_lead_time_throughput", year([12, 9], 21)).map((r) => r.items_ct), [value(12), value(9), value(21)]);
});

test("Totals with masking off: every count and statistic is shown", () => {
  const got = read("v_team_lead_time_throughput", year([12, 9, 3], 24), null);
  assert.deepEqual(got.map((r) => [r.items_ct, r.cycle_median_days]), [12, 9, 3, 24].map((n) => [value(n), value(10)]));
});

test("View without a declaration: every view of the contract declares its totals or that it has none", () => {
  const declared = (rule as unknown as { TOTALS?: Record<string, unknown> }).TOTALS ?? {};
  assert.deepEqual(CONTRACT.views.map((v) => v.name).filter((name) => !Object.hasOwn(declared, name)), []);
});

// ---- 7.5, frozen bodies ------------------------------------------------------------------------------------------------------------------
const THRESHOLDS: Record<string, number> = {
  wip_inflow_ratio_min: 1.2, wip_inflow_ratio_balance_max: 1.1, wip_age_rise_min: 20, wip_age_month_ends_min: 6,
  wip_age_trend_rank_min: 0.5, sample_p85_min_items: 20, wip_start_coverage_min: 80,
};

// A frozen WIP-age body built by the contract itself with masking off: the first week started 3 items, the month end has 0 atypical item.
function wipAgeBody() {
  const answer = (name: string, rows: unknown[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow_app"] });
  const cells = (row: Record<string, number | string>) => Object.fromEntries(Object.entries(row).map(([k, x]) => [k, typeof x === "number" ? value(x) : x]));
  const week = (name: string, s: number) => cells({ week: name, started_n: s, finished_n: 9, abandoned_n: 6 });
  return corpsAgeTravailEnCours({
    chart: "wip_age", scope: "product", dataDate: "2026-12-14", premiereLecture: "2026-12-12",
    historique: Object.entries(THRESHOLDS).map(([code, v]) => ({ code, value: v, setOn: "2026-12-10" })),
    vue: answer("v_wip_flow_weekly", [week("2026-W40", 3), week("2026-W41", 15), cells({ week: "pooled_year", started_n: 125, finished_n: 100, abandoned_n: 30 })]),
    vueMensuelle: answer("v_wip_age_monthly", [cells({ ...month(10, 0) })]),
    vueReference: answer("v_wip_cycle_time_reference", [cells({ period: "pooled_year", p85_cycle_days: 21 })]),
    empreinte: "e".repeat(64),
  } as unknown as Parameters<typeof corpsAgeTravailEnCours>[0]);
}

test("frozen WIP-age sheet with masking on: it is read, the small numbers masked, the verdict masked", () => {
  const body = wipAgeBody();
  const got = frozen(body);
  const [first, second] = got.inflowOutflow.weeks;
  assert.deepEqual([first.started, first.netFlow, first.runningSum, second.runningSum], [masked, masked, masked, masked]);
  assert.deepEqual([first.finished, second.started], [value(9), value(15)]);
  assert.deepEqual([got.inflowOutflow.pooledYear.started, got.inflowOutflow.pooledYear.finished], [masked, value(100)]);
  const [end] = got.ageSnapshot.monthEnds;
  assert.deepEqual([end.atypical, end.wip, end.medianAge, end.medianAgeWithoutAtypical, got.ageSnapshot.referenceP85], [masked, value(10), value(40), value(33), value(21)]);
  assert.notEqual(body.verdict, "masked", "control: the stored verdict is shown");
  assert.deepEqual([got.verdict, got.verdictHidden], ["masked", "other_masking_setting"]);
  assert.equal(got.fingerprint, "masked");
});

test("frozen WIP-age sheet with masking off: read as stored", () => {
  const body = wipAgeBody();
  assert.deepEqual(frozen(body, null), body);
});

// A frozen lead time body: [lead time count, cycle time count] per quarter, then the pooled year.
function leadBody(quarters: [number, number][], pooled: [number, number]) {
  const stat = (items: number) => ({ state: "value", value: 10, items });
  const point = (quarter: string, [lt, ct]: [number, number]) => ({ quarter, lead: stat(lt), cycle: stat(ct) });
  return {
    method: { coverage: value(100), fingerprint: "f".repeat(64) },
    explanations: [],
    chart: { quarters: quarters.map((q, i) => point("2026-Q" + (i + 1), q)), pooledYear: point("pooled_year", pooled) },
  };
}

test("Total of a sheet frozen before the activation: the small quarter and the pooled year are masked, then shown again with masking off", () => {
  const body = leadBody([[12, 12], [9, 9], [3, 3]], [24, 24]);
  const got = frozen(body).chart;
  assert.deepEqual([got.quarters[2].cycle, got.pooledYear.cycle, got.pooledYear.lead], [masked, masked, masked]);
  assert.deepEqual([got.quarters[0].cycle.value, got.quarters[1].cycle.value], [10, 10]);
  assert.equal(frozen(body).verdict, "masked");
  assert.deepEqual(frozen(body, null), body);
});

test("Counts of a frozen sheet that give a number back: the lead time of the quarter is masked, the cycle time shown, the fingerprint masked", () => {
  const got = frozen(leadBody([[12, 12]], [12, 12]));
  assert.deepEqual(got.chart.quarters[0].lead, masked);
  assert.equal(got.chart.quarters[0].cycle.items, 12);
  assert.equal(got.method.fingerprint, "masked");
  assert.equal(got.verdict, "masked");
});

// R-1111: the count of items of the pooled year of a frozen lead time sheet is a total of the counts of its quarters; 24 - 12 - 9 gives the masked 3 back.
for (const chart of ["lead_cycle_h1", "lead_cycle_h5"] as const) {
  test("Grouped count of a sheet frozen with masking off, " + chart + ": masked with a small quarter, then shown again with masking off", () => {
    const quarter = (n: number) => ({ ltN: n, ctN: n });
    const body = fiche(chart, [quarter(12), quarter(9), quarter(3)], quarter(24));
    const stored = body.chart as any;
    assert.deepEqual([...stored.quarters.map((q: any) => q.items), stored.pooledYear.items], [12, 9, 3, 24].map(value), "control: the body stores the counts");
    const got = frozen(body).chart;
    assert.deepEqual(got.quarters.map((q: any) => q.items), [value(12), value(9), masked]);
    assert.deepEqual([got.pooledYear.items, got.pooledYear.cycle], [masked, masked]);
    assert.deepEqual(frozen(body, null), body);
  });
}
