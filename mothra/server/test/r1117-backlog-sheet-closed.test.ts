// R-1117, decision of the author, 27/12 09:16: the backlog_h2 sheet is closed on real data until R-1123 (creation, live reading, every route that
// reads v_team_backlog_age). A published frozen version stays readable. The synthetic dataset is unchanged. Invented figures.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";
import type { Vue } from "@mothra/contract";

import type { LigneBase } from "../src/db/acces.ts";
import { demarrer } from "../src/demarrage.ts";
import { CHEMIN_CONTRAT, envMinimal } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const VIEW = "v_team_backlog_age";
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const DRAFT = { chart: "backlog_h2", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability" as const, effect: { text: "Effect.", lang: "en" as const }, cause: { text: "Cause.", lang: "en" as const } };
const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const SEUILS: Array<[string, number]> = [
  ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20],
  ["sample_median_min_items", 10], ["sample_p85_min_items", 20], ["defects_team_coverage_min", 80],
  ["h1_lower", 1.5], ["h1_upper", 3], ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1],
  ["h5_floor", 0.8], ["h5_low_floor", 0.6], ["attachment_threshold_points", 10],
];

function rows(view: Vue): LigneBase[] {
  if (view.name === VIEW) return DEBUTS.map((quarter_start) => ({ team: "team-a", kind: "backlog", quarter_start, items: 7919, age_mean_days: 420, age_median_days: 400, items_over_year: 6007, share_percent: 75.86 }));
  if (view.name === "v_team_lead_time_throughput") return [...DEBUTS.map((d) => ({ team: "team-a", period: "quarter", quarter_start: d })), { team: "team-a", period: "pooled_year", quarter_start: null }];
  return [];
}

async function depot(): Promise<DepotMemoire> {
  const store = new DepotMemoire();
  for (const [code, value] of SEUILS) await store.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  return store;
}

async function start(dataset: "real" | "synthetic", store: DepotMemoire) {
  const read: string[] = [];
  let key = "";
  const { app } = await demarrer(envMinimal(dataset === "real" ? { MOTHRA_DATASET: "real" } : {}), {
    writeTerminal: (text) => {
      key = /#key=([A-Za-z0-9_-]+)/.exec(text)?.[1] ?? "";
    },
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => ({
      async lireVue(view) {
        read.push(view.name);
        return rows(view);
      },
    }),
    creerStockage: () => Object.assign(store, { roleCourant: async () => "x", fermer: async () => {} }),
    lireMarqueur: async () => dataset === "synthetic",
    journal: false,
    avertir: () => {},
    aujourdhui: () => "2026-10-05",
  });
  read.length = 0; // the start reads the team names
  const call = (method: "GET" | "POST" | "PATCH", url: string, payload?: object, user: Record<string, string> = AUTHOR) =>
    app.inject({ method, url, headers: { ...user, ...(key === "" ? {} : { "x-mothra-key": key }) }, ...(payload === undefined ? {} : { payload }) });
  return { call, read };
}

const stored = (store: DepotMemoire) => store.creer({ ...DRAFT, createdBy: "agile-lead-1" });
const refused = (r: { statusCode: number; json(): unknown }, label: string) => assert.deepEqual([r.statusCode, r.json()], [404, { error: "NOT_FOUND" }], label);

test("Backlog sheet on real data: creation refused, nothing stored, the view not read", async () => {
  const store = await depot();
  const { call, read } = await start("real", store);
  refused(await call("POST", "/api/sheets", DRAFT), "creation");
  assert.equal(store.fiches.size, 0);
  assert.ok(!read.includes(VIEW), read.join());
});

test("Backlog sheet on real data: a stored draft is not read live nor changed, the view not read", async () => {
  const store = await depot();
  const id = await stored(store);
  const { call, read } = await start("real", store);
  refused(await call("GET", "/api/sheets/" + id), "reading");
  refused(await call("PATCH", "/api/sheets/" + id, { effect: { text: "Changed.", lang: "en" } }), "change");
  assert.equal(store.fiches.get(id)!.effect?.text, "Effect.");
  assert.ok(!read.includes(VIEW), read.join());
});

