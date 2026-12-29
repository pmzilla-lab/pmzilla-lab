// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Tasks 64.1, 64.3, 64.4 and 65.3 (design D4, D5, D6), through the real wiring of the start (preparer), fake views and memory storage.
// View columns (hypothesis): v_team_backlog_age (team, kind, quarter_start, items, age_mean_days, age_median_days, items_over_year, share_percent);
// v_team_unplanned_share (team, quarter_start, done, unplanned, share_percent, coverage_percent; team null on the product row). Threshold
// code of the coverage (hypothesis): defects_team_coverage_min.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe, scopeFiche } from "@mothra/contract/equipe";
import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { demarrer } from "../src/demarrage.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { createBacklogReader } from "../src/fiches/backlog.ts";
import { creerCalculTableau } from "../src/fiches/tableau.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { readdirSync, readFileSync } from "node:fs";
import { CHEMIN_CONTRAT, contrat, envMinimal } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const DEBUTS = ["2026-01-01", "2026-04-01", "2026-07-01"];
const COUNT = 7919; // sentinel count of the large and old backlog
const PORTFOLIO = 4999;
const SCOPE = scopeFiche({ kind: "team", team: identifiantEquipe("team-a") });
const AUTHOR = { "x-mothra-user": "agile-lead-1" };

class Views implements AccesVues {
  read: string[] = [];
  masked: boolean;
  teamShareMasked = false;
  overYear: "zero" | "full" | "masked" | undefined;
  teamShare: number | undefined;
  coverage = 75;
  constructor(masked = false) {
    this.masked = masked;
  }
  overYearCells() {
    // A masked figure rests on a count under the threshold: a NULL of a view is "no data", never "masked" (masking-optional D3).
    if (this.masked || this.overYear === "masked") return { items_over_year: 3, share_percent: 0.04 };
    if (this.overYear === "zero") return { items_over_year: 0, share_percent: 0 };
    if (this.overYear === "full") return { items_over_year: COUNT, share_percent: 100 };
    return { items_over_year: 6007, share_percent: 75.86 };
  }
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.read.push(vue.name);
    if (vue.name === "v_team_backlog_age") {
      return ["team-a", "team-b"].flatMap((team) =>
        DEBUTS.flatMap((quarter_start) => [
          { team, kind: "backlog", quarter_start, items: this.masked ? 4 : COUNT, age_mean_days: 420, age_median_days: 400, ...this.overYearCells() },
          { team, kind: "portfolio", quarter_start, items: PORTFOLIO, age_mean_days: 100, age_median_days: 90, items_over_year: 0, share_percent: 0 },
        ]),
      );
    }
    if (vue.name === "v_team_unplanned_share") {
      return DEBUTS.flatMap((quarter_start) => [
        { team: "team-a", quarter_start, done: 100, unplanned: this.teamShareMasked ? 3 : (this.teamShare ?? 10), share_percent: this.teamShareMasked ? 3 : (this.teamShare ?? 10), coverage_percent: null },
        { team: null, quarter_start, done: 100, unplanned: 10, share_percent: 10, coverage_percent: this.coverage, defects_done: 100, defects_with_team: this.coverage },
      ]);
    }
    if (vue.name === "v_team_lead_time_throughput") {
      return [...DEBUTS.map((d) => ({ team: "team-a", period: "quarter", quarter_start: d })), { team: "team-a", period: "pooled_year", quarter_start: null }];
    }
    return [];
  }
}

const SEUILS: Array<[string, number]> = [
  ["h2_size", 100], ["h2_size_lower", 50], ["h2_age", 40], ["h2_age_lower", 20],
  ["sample_median_min_items", 10], ["sample_p85_min_items", 20], ["defects_team_coverage_min", 80],
  ["h1_lower", 1.5], ["h1_upper", 3], ["h5_band", 0.2], ["h5_double_band", 0.4], ["h5_run_rises", 2], ["h5_run_min_cumulative_rise", 0.1],
  ["h5_floor", 0.8], ["h5_low_floor", 0.6], ["attachment_threshold_points", 10],
];

// The real dataset asks the access key of the start on every route (masking-optional D5).
const KEY = "k".repeat(43);

