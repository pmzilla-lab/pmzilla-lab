// R-1109, review of H8: read with masking on, a frozen explanation that was ruled out must not be told by its absence from the reasons of the
// verdict. With an explanation masked at reading, the verdict reads "masked" and the list of reasons is empty (R-1119).
// Two sheets that differ only in one explanation, ruled out in one and at the threshold in the other, read the same. With no adopted threshold no
// explanation is ever ruled out, so that case is not touched. Written by the tester before the fix. Invented team and figures; no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };
// Ready queue: 4 items for 30 finished, 1.75 weeks, at or above 1. Blocked: 3 of 30, at the threshold of 10. Unplanned: 3 of 30, under 25.
// The three counts are under 5, so each measure is masked at reading, whatever its frozen state was.
const THRESHOLDS: Array<[string, number]> = [
  ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20],
  ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20], ["defects_team_coverage_min", 80],
  ["capacity_ready_weeks_max", 1], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];
const NAMES = ["unplanned_work", "capacity", "dependencies"];

interface Case {
  unplanned: [done: number, unplanned: number];
  backlog: [items: number, overYear: number, share: number];
}
const RULED_OUT: [number, number] = [30, 3]; // 10 percent, under 25
const AT_THRESHOLD: [number, number] = [12, 4]; // 33 percent
const LARGE: [number, number, number] = [200, 120, 60];
const SMALL: [number, number, number] = [30, 12, 40]; // under h2_size_lower: refuted

function views(c: Case): AccesVues {
  const [done, unplanned] = c.unplanned;
  const [items, over, share] = c.backlog;
  const line = (quarter_start: string | null, done: number): LigneBase => ({
    team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: done, items_lt: done, items_ct: done, items_old: 0, items_without_commitment: 0,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items, age_mean_days: 420, age_median_days: 400, items_over_year: over, share_percent: share })),
    v_team_lead_time_throughput: [...QUARTERS.map((d) => line(d, 30)), line(null, 90)],
    v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
    v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
    v_team_ready_queue: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, ready: 4 })),
    v_team_blocked_share: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, blocked_n: 30, blocked: 3, share_percent: 10 })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done, unplanned, share_percent: Math.round((1000 * unplanned) / done) / 10, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 10, share_percent: 10, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

interface Explanation {
  name: string;
  state: string;
  reason?: string;
  measure?: { state: string };
}
interface Answer {
  id: string;
  verdict: string;
  verdictReasons: Array<{ explanation: string; state: string; reason: string }>;
  verdictHidden?: string;
  explanations: Explanation[];
}
const states = (answer: Answer) => Object.fromEntries(answer.explanations.map((e) => [e.name, [e.state, e.reason]]));

// Publishes the case with masking at `published`, then reads it at 5.
async function publishThenRead(chart: string, c: Case, published: number | null): Promise<{ before: Answer; read: Answer }> {
  const depot = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const setting: { value: number | null } = { value: published };
  const lireSeuil = async () => setting.value;
  const acces = views(c);
  const body = creerCalculCorps({ acces, contrat, lireSeuil, depot, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces, lireSeuil, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const call = async (method: "GET" | "POST", url: string, headers?: Record<string, string>, payload?: object) => {
    const r = await app.inject({ method, url, ...(headers === undefined ? {} : { headers }), ...(payload === undefined ? {} : { payload }) });
    assert.equal(r.statusCode, 200, url + " " + r.body);
    return r.json() as Answer;
  };
  const { id } = await call("POST", "/api/sheets", AUTHOR, { chart, scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
  await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
  await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  const before = await call("GET", "/api/sheets/" + id);
  setting.value = 5;
  const read = await call("GET", "/api/sheets/" + id);
  await app.close();
  return { before, read };
}

const CASES: Array<[label: string, chart: string, backlog: [number, number, number], verdict: string, published: number | null]> = [
  ["lead_cycle_h1, not settled", "lead_cycle_h1", LARGE, "not_settled", null],
  ["lead_cycle_h5, not settled", "lead_cycle_h5", LARGE, "not_settled", null],
  ["backlog_h2, not settled", "backlog_h2", LARGE, "not_settled", null],
  ["backlog_h2, refuted", "backlog_h2", SMALL, "refuted", null],
  ["backlog_h2, published with masking at 2", "backlog_h2", LARGE, "not_settled", 2],
];

for (const [label, chart, backlog, verdict, published] of CASES) {
  test(label + ", read at 5: a ruled out explanation reads in the reasons as one at the threshold", async () => {
    const out = await publishThenRead(chart, { unplanned: RULED_OUT, backlog }, published);
    const at = await publishThenRead(chart, { unplanned: AT_THRESHOLD, backlog }, published);
    assert.deepEqual(states(out.before).unplanned_work, ["ruled_out", undefined], "the case under test");
    assert.equal(states(at.before).unplanned_work![0], "not_ruled_out", "the case under test");
    // "refuted" is checked as frozen; h1 and h5 keep whatever verdict their series give.
    if (chart === "backlog_h2") assert.equal(out.before.verdict, verdict, "the case under test");
    assert.equal(out.before.verdict, at.before.verdict, "the two sheets differ by one explanation only");
    assert.notEqual(out.before.verdict, "confirmed");

    for (const { before, read } of [out, at]) {
      assert.equal(read.verdict, "masked");
      assert.equal(read.verdictHidden, "other_masking_setting");
      assert.deepEqual(states(read), Object.fromEntries(NAMES.map((n) => [n, ["not_measurable", "masked"]])));
      assert.deepEqual(read.verdictReasons, []);
    }
    assert.deepEqual(out.read.explanations, at.read.explanations);
    assert.deepEqual(out.read.verdictReasons, at.read.verdictReasons);
  });
}