test("Backlog sheet on real data: a stored reviewed draft is not published, the view not read", async () => {
  const store = await depot();
  const id = await stored(store);
  await store.relire(id, "agile-lead-2");
  const { call, read } = await start("real", store);
  refused(await call("POST", "/api/sheets/" + id + "/publish"), "publication");
  assert.ok(!store.appels.includes("publier"), store.appels.join());
  assert.ok(!read.includes(VIEW), read.join());
});

test("Backlog sheet published and frozen: still readable and listed on real data, the view not read", async () => {
  const store = await depot();
  const synthetic = await start("synthetic", store);
  const created = await synthetic.call("POST", "/api/sheets", DRAFT);
  assert.equal(created.statusCode, 200, created.body);
  const id = (created.json() as { id: string }).id;
  assert.equal((await synthetic.call("POST", "/api/sheets/" + id + "/review", readContent(), { "x-mothra-user": "agile-lead-2" })).statusCode, 200);
  const published = await synthetic.call("POST", "/api/sheets/" + id + "/publish");
  assert.equal(published.statusCode, 200, published.body);
  assert.ok(synthetic.read.includes(VIEW));

  const { call, read } = await start("real", store);
  const sheet = await call("GET", "/api/sheets/" + id);
  assert.equal(sheet.statusCode, 200, sheet.body);
  assert.deepEqual(sheet.json().backlog, published.json().backlog);
  for (const url of ["/api/sheets?state=published&chart=backlog_h2", "/api/sheets?state=published"]) {
    const list = await call("GET", url);
    assert.equal(list.statusCode, 200, url + " " + list.body);
    assert.deepEqual((list.json() as { sheets: Array<{ id: string }> }).sheets.map((s) => s.id), [id], url);
  }
  assert.equal((await call("GET", "/api/sheets/to-review")).statusCode, 200);
  assert.ok(!read.includes(VIEW), read.join());
});

// Scenario "Review and correction on real data" (review of Argus, patch 4).
test("Backlog sheet on real data: a stored draft is not reviewed, nothing written, the view not read", async () => {
  const store = await depot();
  const id = await stored(store);
  const { call, read } = await start("real", store);
  store.appels.length = 0;
  refused(await call("POST", "/api/sheets/" + id + "/review", readContent(), { "x-mothra-user": "agile-lead-2" }), "review");
  assert.ok(!store.appels.includes("relire") && !store.appels.includes("modifier"), store.appels.join());
  assert.equal(store.fiches.get(id)!.state, "draft");
  assert.ok(!read.includes(VIEW), read.join());
});

test("Backlog sheet on real data: a contested published sheet is not corrected, nothing written, the view not read", async () => {
  const store = await depot();
  const contests: Array<{ id: string; closedCause?: string }> = [];
  Object.assign(store, {
    addContest: async (entry: object) => {
      const contest = { ...entry, id: String(contests.length + 1) };
      contests.push(contest);
      return contest;
    },
    listContests: async () => contests,
    closeContest: async () => {},
  });
  const synthetic = await start("synthetic", store);
  const created = await synthetic.call("POST", "/api/sheets", DRAFT);
  assert.equal(created.statusCode, 200, created.body);
  const id = (created.json() as { id: string }).id;
  const other = { "x-mothra-user": "agile-lead-2" };
  assert.equal((await synthetic.call("POST", "/api/sheets/" + id + "/review", readContent(), other)).statusCode, 200);
  assert.equal((await synthetic.call("POST", "/api/sheets/" + id + "/publish")).statusCode, 200);
  const contested = await synthetic.call("POST", "/api/sheets/" + id + "/versions/1/contests", { reason: "data_error", text: "A wrong figure." }, other);
  assert.equal(contested.statusCode, 201, contested.body);

  const { call, read } = await start("real", store);
  store.appels.length = 0;
  refused(await call("POST", "/api/sheets/" + id + "/corrections"), "correction");
  assert.ok(!store.appels.includes("creer"), store.appels.join());
  assert.equal(store.fiches.size, 1);
  assert.equal(contests[0].closedCause, undefined);
  assert.ok(!read.includes(VIEW), read.join());
});