async function setup(opts: { real?: boolean; masked?: boolean; skip?: string[]; coverageMin?: number } = {}) {
  const depot = new DepotMemoire();
  for (const [code, value] of SEUILS) {
    if (opts.skip?.includes(code)) continue;
    await depot.ajouterSeuil({ code, value: code === "defects_team_coverage_min" ? (opts.coverageMin ?? value) : value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  }
  const views = new Views(opts.masked);
  const storage = Object.assign(depot, { roleCourant: async () => "x", fermer: async () => {} });
  let key = "";
  const { app: server } = await demarrer(envMinimal(opts.real ? { MOTHRA_DATASET: "real" } : {}), {
    writeTerminal: (text) => {
      key = /#key=([A-Za-z0-9_-]+)/.exec(text)?.[1] ?? "";
    },
    cheminContrat: CHEMIN_CONTRAT,
    creerAcces: () => views,
    creerStockage: () => storage,
    lireMarqueur: async () => !opts.real, // the marker of the database: synthetic or not
    journal: false,
    avertir: () => {},
    aujourdhui: () => "2026-10-05",
  });
  views.read.length = 0; // the start reads the team names
  const app = { inject: (o: { method: "GET" | "POST"; url: string; headers?: Record<string, string>; payload?: object }) => server.inject({ ...o, headers: { ...o.headers, ...(key === "" ? {} : { "x-mothra-key": key }) } }) };
  return { app, depot, views };
}

const request = { chart: "backlog_h2", scope: SCOPE, dataDate: "2026-10-05", managementQuestion: "predictability" };
const has = (x: unknown, n: number): boolean => new RegExp("(?<![0-9.])" + n + "(?![0-9])").test(JSON.stringify(x));
const panel = (app: Awaited<ReturnType<typeof setup>>["app"], query = "?team=" + identifiantEquipe("team-a")) =>
  app.inject({ method: "GET", url: "/api/dashboards/backlog_age" + query, headers: AUTHOR });

async function sheetOf(app: Awaited<ReturnType<typeof setup>>["app"]) {
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: request });
  assert.equal(created.statusCode, 200, created.body);
  const read = await app.inject({ method: "GET", url: "/api/sheets/" + (created.json() as { id: string }).id, headers: AUTHOR });
  assert.equal(read.statusCode, 200, read.body);
  return read.json() as Record<string, any>;
}

test("Panel of one team: the backlog and portfolio figures of the team, synthetic dataset", async () => {
  const { app } = await setup();
  const r = await panel(app);
  assert.equal(r.statusCode, 200, r.body);
  assert.equal(r.json().dataset, "synthetic");
  assert.ok(has(r.json(), COUNT) && !has(r.json(), PORTFOLIO), r.body); // R-20261223-24: the portfolio line left the application
});

test("Panel of the whole product: every team, in the neutral order of the identifiers, never by value", async () => {
  const { app } = await setup();
  const r = await panel(app, "");
  assert.equal(r.statusCode, 200, r.body);
  const ids = ["team-a", "team-b"].map((t) => identifiantEquipe(t)).sort();
  assert.ok(ids.every((id) => r.body.includes(id)));
  assert.ok(r.body.indexOf(ids[0]) < r.body.indexOf(ids[1]));
});

test("Panel with masking off: figures and counts on synthetic data, closed on real data", async () => {
  const r = await panel((await setup()).app);
  assert.equal(r.statusCode, 200, r.body);
  assert.ok(has(r.json(), COUNT) && has(r.json(), 6007) && has(r.json(), 75.86) && !has(r.json(), PORTFOLIO), r.body);
  const { app, views } = await setup({ real: true });
  for (const query of ["", "?team=" + identifiantEquipe("team-a")]) {
    const closed = await panel(app, query);
    assert.deepEqual([closed.statusCode, closed.json()], [404, { error: "NOT_FOUND" }], query);
  }
  assert.ok(!views.read.includes("v_team_backlog_age"), views.read.join());
});

test("Draft from the panel: verdict of the server, three explanations, the question, the method face", async () => {
  const { app } = await setup();
  const sheet = await sheetOf(app);
  assert.equal(sheet.state, "draft");
  assert.equal(sheet.managementQuestion, "predictability");
  assert.ok(["confirmed", "not_settled", "refuted", "insufficient_sample"].includes(sheet.verdict));
  assert.deepEqual(sheet.explanations.map((e: { name: string }) => e.name).sort(), ["capacity", "dependencies", "unplanned_work"]);
  assert.ok(sheet.method.thresholds.some((t: { code: string }) => t.code === "h2_size"));
  assert.match(sheet.method.fingerprint, /^[0-9a-f]{64}$/);
});

test("Whole product refused: 400 INVALID_REQUEST, nothing stored", async () => {
  const { app, depot } = await setup();
  const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: { ...request, scope: "product" } });
  assert.deepEqual([r.statusCode, r.json()], [400, { error: "INVALID_REQUEST" }]);
  assert.equal(depot.fiches.size, 0);
  // the same request for one team is served
  assert.equal((await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: request })).statusCode, 200);
});

