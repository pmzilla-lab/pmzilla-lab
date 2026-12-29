// R-1109, decision of the author R-20261227-01: a sheet published with masking off and read with masking on
// serves "not measurable, masked" for every explanation whose measure is masked at reading, in the explanations and in the reasons of the verdict,
// without a number. The verdict reads "masked" with an empty list of reasons (R-1119) and the stored version does not change. Written by the tester
// before the code. Invented team and figures; no database, no real data.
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

function views(): AccesVues {
  const line = (quarter_start: string | null, done: number): LigneBase => ({
    team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: done, items_lt: done, items_ct: done, items_old: 0, items_without_commitment: 0,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: 200, age_mean_days: 420, age_median_days: 400, items_over_year: 120, share_percent: 60 })),
    v_team_lead_time_throughput: [...QUARTERS.map((d) => line(d, 30)), line(null, 90)],
    v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
    v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
    v_team_ready_queue: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, ready: 4 })),
    v_team_blocked_share: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, blocked_n: 30, blocked: 3, share_percent: 10 })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done: 30, unplanned: 3, share_percent: 10, coverage_percent: null, defects_done: null, defects_with_team: null },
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

for (const chart of ["lead_cycle_h1", "lead_cycle_h5", "backlog_h2"]) {
  test(chart + " published with masking off, read at 5: not measurable, masked, without a number; the frozen version does not change", async () => {
    const depot = new DepotMemoire();
    for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
    const setting: { value: number | null } = { value: null };
    const lireSeuil = async () => setting.value;
    const acces = views();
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
    assert.deepEqual(states(before), {
      unplanned_work: ["ruled_out", undefined],
      capacity: ["not_ruled_out", "at_or_above_threshold"],
      dependencies: ["not_ruled_out", "at_or_above_threshold"],
    }, "the case under test, masking off");
    assert.equal(before.verdict, "not_settled");
    const stored = JSON.stringify(depot.fiches.get(id)!.published!.content);

    setting.value = 5;
    const read = await call("GET", "/api/sheets/" + id);
    for (const name of NAMES) {
      const e = read.explanations.find((x) => x.name === name)!;
      assert.deepEqual([e.state, e.reason], ["not_measurable", "masked"], name);
      assert.ok(e.measure === undefined || e.measure.state === "masked", name + " keeps a number");
    }
    const reasons = read.verdictReasons.filter((r) => NAMES.includes(r.explanation));
    for (const name of ["capacity", "dependencies"]) assert.ok(!reasons.some((r) => r.explanation === name), name + " is named by the reasons of a hidden verdict");
    assert.deepEqual(read.verdictReasons, []);
    assert.equal(read.verdictHidden, "other_masking_setting");
    assert.ok(!JSON.stringify(read).includes("at_or_above_threshold"), "a frozen reason still says on which side the measure lies");
    assert.equal(read.verdict, "masked");
    assert.ok(!JSON.stringify(read).includes('"' + before.verdict + '"'), "the frozen verdict is still sent");
    assert.equal(JSON.stringify(depot.fiches.get(id)!.published!.content), stored, "the stored version does not change");
    await app.close();
  });
}
