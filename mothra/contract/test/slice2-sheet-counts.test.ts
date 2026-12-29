// D6 (reading of main, 23/12): a frozen sheet keeps the item counts of capacity, dependencies and the unplanned share (masking-optional, "Masking applies
// to frozen sheets at reading"). Written with masking off, read at 5. Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { corpsBacklog, corpsDepuisVues, identifiantEquipe, scopeFiche } from "../src/index.ts";
import type { EntreeCorps } from "../src/corps-fiche.ts";
import type { ReponseVue } from "../src/reponse.ts";
import { masquerCorps } from "../src/regle-petits-nombres.ts";
import { DEPART_ECHANTILLON, DEPART_H1, DEPART_H5, DEPART_RATTACHEMENT } from "./depart.ts";

const TEAM = "team-a";
const JUDGED = "2026-07-01";
const QUARTERS = ["2026-01-01", "2026-04-01", JUDGED];
const value = (v: number) => ({ state: "value" as const, value: v });
const view = (name: string, rows: Array<Record<string, unknown>>): ReponseVue => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as unknown as ReponseVue;

const thresholds = Object.entries({
  h2_size: 50, h2_size_lower: 30, h2_age: 25, h2_age_lower: 15,
  h1_lower: DEPART_H1.lower, h1_upper: DEPART_H1.upper,
  h5_band: DEPART_H5.band, h5_double_band: DEPART_H5.doubleBand, h5_run_rises: DEPART_H5.runRises,
  h5_run_min_cumulative_rise: DEPART_H5.runMinCumulativeRise, h5_floor: DEPART_H5.floor, h5_low_floor: DEPART_H5.lowFloor,
  attachment_threshold_points: DEPART_RATTACHEMENT.thresholdPoints,
  sample_median_min_items: DEPART_ECHANTILLON.medianMinItems, sample_p85_min_items: DEPART_ECHANTILLON.p85MinItems,
  defects_team_coverage_min: 80,
}).map(([code, v]) => ({ code, value: v, setOn: "2026-10-01" }));

interface Counts {
  ready: number;
  blocked: number;
  unplanned: number;
}
const LARGE: Counts = { ready: 40, blocked: 9, unplanned: 12 };
const SMALL: Counts = { ready: 4, blocked: 4, unplanned: 4 };

// The same row at each of the three quarter ends: hypotheses 1 and 5 read the three, hypothesis 2 the judged one.
const readyView = (n: Counts) => view("v_team_ready_queue", QUARTERS.map((quarter_start) => ({ team: TEAM, quarter_start, ready: value(n.ready) })));
const blockedView = (n: Counts) => view("v_team_blocked_share", QUARTERS.map((quarter_start) => ({ team: TEAM, quarter_start, blocked_n: value(30), blocked: value(n.blocked), share_percent: value((100 * n.blocked) / 30) })));
const unplannedView = (n: Counts) =>
  view("v_team_unplanned_share", QUARTERS.flatMap((quarter_start) => [
    { team: null, quarter_start, done: value(100), unplanned: value(20), share_percent: value(20), coverage_percent: value(90) },
    { team: TEAM, quarter_start, done: value(50), unplanned: value(n.unplanned), share_percent: value(2 * n.unplanned) },
  ]));

const scope = scopeFiche({ kind: "team", team: identifiantEquipe(TEAM) });
const common = { scope, dataDate: "2026-10-05", premiereLecture: null, historique: thresholds, identifiantEquipe, empreinte: "f".repeat(64) };

function backlogSheet(n: Counts) {
  const row = { team: TEAM, kind: "backlog", quarter_start: JUDGED, items: value(80), age_mean_days: value(400), age_median_days: value(390), items_over_year: value(40), share_percent: value(50) };
  // R-1109: the throughput of the judged quarter gives the capacity of hypothesis 2 in weeks of work.
  const leadCycle = view("v_team_lead_time_throughput", [{ team: TEAM, period: "quarter", quarter_start: JUDGED, throughput: value(30), items_ct: value(30) }]);
  return corpsBacklog({ ...common, vues: { backlog: view("v_team_backlog_age", [row]), leadCycle, fileEnAttente: readyView(n), bloque: blockedView(n), nonPlanifieEquipe: unplannedView(n) } });
}