test("Threshold not set: 409 THRESHOLDS_NOT_SET, no draft", async () => {
  const { app, depot } = await setup({ skip: ["h2_size"] });
  const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: request });
  assert.deepEqual([r.statusCode, r.json()], [409, { error: "THRESHOLDS_NOT_SET" }]);
  assert.equal(depot.fiches.size, 0);
});

// R-1117 (author, 27/12): on real data backlog_h2 is closed, panel and sheet, until R-1123.
test("Filled panel on synthetic data: the five figures of the view, the view read, no masked cell (shipped list)", async () => {
  const { app, views } = await setup();
  const r = await panel(app);
  assert.equal(r.statusCode, 200, r.body);
  const answer = r.json() as { threshold: number | null; dataset: string; teams: Array<{ points: Array<{ backlog: Record<string, { state: string; value: number }> }> }> };
  assert.deepEqual([answer.threshold, answer.dataset], [null, "synthetic"]);
  const cells = answer.teams[0].points.at(-1)!.backlog;
  assert.deepEqual(
    ["items", "ageMeanDays", "ageMedianDays", "itemsOverYear", "sharePercent"].map((k) => [cells[k].state, cells[k].value]),
    [["value", COUNT], ["value", 420], ["value", 400], ["value", 6007], ["value", 75.86]],
  );
  assert.ok(views.read.includes("v_team_backlog_age"));
});

test("Kind closed (R-1117): the sheet of backlog_h2 is not drafted on real data with the shipped list, drafted on synthetic data", async () => {
  const { app, depot, views } = await setup({ real: true });
  const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: request });
  assert.deepEqual([r.statusCode, r.json()], [404, { error: "NOT_FOUND" }]);
  assert.equal(depot.fiches.size, 0);
  assert.ok(!views.read.includes("v_team_backlog_age"), views.read.join());
  const synthetic = await setup();
  assert.equal((await sheetOf(synthetic.app)).dataset, "synthetic");
});

test("Kind closed (R-1117): a stored and reviewed backlog_h2 draft is not published on real data", async () => {
  const { app, depot, views } = await setup({ real: true });
  const id = await depot.creer({ chart: "backlog_h2", scope: SCOPE, dataDate: "2026-10-05", createdBy: "agile-lead-1", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } });
  await depot.relire(id, "agile-lead-2");
  const r = await app.inject({ method: "POST", url: "/api/sheets/" + id + "/publish", headers: AUTHOR });
  assert.deepEqual([r.statusCode, r.json()], [404, { error: "NOT_FOUND" }]);
  assert.ok(!depot.appels.includes("publier"));
  assert.ok(!views.read.includes("v_team_backlog_age"), views.read.join());
});

test("Stricter gate kept: lead_cycle_h5 stays refused on real data (green before the code)", async () => {
  const { app, depot } = await setup({ real: true });
  const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: { ...request, chart: "lead_cycle_h5" } });
  assert.equal(r.statusCode, 404);
  assert.equal(depot.fiches.size, 0);
});

test("Coverage read on every hypothesis sheet (backlog_h2): above the demo coverage not measurable, at or under it judged", async () => {
  const work = async (coverageMin: number) => (await sheetOf((await setup({ coverageMin })).app)).explanations.find((e: { name: string }) => e.name === "unplanned_work");
  const above = await work(80);
  assert.deepEqual([above.state, above.reason], ["not_measurable", "defects_team_coverage_insufficient"]);
  const under = await work(75);
  assert.deepEqual([under.state, under.reason], ["not_ruled_out", "no_adopted_threshold"]);
});

test("Coverage read on every hypothesis sheet (lead_cycle_h1, lead_cycle_h5): the same two cases", async () => {
  for (const chart of ["lead_cycle_h1", "lead_cycle_h5"]) {
    const work = async (coverageMin: number) => {
      const { app } = await setup({ coverageMin });
      const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: { ...request, chart } });
      assert.equal(created.statusCode, 200, created.body);
      const read = await app.inject({ method: "GET", url: "/api/sheets/" + (created.json() as { id: string }).id, headers: AUTHOR });
      return (read.json() as { explanations: Array<{ name: string; state: string; reason?: string }> }).explanations.find((e) => e.name === "unplanned_work")!;
    };
    const above = await work(80);
    assert.deepEqual([above.state, above.reason], ["not_measurable", "defects_team_coverage_insufficient"], chart);
    const under = await work(75);
    assert.deepEqual([under.state, under.reason], ["not_ruled_out", "no_adopted_threshold"], chart);
  }
});

