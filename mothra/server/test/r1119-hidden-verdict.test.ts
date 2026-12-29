// masking-published-verdicts (R-1119): a verdict frozen with masking off, read with masking on, reads "masked" on the sheet and in the list, so that it
// gives no hidden count back together with the total shown by the blocked share panel. Written before the code by the tester agent. Invented team and
// figures; no database, no real data.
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
const THRESHOLDS: Array<[string, number]> = [
  ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
  ["defects_team_coverage_min", 80], ["capacity_ready_weeks_max", 4], ["dependencies_blocked_share_max", 10], ["unplanned_share_max", 25],
];

// `blocked` items out of `total` in the judged quarter; the two other explanations are ruled out.
function views(blocked: number, total: number): AccesVues {
  const rows: Record<string, LigneBase[]> = {
    v_team_backlog_age: QUARTERS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: 200, age_mean_days: 420, age_median_days: 400, items_over_year: 120, share_percent: 60 })),
    v_team_lead_time_throughput: QUARTERS.map((quarter_start) => ({ team: "team-a", period: "quarter", quarter_start, throughput: 26, items_lt: 26, items_ct: 26 })),
    v_team_ready_queue: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, ready: 6 })),
    v_team_blocked_share: QUARTERS.map((quarter_start) => ({ team: "team-a", quarter_start, blocked_n: total, blocked, share_percent: (100 * blocked) / total })),
    v_team_unplanned_share: QUARTERS.flatMap((quarter_start) => [
      { team: "team-a", quarter_start, done: 60, unplanned: 6, share_percent: 10, coverage_percent: null, defects_done: null, defects_with_team: null },
      { team: null, quarter_start, done: 100, unplanned: 10, share_percent: 10, coverage_percent: 90, defects_done: 100, defects_with_team: 90 },
    ]),
  };
  return { lireVue: async (view: Vue) => rows[view.name] ?? [] };
}

interface Answer {
  id: string;
  verdict: string;
  verdictReasons: unknown[];
  verdictHidden?: string;
}

