// R-1109 task 2.1, scenarios "Another value recorded" and "The sheet says why it cannot be confirmed" (the states; the sentence is read in
// front/test/r1109-missing-threshold-sentence.test.ts). Written by the tester after the code, not run at writing. Invented team and figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { corpsDepuisVues } from "../src/corps-fiche.ts";
import type { EntreeCorps } from "../src/corps-fiche.ts";
import { identifiantEquipe, scopeFiche } from "../src/equipe.ts";
import type { LigneReponse, ReponseVue } from "../src/reponse.ts";
import { DEPART_ECHANTILLON, DEPART_H1, DEPART_H5, DEPART_RATTACHEMENT } from "./depart.ts";

const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const DONE = [90, 91, 92]; // the days of each quarter, so that 35 ready items are exactly 5 weeks of work in each
const TEAM = "team-a";
const v = (value: number) => ({ state: "value" as const, value });
const view = (name: string, rows: LigneReponse[]) => ({ view: name, threshold: null, columns: [], rows, sources: ["flow"] }) as ReponseVue;

function sheet(explanationThresholds: Array<[string, number, string]>) {
  const line = (start: string | null, done: number): LigneReponse => ({
    team: TEAM, period: start === null ? "pooled_year" : "quarter", quarter_start: start,
    throughput: v(done), items_lt: v(done), items_ct: v(done), items_old: v(5), items_without_commitment: v(5),
    lead_median_days: v(40), lead_p85_days: v(80), cycle_median_days: v(10), cycle_p85_days: v(20),
    lead_median_days_excl_old: v(40), lead_p85_days_excl_old: v(80), cycle_median_days_excl_old: v(10), cycle_p85_days_excl_old: v(20),
  });
  const base: Array<[string, number]> = [
    ["h5_band", DEPART_H5.band], ["h5_double_band", DEPART_H5.doubleBand], ["h5_run_rises", DEPART_H5.runRises],
    ["h5_run_min_cumulative_rise", DEPART_H5.runMinCumulativeRise], ["h5_floor", DEPART_H5.floor], ["h5_low_floor", DEPART_H5.lowFloor],
    ["h1_lower", DEPART_H1.lower], ["h1_upper", DEPART_H1.upper], ["attachment_threshold_points", DEPART_RATTACHEMENT.thresholdPoints],
    ["sample_median_min_items", DEPART_ECHANTILLON.medianMinItems], ["sample_p85_min_items", DEPART_ECHANTILLON.p85MinItems],
    ["defects_team_coverage_min", 80],
  ];
  const vues: EntreeCorps["vues"] = {
    leadCycle: view("v_team_lead_time_throughput", [...QUARTERS.map((d, i) => line(d, DONE[i]!)), line(null, 273)]),
    sansEquipe: view("v_task_without_team_share", QUARTERS.map((d) => ({ quarter_start: d, tasks_done: v(130), tasks_without_team: v(13), share_percent: v(10) }))),
    nonPlanifie: view("v_unplanned_share", QUARTERS.map((d) => ({ quarter_start: d, unplanned_n: v(130), unplanned: v(13), share_percent: v(10) }))),
    fileEnAttente: view("v_team_ready_queue", QUARTERS.map((d) => ({ team: TEAM, quarter_start: d, ready: v(35) }))),
    bloque: view("v_team_blocked_share", QUARTERS.map((d) => ({ team: TEAM, quarter_start: d, blocked_n: v(20), blocked: v(1), share_percent: v(5) }))),
    nonPlanifieEquipe: view("v_team_unplanned_share", QUARTERS.flatMap((d) => [
      { team: TEAM, quarter_start: d, done: v(20), unplanned: v(2), share_percent: v(10), coverage_percent: null },
      { team: null, quarter_start: d, done: v(100), unplanned: v(10), share_percent: v(10), coverage_percent: v(90) },
    ]) as LigneReponse[]),
  };
  return corpsDepuisVues({
    chart: "lead_cycle_h1", scope: scopeFiche({ kind: "team", team: identifiantEquipe(TEAM) }), dataDate: "2026-10-05", premiereLecture: "2026-10-30",
    historique: [...base.map(([code, value]) => ({ code, value, setOn: "2026-10-01" })), ...explanationThresholds.map(([code, value, setOn]) => ({ code, value, setOn }))],
    vues, identifiantEquipe, empreinte: "f".repeat(64),
  });
}

const explanation = (body: ReturnType<typeof sheet>, name: string) => body.explanations.find((e) => e.name === name)!;

test("another value recorded: 6 weeks rules out a capacity of 5 weeks, shown with its own date", () => {
  const others: Array<[string, number, string]> = [["dependencies_blocked_share_max", 10, "2026-10-01"], ["unplanned_share_max", 25, "2026-10-01"]];
  const atDefault = sheet([["capacity_ready_weeks_max", 4, "2026-10-01"], ...others]);
  assert.equal(explanation(atDefault, "capacity").state, "not_ruled_out", "the control: 5 weeks is above 4");
  const body = sheet([["capacity_ready_weeks_max", 6, "2026-10-15"], ...others]);
  assert.equal(explanation(body, "capacity").state, "ruled_out");
  const shown = body.method.thresholds.find((t) => t.code === "capacity_ready_weeks_max");
  assert.deepEqual([shown?.value, shown?.fixedOn], [6, "2026-10-15"]);
});

test("only the unplanned-work threshold missing: that explanation alone reads no_adopted_threshold", () => {
  const body = sheet([["capacity_ready_weeks_max", 6, "2026-10-01"], ["dependencies_blocked_share_max", 10, "2026-10-01"]]);
  assert.deepEqual([explanation(body, "unplanned_work").state, explanation(body, "unplanned_work").reason], ["not_ruled_out", "no_adopted_threshold"]);
  for (const name of ["capacity", "dependencies"]) assert.equal(explanation(body, name).state, "ruled_out", name);
});
