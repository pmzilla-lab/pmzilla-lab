// R-1119, scenario "Finding of the verdict hidden" (replaces R-1109 "Barred confirmation kept" where a number is masked): a waiting sheet published
// "not settled" with confirmation_barred reads "masked" without the finding when masking hides its three measures. The second test keeps the proof of
// R-1109 where nothing is masked: the barred verdict and its finding are unchanged. Written by the tester after the code, not run at writing.
// Invented team and figures; no database.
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
// UNMASKED: the same states with no number under 5 (`apart`: per quarter, the items with no commitment date and the old items).
const THRESHOLDS: Array<[string, number]> = [
  ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20],
  ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20], ["defects_team_coverage_min", 80],
  ["capacity_ready_weeks_max", 1], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];
const NAMES = ["unplanned_work", "capacity", "dependencies"];

const MASKED = { done: 30, ready: 4, blocked: 3, unplanned: 3, apart: 0 };
const UNMASKED = { done: 60, ready: 12, blocked: 6, unplanned: 12, apart: 6 };

function views({ done: perQuarter, ready, blocked, unplanned, apart }: typeof MASKED): AccesVues {
  const line = (quarter_start: string | null, done: number, out = quarter_start === null ? 3 * apart : apart): LigneBase => ({
    team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: done, items_lt: done, items_ct: done - out, items_old: out, items_without_commitment: out,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: 200, age_mean_days: 420, age_median_days: 400, items_over_year: 120, share_percent: 60 })),
    v_team_lead_time_throughput: [...QUARTERS.map((d) => line(d, perQuarter)), line(null, 3 * perQuarter)],
    v_task_without_team_share: QUARTERS.map((d) => ({ quarter_start: d, tasks_done: 30, tasks_without_team: 6, share_percent: 20 })),
    v_unplanned_share: QUARTERS.map((d) => ({ quarter_start: d, unplanned: 10, unplanned_n: 80, share_percent: 12.5 })),
    v_team_ready_queue: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, ready })),
    v_team_blocked_share: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, blocked_n: perQuarter, blocked, share_percent: (100 * blocked) / perQuarter })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done: perQuarter, unplanned, share_percent: (100 * unplanned) / perQuarter, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 10, share_percent: 10, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

type Answer = { id: string; verdict: string; verdictFindings: string[]; explanations: Array<{ name: string; state: string; reason?: string }> };

// Publishes the waiting sheet with masking off and reads it, then reads it with masking on at 5.
async function publishThenRead(figures: typeof MASKED): Promise<{ before: Answer; read: Answer }> {
  const depot = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const setting: { value: number | null } = { value: null };
  const lireSeuil = async () => setting.value;
  const acces = views(figures);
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
  const { id } = await call("POST", "/api/sheets", AUTHOR, { chart: "lead_cycle_h1", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
  await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
  await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  const before = await call("GET", "/api/sheets/" + id);
  setting.value = 5;
  const read = await call("GET", "/api/sheets/" + id);
  await app.close();
  return { before, read };
}

test("published with the finding confirmation_barred, read at 5: the verdict is masked, no finding, and no explanation says which one", async () => {
  const { before, read } = await publishThenRead(MASKED);
  assert.equal(before.verdict, "not_settled");
  assert.ok(before.verdictFindings.includes("confirmation_barred"), "the case under test, masking off");
  assert.equal(read.verdict, "masked");
  assert.deepEqual(read.verdictFindings, []);
  assert.deepEqual(read.explanations.map((e) => [e.name, e.state, e.reason]), NAMES.map((name) => [name, "not_measurable", "masked"]));
});

test("published with the finding confirmation_barred, read at 5 with nothing masked: the verdict and the finding are unchanged", async () => {
  const { before, read } = await publishThenRead(UNMASKED);
  assert.equal(before.verdict, "not_settled");
  assert.ok(before.verdictFindings.includes("confirmation_barred"), "the case under test, masking off");
  assert.doesNotMatch(JSON.stringify(read), /"masked"|_masked|masked_totals/, "control: nothing is masked");
  assert.equal(read.verdict, "not_settled");
  assert.deepEqual(read.verdictFindings, before.verdictFindings);
  assert.deepEqual(read.explanations, before.explanations);
});