// Cases added after the clarified spec (9d69bb2a3): design D5 (the list given by the test), D6 (team share, coverage threshold absent).
const CHARTS = ["backlog_h2", "lead_cycle_h1", "lead_cycle_h5"];
const unplanned = (sheet: Record<string, any>) => sheet.explanations.find((e: { name: string }) => e.name === "unplanned_work");

async function draft(app: Awaited<ReturnType<typeof setup>>["app"], chart: string) {
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: { ...request, chart } });
  assert.equal(created.statusCode, 200, chart + " " + created.body);
  return (await app.inject({ method: "GET", url: "/api/sheets/" + (created.json() as { id: string }).id, headers: AUTHOR })).json() as Record<string, any>;
}

test("Team share masked under a sufficient coverage: not measurable, masked, on the three sheet kinds", async () => {
  for (const chart of CHARTS) {
    const { app, views } = await validated({ dataset: "synthetic", threshold: 5, coverageMin: 75 });
    views.teamShareMasked = true;
    const got = unplanned(await draft(app, chart));
    assert.deepEqual([got.state, got.reason], ["not_measurable", "masked"], chart);
  }
});

test("No coverage threshold frozen on synthetic data: the draft is created, coverage insufficient, the view not read", async () => {
  for (const chart of CHARTS) {
    const { app, views } = await setup({ skip: ["defects_team_coverage_min"] });
    const got = unplanned(await draft(app, chart));
    assert.deepEqual([got.state, got.reason], ["not_measurable", "defects_team_coverage_insufficient"], chart);
    assert.ok(!views.read.includes("v_team_unplanned_share"), chart);
  }
});

// The list of validated kinds is given by the test (design D5). The name of the dependency, realDataSheetKinds, is the tester's hypothesis.
// `threshold` is the number under which counts are masked, null (default) with masking off (masking-optional).
async function validated(opts: { masked?: boolean; skip?: string[]; threshold?: number; dataset?: "real" | "synthetic"; coverageMin?: number } = {}) {
  const depot = new DepotMemoire();
  for (const [code, value] of SEUILS) {
    if (!opts.skip?.includes(code)) await depot.ajouterSeuil({ code, value: code === "defects_team_coverage_min" ? (opts.coverageMin ?? value) : value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  }
  const views = new Views(opts.masked);
  const lireSeuil = async () => opts.threshold ?? null;
  const mode = { jeu: opts.dataset ?? ("real" as const) };
  const dependencies = { acces: views, contrat, lireSeuil, depot, identifiantEquipe, mode, realDataSheetKinds: ["lead_cycle_h1", "backlog_h2"] };
  const service = creerCalculCorps(dependencies);
  const { app } = construireServeur({
    contrat,
    acces: views,
    lireSeuil,
    journal: false,
    tableaux: { ...creerCalculTableau({ ...dependencies, aujourdhui: () => "2026-10-05" }), mode, aujourdhui: () => "2026-10-05", readBacklog: createBacklogReader(dependencies) },
    fiches: { depot, calculerCorps: service.calculerCorps, verifierCreation: service.verifierCreation, verifierLecture: service.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-10-05" },
  });
  return { app, depot, views };
}

const full = { ...request, effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };

async function publish(app: Awaited<ReturnType<typeof validated>>["app"]) {
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: full });
  assert.equal(created.statusCode, 200, created.body);
  const url = "/api/sheets/" + (created.json() as { id: string }).id;
  const review = await app.inject({ method: "POST", url: url + "/review", headers: { "x-mothra-user": "agile-lead-2" }, payload: readContent() });
  assert.equal(review.statusCode, 200, review.body);
  const published = await app.inject({ method: "POST", url: url + "/publish", headers: AUTHOR });
  assert.equal(published.statusCode, 200, published.body);
  return published.json() as Record<string, any>;
}

const noCount = (x: unknown) => [COUNT, PORTFOLIO, 6007, 75.86].every((n) => !has(x, n));

test("Kind added since and validated, sheet of backlog_h2 on real data with masking off: published and frozen with its counts and share", async () => {
  const { app, depot } = await validated();
  const sheet = await publish(app);
  assert.equal(sheet.state, "published");
  const frozen = [...depot.fiches.values()][0].published?.content;
  for (const x of [sheet, frozen]) {
    assert.ok(has(x, COUNT) && has(x, 6007) && has(x, 75.86) && !has(x, PORTFOLIO), JSON.stringify(x));
    const text = JSON.stringify(x);
    for (const expected of ["420", "400", "2026-07-01|\"quarter\":3", "h2_size_lower"]) {
      assert.match(text, new RegExp(expected), expected);
    }
    assert.doesNotMatch(text, /sizeState|shareState/);
  }
});

test("Size masked, masking on: the sheet of backlog_h2 reads insufficient sample and holds no count", async () => {
  const { app } = await validated({ masked: true, threshold: 5 });
  const sheet = await publish(app);
  assert.equal(sheet.backlog.items.state, "masked");
  assert.equal(sheet.verdict, "insufficient_sample");
  assert.ok(noCount(sheet));
});

test("Validated kind whose thresholds are not frozen, coverage threshold included on real data: 409, no view read, nothing stored", async () => {
  for (const code of ["h2_age", "defects_team_coverage_min"]) {
    const { app, depot, views } = await validated({ skip: [code] });
    const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: full });
    assert.deepEqual([r.statusCode, r.json()], [409, { error: "THRESHOLDS_NOT_SET" }], code);
    assert.deepEqual(views.read, [], code);
    assert.equal(depot.fiches.size, 0, code);
  }
});
test("the start wiring never gives another list of validated kinds (static, green before the code)", () => {
  const src = new URL("../src/", import.meta.url);
  const passing = (readdirSync(src, { recursive: true }) as string[])
    .filter((f) => f.endsWith(".ts") && f !== "fiches/corps.ts")
    .filter((f) => /realDataSheetKinds|REAL_DATA_SHEET_KINDS\s*:/.test(readFileSync(new URL(f, src), "utf8")));
  assert.deepEqual(passing, []);
});

