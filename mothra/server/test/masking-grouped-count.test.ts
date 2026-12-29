// R-1111: a lead time sheet frozen with masking off, then read at 5: no number of the whole answer gives a small quarter back by subtraction
// (grouped count of the chart included). Through the routes, over the storage and view doubles, invented figures, no database.
// Replaces: nothing. Removal: permanent while a frozen sheet is served.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";
import { identifiantEquipe } from "@mothra/contract/equipe";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { DATE, SCOPE, sheetViews } from "./small-numbers-aide.ts";
import { readContent } from "./review-read.ts";

const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };
const THRESHOLDS: Array<[string, number]> = [
  ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1], ["h5_floor", 0.8], ["h5_low_floor", 0.6],
  ["h1_lower", 1.5], ["h1_upper", 3], ["attachment_threshold_points", 10], ["sample_median_min_items", 10], ["sample_p85_min_items", 20],
];
const QUARTERS = ["2026-01-01", "2026-04-01", "2026-07-01"];

function rows(): Record<string, LigneBase[]> {
  const row = (start: string | null, n: number): LigneBase => ({
    team: "team-a", period: start === null ? "pooled_year" : "quarter", quarter_start: start, throughput: 30, items_lt: n, items_ct: n, items_old: 0,
    items_without_commitment: 0, lead_median_days: 25, lead_p85_days: 50, cycle_median_days: 10, cycle_p85_days: 20,
    lead_median_days_excl_old: 25, lead_p85_days_excl_old: 50, cycle_median_days_excl_old: 10, cycle_p85_days_excl_old: 20,
  });
  return { ...Object.fromEntries([...sheetViews().rows]), v_team_lead_time_throughput: [...[12, 9, 3].map((n, i) => row(QUARTERS[i]!, n)), row(null, 24)] };
}

for (const chart of ["lead_cycle_h1", "lead_cycle_h5"]) {
  test("Frozen " + chart + " sheet read with masking on: the whole answer holds neither the grouped count 24 nor the count 3", async () => {
    let threshold: number | null = null;
    const store = new DepotMemoire();
    for (const [code, value] of THRESHOLDS) await store.ajouterSeuil({ code, value, setOn: "2026-10-01", setBy: "author-1", setByRole: "author" });
    const data = rows();
    const access: AccesVues = { lireVue: async (view: Vue) => data[view.name] ?? [] };
    const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => threshold, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
    const { app } = construireServeur({
      contrat,
      acces: access,
      lireSeuil: async () => threshold,
      journal: false,
      fiches: { depot: store, calculerCorps: compute.calculerCorps, verifierCreation: compute.verifierCreation, verifierLecture: compute.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-11-12" },
    });
    const payload = { chart, scope: SCOPE, dataDate: DATE, managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };
    const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload });
    assert.equal(created.statusCode, 200, created.body);
    const url = "/api/sheets/" + [...store.fiches.keys()][0];
    assert.equal((await app.inject({ method: "POST", url: url + "/review", headers: REVIEWER, payload: readContent() })).statusCode, 200);
    assert.equal((await app.inject({ method: "POST", url: url + "/publish", headers: AUTHOR })).statusCode, 200);
    const before = (await app.inject({ method: "GET", url, headers: AUTHOR })).json();
    assert.deepEqual(before.chart.pooledYear.items, { state: "value", value: 24 }, "control: frozen with masking off");

    threshold = 5;
    const got = await app.inject({ method: "GET", url, headers: AUTHOR });
    assert.equal(got.statusCode, 200, got.body);
    const after = got.json();
    assert.equal(after.chart.pooledYear.items.state, "masked");
    // The thresholds of the method are settings, not numbers of the team.
    const sent = JSON.stringify(after, (key, v: unknown) => (key === "thresholds" ? undefined : v));
    assert.doesNotMatch(sent, /"(value|items)":(3|24)\b/);
    await app.close();
  });
}

// R-1111, review of the branch: two other numbers of a frozen sheet that are the total of the quarters. Same routes, same doubles.
async function frozenThenRead(chart: string, data: Record<string, LigneBase[]>) {
  let threshold: number | null = null;
  const store = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await store.ajouterSeuil({ code, value, setOn: "2026-10-01", setBy: "author-1", setByRole: "author" });
  const access: AccesVues = { lireVue: async (view: Vue) => data[view.name] ?? [] };
  const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => threshold, depot: store, identifiantEquipe, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat,
    acces: access,
    lireSeuil: async () => threshold,
    journal: false,
    fiches: { depot: store, calculerCorps: compute.calculerCorps, verifierCreation: compute.verifierCreation, verifierLecture: compute.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const payload = { chart, scope: SCOPE, dataDate: DATE, managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload });
  assert.equal(created.statusCode, 200, created.body);
  const url = "/api/sheets/" + [...store.fiches.keys()][0];
  assert.equal((await app.inject({ method: "POST", url: url + "/review", headers: REVIEWER, payload: readContent() })).statusCode, 200);
  assert.equal((await app.inject({ method: "POST", url: url + "/publish", headers: AUTHOR })).statusCode, 200);
  const before = (await app.inject({ method: "GET", url, headers: AUTHOR })).json();
  threshold = 5;
  const got = await app.inject({ method: "GET", url, headers: AUTHOR });
  assert.equal(got.statusCode, 200, got.body);
  await app.close();
  const after = got.json();
  // The thresholds of the method are settings, not numbers of the team.
  return { before, after, sent: JSON.stringify(after, (key, v: unknown) => (key === "thresholds" ? undefined : v)) };
}

test("Frozen H1 sheet whose items of the year are all old: the coverage does not give the small quarter back", async () => {
  const data = rows();
  // Every item with a cycle time is old: the statistics without the old items do not exist for the year.
  Object.assign(data.v_team_lead_time_throughput!.at(-1)!, {
    items_old: 24, lead_median_days_excl_old: null, lead_p85_days_excl_old: null, cycle_median_days_excl_old: null, cycle_p85_days_excl_old: null,
  });
  const { before, after, sent } = await frozenThenRead("lead_cycle_h1", data);
  assert.deepEqual(before.method.coverage, { state: "value", value: 24 }, "control: frozen with masking off");
  assert.equal(before.chart.pooledYear.cycle.state, "no_data", "control: no statistic without the old items");
  assert.equal(after.method.coverage.state, "masked");
  assert.doesNotMatch(sent, /"(value|items)":24\b/);
});

test("Frozen H5 sheet with a quarter of no item with a cycle time: the pooled P85 does not send the total", async () => {
  const data = rows();
  const views = data.v_team_lead_time_throughput!;
  // 12, 9 and 0 items with a cycle time (the last quarter has finished items without commitment), 21 over the year.
  Object.assign(views[2]!, { items_lt: 6, items_ct: 0, items_without_commitment: 6, cycle_median_days: null, cycle_p85_days: null, cycle_median_days_excl_old: null, cycle_p85_days_excl_old: null });
  Object.assign(views[3]!, { items_lt: 27, items_ct: 21, items_without_commitment: 6 });
  const { before, after, sent } = await frozenThenRead("lead_cycle_h5", data);
  assert.equal(before.p85.pooledYear.cycle.items, 21, "control: frozen with masking off");
  assert.equal(after.chart.quarters[2].items.state, "masked", "control: the quarter of 0 is masked");
  assert.doesNotMatch(sent, /"(value|items)":21\b/);
});