for (const [blocked, total, verdict] of [[0, 10, "confirmed"], [4, 35, "not_settled"]] as const) {
  test("Backlog sheet published " + verdict + " with masking off (" + blocked + " blocked of " + total + "), read at 5: verdict masked on the sheet and in the list", async () => {
    const depot = new DepotMemoire();
    for (const [code, value] of THRESHOLDS) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
    const setting: { value: number | null } = { value: null };
    const lireSeuil = async () => setting.value;
    const acces = views(blocked, total);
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
    const listed = async () => ((await call("GET", "/api/sheets?state=published&chart=backlog_h2")) as unknown as { sheets: Array<{ verdict: string }> }).sheets.map((s) => s.verdict);
    const { id } = await call("POST", "/api/sheets", AUTHOR, { chart: "backlog_h2", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
    await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
    await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
    assert.equal((await call("GET", "/api/sheets/" + id)).verdict, verdict, "the case under test, masking off");

    setting.value = 5;
    const read = await call("GET", "/api/sheets/" + id);
    assert.equal(read.verdict, "masked");
    assert.equal(read.verdictHidden, "other_masking_setting");
    assert.deepEqual(read.verdictReasons, []);
    assert.deepEqual(await listed(), ["masked"]);

    setting.value = null;
    assert.equal((await call("GET", "/api/sheets/" + id)).verdict, verdict, "nothing stored changed");
    assert.deepEqual(await listed(), [verdict]);
    await app.close();
  });
}

// A frozen sheet of hypothesis 1 where no explanation is hidden: 13 items in the year, 4 of them old, 9 in the sample, under the median size of 10.
// Masking hides numbers of the sheet at reading, so the verdict is hidden too: "insufficient sample" next to the total of 13 would say "4 old items".
function leadViews(): AccesVues {
  const line = (quarter_start: string | null, done: number, old: number): LigneBase => ({
    team: "team-a", period: quarter_start === null ? "pooled_year" : "quarter", quarter_start,
    throughput: done, items_lt: done, items_ct: done, items_old: old, items_without_commitment: 0,
    lead_median_days: 40, lead_p85_days: 80, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 40, lead_p85_days_excl_old: 80, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  const base = views(6, 35);
  const lines = [line("2026-04-01", 6, 0), line("2026-07-01", 7, 4), line(null, 13, 4)];
  // No row of the blocked share: its explanation has no data with masking off and on, so no explanation is hidden.
  const given: Record<string, LigneBase[]> = { v_team_lead_time_throughput: lines, v_team_blocked_share: [] };
  return { lireVue: async (view: Vue) => given[view.name] ?? base.lireVue(view) };
}

interface LeadAnswer extends Answer {
  h1Reasons: string[];
  verdictFindings?: string[];
  explanations: unknown[];
  method: { coverage: { state: string }; insufficientSamples: string[] };
  chart: { pooledYear: unknown };
}

test("Lead time sheet published insufficient sample with masking off, 13 items of which 4 old, no explanation hidden, read at 5: verdict masked, no number, no hint", async () => {
  const depot = new DepotMemoire();
  const thresholds: Array<[string, number]> = [...THRESHOLDS, ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10]];
  for (const [code, value] of thresholds) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const setting: { value: number | null } = { value: null };
  const lireSeuil = async () => setting.value;
  const acces = leadViews();
  const body = creerCalculCorps({ acces, contrat, lireSeuil, depot, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat, acces, lireSeuil, journal: false,
    fiches: { depot, calculerCorps: body.calculerCorps, verifierCreation: body.verifierCreation, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const call = async (method: "GET" | "POST", url: string, headers?: Record<string, string>, payload?: object) => {
    const r = await app.inject({ method, url, ...(headers === undefined ? {} : { headers }), ...(payload === undefined ? {} : { payload }) });
    assert.equal(r.statusCode, 200, url + " " + r.body);
    return r.json() as LeadAnswer;
  };
  const listed = async () => ((await call("GET", "/api/sheets?state=published&chart=lead_cycle_h1")) as unknown as { sheets: Array<{ verdict: string }> }).sheets.map((s) => s.verdict);
  const { id } = await call("POST", "/api/sheets", AUTHOR, { chart: "lead_cycle_h1", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
  await call("POST", "/api/sheets/" + id + "/review", REVIEWER, readContent());
  await call("POST", "/api/sheets/" + id + "/publish", AUTHOR);
  const before = await call("GET", "/api/sheets/" + id);
  assert.equal(before.verdict, "insufficient_sample", "the case under test, masking off");
  assert.deepEqual(before.h1Reasons, ["median_insufficient_sample"], "the case under test");

  setting.value = 5;
  const read = await call("GET", "/api/sheets/" + id);
  assert.deepEqual(read.explanations, before.explanations, "the case under test: no explanation is hidden by this reading");
  assert.equal(read.method.coverage.state, "masked", "the case under test: a number of the sheet is masked at reading");
  assert.equal(read.verdict, "masked");
  assert.equal(read.verdictHidden, "other_masking_setting");
  assert.deepEqual(read.verdictReasons, []);
  assert.deepEqual(read.h1Reasons, []);
  assert.deepEqual(read.verdictFindings ?? [], []);
  assert.deepEqual(read.method.insufficientSamples, []);
  assert.ok(!JSON.stringify(read.chart.pooledYear).includes("insufficient_sample"), "the year still says that its sample is short");
  assert.ok(!JSON.stringify(read).includes("median_insufficient_sample"));
  assert.deepEqual(await listed(), ["masked"]);

  setting.value = null;
  assert.equal((await call("GET", "/api/sheets/" + id)).verdict, "insufficient_sample", "nothing stored changed");
  assert.deepEqual(await listed(), ["insufficient_sample"]);
  await app.close();
});
