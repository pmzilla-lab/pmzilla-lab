// Fix of the end-of-slice review of slice 1 of mothra-conviction-wip-cycle-time (R-828, decision D4), written before the code: a sheet frozen with masking off,
// then read with masking on, sends no rho (a number computed on the months the masking now hides). Through the routes, over the storage double, no database.
// Invented figures, no team, no key. Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };
const THRESHOLDS: Array<[string, number]> = [["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]];
const CREATION = { chart: "wip_cycle_time", scope: "product", dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };
const MONTH_ENDS = ["2025-10-31", "2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30"];
// The fifth month has 3 finished items, under 5.
const SMALL = 4;

class Access implements AccesVues {
  private readonly wip: (i: number) => number;
  private readonly finished: (i: number) => number;

  constructor(wip = (i: number): number => 10 + i, finished = (i: number): number => (i === SMALL ? 3 : 31 + i)) {
    this.wip = wip;
    this.finished = finished;
  }

  async lireVue(vue: Vue): Promise<LigneBase[]> {
    if (vue.name === "v_wip_age_monthly") return MONTH_ENDS.map((month_end, i) => ({ month_end, wip_n: this.wip(i), start_unknown_n: 0 }));
    return MONTH_ENDS.map((month_end, i) => ({ month_end, finished_n: this.finished(i), median_cycle_days: 101 + i, p85_cycle_days: 201 + i }));
  }
}

test("a sheet frozen with masking off, then read with masking on: no rho is sent, and the small count is shown as masked", async () => {
  let threshold: number | null = null;
  const store = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await store.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const access = new Access();
  const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => threshold, depot: store, identifiantEquipe: (x) => x, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat,
    acces: access,
    lireSeuil: async () => threshold,
    journal: false,
    fiches: { depot: store, calculerCorps: compute.calculerCorps, verifierCreation: compute.verifierCreation, verifierLecture: compute.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: CREATION });
  assert.equal(created.statusCode, 200, created.body);
  const url = "/api/sheets/" + [...store.fiches.keys()][0];
  assert.equal((await app.inject({ method: "POST", url: url + "/review", headers: REVIEWER, payload: readContent() })).statusCode, 200);
  assert.equal((await app.inject({ method: "POST", url: url + "/publish", headers: AUTHOR })).statusCode, 200);

  const before = (await app.inject({ method: "GET", url, headers: AUTHOR })).json();
  assert.equal(before.rho, 1, "frozen with masking off");

  threshold = 5;
  const got = await app.inject({ method: "GET", url, headers: AUTHOR });
  assert.equal(got.statusCode, 200, got.body);
  const after = got.json();
  assert.equal(after.months[SMALL].finished.state, "masked");
  assert.equal(after.months[SMALL].medianCycle.state, "masked");
  assert.ok(after.rho === undefined || after.rho === null, "rho sent: " + after.rho);
  assert.deepEqual([after.verdict, after.verdictHidden, after.reasons], ["masked", "other_masking_setting", []]);
  await app.close();
});

// A sheet frozen with masking off over the given counts, read before and after masking is turned on at 5.
async function readFrozenThenMasked(access: Access) {
  let threshold: number | null = null;
  const store = new DepotMemoire();
  for (const [code, value] of THRESHOLDS) await store.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => threshold, depot: store, identifiantEquipe: (x) => x, mode: { jeu: "synthetic" } });
  const { app } = construireServeur({
    contrat,
    acces: access,
    lireSeuil: async () => threshold,
    journal: false,
    fiches: { depot: store, calculerCorps: compute.calculerCorps, verifierCreation: compute.verifierCreation, verifierLecture: compute.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: CREATION });
  assert.equal(created.statusCode, 200, created.body);
  const url = "/api/sheets/" + [...store.fiches.keys()][0];
  assert.equal((await app.inject({ method: "POST", url: url + "/review", headers: REVIEWER, payload: readContent() })).statusCode, 200);
  assert.equal((await app.inject({ method: "POST", url: url + "/publish", headers: AUTHOR })).statusCode, 200);
  const before = (await app.inject({ method: "GET", url, headers: AUTHOR })).json();
  threshold = 5;
  const got = await app.inject({ method: "GET", url, headers: AUTHOR });
  assert.equal(got.statusCode, 200, got.body);
  await app.close();
  return { before, after: got.json() };
}

test("a frozen sheet where masking hides only a count in progress: no rho is sent, the medians stay shown", async () => {
  const { before, after } = await readFrozenThenMasked(new Access((i) => (i === SMALL ? 3 : 10 + i), (i) => 31 + i));
  assert.equal(typeof before.rho, "number", "frozen with masking off");
  assert.equal(after.months[SMALL].wip.state, "masked");
  assert.equal(after.months[SMALL].finished.state, "value");
  assert.equal(after.months[SMALL].medianCycle.state, "value");
  assert.ok(after.rho === undefined || after.rho === null, "rho sent: " + after.rho);
  assert.deepEqual([after.verdict, after.verdictHidden, after.reasons], ["masked", "other_masking_setting", []]);
});

test("a frozen sheet where masking hides nothing: rho is sent as stored", async () => {
  const { before, after } = await readFrozenThenMasked(new Access((i) => 10 + i, (i) => 31 + i));
  assert.equal(typeof before.rho, "number", "frozen with masking off");
  assert.equal(after.rho, before.rho);
  for (const month of after.months) {
    assert.equal(month.wip.state, "value");
    assert.equal(month.medianCycle.state, "value");
  }
});