function leadCycleSheet(chart: "lead_cycle_h1" | "lead_cycle_h5", n: Counts) {
  const statistics = { lead_median_days: value(15), lead_p85_days: value(30), cycle_median_days: value(10), cycle_p85_days: value(20) };
  const lead = [...QUARTERS, null].map((quarter_start) => ({
    team: TEAM, period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: value(30), items_lt: value(30), items_ct: value(30), items_old: value(5), items_without_commitment: value(5),
    ...statistics,
    ...Object.fromEntries(Object.entries(statistics).map(([k, v]) => [`${k}_excl_old`, v])),
  }));
  const vues: EntreeCorps["vues"] = {
    leadCycle: view("v_team_lead_time_throughput", lead),
    sansEquipe: view("v_task_without_team_share", QUARTERS.map((quarter_start) => ({ quarter_start, tasks_done: value(30), tasks_without_team: value(6), share_percent: value(20) }))),
    nonPlanifie: view("v_unplanned_share", QUARTERS.map((quarter_start) => ({ quarter_start, unplanned_n: value(30), unplanned: value(6), share_percent: value(20) }))),
    fileEnAttente: readyView(n),
    bloque: blockedView(n),
    nonPlanifieEquipe: unplannedView(n),
  };
  return corpsDepuisVues({ ...common, chart, vues });
}

const measures = (body: { explanations: ReadonlyArray<{ name: string; measure?: unknown }> }) => Object.fromEntries(body.explanations.map((e) => [e.name, e.measure]));
const stored = (n: Counts) => ({
  unplanned_work: { state: "value", value: 2 * n.unplanned, items: 50, part: n.unplanned },
  capacity: { state: "value", value: (n.ready * 92) / 7 / 30, items: n.ready, part: 30 },
  dependencies: { state: "value", value: (100 * n.blocked) / 30, items: 30, part: n.blocked },
});
// R-1109: hypotheses 1 and 5 sum the shares over the three quarters and reads the capacity in weeks of work, the highest quarter (92 days).
const storedOverPeriod = (n: Counts) => ({
  unplanned_work: { state: "value", value: 2 * n.unplanned, items: 150, part: 3 * n.unplanned },
  capacity: { state: "value", value: (n.ready * 92) / 7 / 30, items: n.ready, part: 30 },
  dependencies: { state: "value", value: (100 * n.blocked) / 30, items: 90, part: 3 * n.blocked },
});
const storedOf = (chart: string, n: Counts) => (chart === "backlog_h2" ? stored(n) : storedOverPeriod(n));
const hidden = { state: "masked", threshold: 5 };

const SHEETS = {
  backlog_h2: backlogSheet,
  lead_cycle_h1: (n: Counts) => leadCycleSheet("lead_cycle_h1", n),
  lead_cycle_h5: (n: Counts) => leadCycleSheet("lead_cycle_h5", n),
};

for (const [chart, build] of Object.entries(SHEETS)) {
  test(`${chart}: large counts are stored with the measures, which stay values when the sheet is read at 5`, () => {
    const body = build(LARGE);
    assert.deepEqual(measures(body), storedOf(chart, LARGE));
    // R-1131, case 1: the lead time count of the waiting sheet is masked, so its blocked share is read without its counts.
    const read = chart === "lead_cycle_h1" ? { ...storedOf(chart, LARGE), dependencies: { state: "value", value: 30, countsHiddenAt: 5 } } : storedOf(chart, LARGE);
    assert.deepEqual(measures(masquerCorps(body, 5)), read);
  });

  test(`${chart}: small counts are masked when the sheet is read at 5, the stored body unchanged`, () => {
    const body = build(SMALL);
    assert.deepEqual(measures(masquerCorps(body, 5)), { unplanned_work: hidden, capacity: hidden, dependencies: hidden });
    assert.deepEqual(measures(body), storedOf(chart, SMALL));
  });
}

// B1 (review of 23/12): a share of 0 or 100 reads as masked (R-20261222-130); 50 of 50 frozen with masking off would give away zero planned items.
const FULL: Counts = { ...LARGE, unplanned: 50 };

for (const [chart, build] of Object.entries(SHEETS)) {
  test(`${chart}: a full unplanned share is masked with its counts when the sheet is read at 5, shown without threshold`, () => {
    const body = build(FULL);
    assert.deepEqual(measures(masquerCorps(body, 5)).unplanned_work, hidden);
    assert.deepEqual(measures(masquerCorps(body, null)), storedOf(chart, FULL));
    assert.deepEqual(measures(body), storedOf(chart, FULL));
  });
}