// Spec 1ee188945 (R-20261222-130): a zero or full share and a masked one give the same answer, on either dataset, when masking is on
// (R-20261222-160: with masking off the figure is shown as it is).
test("Zero share and masked share read alike: panel then sheet, synthetic and real", async () => {
  for (const real of [false, true]) {
    const answers = async (mode: "zero" | "full" | "masked") => {
      const dataset = real ? ("real" as const) : ("synthetic" as const);
      const forPanel = await validated({ dataset, threshold: 5 });
      forPanel.views.overYear = mode;
      const shown = await panel(forPanel.app);
      assert.equal(shown.statusCode, real ? 404 : 200, shown.body); // R-1117: the panel is closed on real data
      if (real) {
        assert.deepEqual(shown.json(), { error: "NOT_FOUND" }, mode);
        assert.ok(!forPanel.views.read.includes("v_team_backlog_age"), mode);
      }
      const forSheet = await validated({ dataset, threshold: 5 });
      forSheet.views.overYear = mode;
      const { id: _id, ...sheet } = await sheetOf(forSheet.app);
      return { panel: shown.json(), sheet };
    };
    const masked = await answers("masked");
    const label = real ? "real" : "synthetic";
    for (const mode of ["zero", "full"] as const) {
      const got = await answers(mode);
      assert.deepEqual(got.panel, masked.panel, label + " panel " + mode);
      assert.deepEqual(got.sheet, masked.sheet, label + " sheet " + mode);
    }
  }
});

test("Unplanned team share of 0 or 100: not measurable and masked, the same sheet as a masked share", async () => {
  for (const chart of CHARTS) {
    const answer = async (share: number | "masked") => {
      const { app, views } = await validated({ dataset: "synthetic", threshold: 5, coverageMin: 75 });
      if (share === "masked") views.teamShareMasked = true;
      else views.teamShare = share;
      const { id: _id, ...sheet } = await draft(app, chart);
      return sheet;
    };
    const masked = await answer("masked");
    for (const share of [0, 100]) {
      const got = await answer(share);
      assert.deepEqual([unplanned(got).state, unplanned(got).reason], ["not_measurable", "masked"], chart + " " + share);
      assert.deepEqual(got, masked, chart + " " + share);
    }
  }
});

test("With masking on, a zero or full coverage is read as masked: coverage insufficient", async () => {
  for (const coverage of [0, 100]) {
    const { app, views } = await validated({ dataset: "synthetic", threshold: 5, coverageMin: 75 });
    views.coverage = coverage;
    const got = unplanned(await draft(app, "backlog_h2"));
    assert.deepEqual([got.state, got.reason], ["not_measurable", "defects_team_coverage_insufficient"], String(coverage));
  }
});

test("With masking off, a full coverage is shown and judged as it is", async () => {
  const { app, views } = await setup({ coverageMin: 75 });
  views.coverage = 100;
  assert.equal(unplanned(await draft(app, "backlog_h2")).state, "not_ruled_out");
});
