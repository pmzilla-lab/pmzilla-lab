// The kind wip_cycle_time through the routes (tasks 5.1 and 5.2), over the storage double, no database. Invented figures.
// Written before the code. Scenarios: "Free query refused", "Team scope refused", "Thresholds missing", "Unordered rank pair refused",
// "Minimum of pairs under 6 refused", "Real dataset before the gate", "View outside the generic route", "Body built in the service layer" (static).
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REAL: ModeDonnees = { jeu: "real" };
const SYNTHETIC: ModeDonnees = { jeu: "synthetic" };
const FIVE: Array<[string, number]> = [["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]];
const CREATION = { chart: "wip_cycle_time", scope: "product", dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };

class RecordedAccess implements AccesVues {
  read: string[] = [];
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.read.push(vue.name);
    return [];
  }
}

async function mount(mode: ModeDonnees, thresholds: Array<[string, number]> = FIVE) {
  const store = new DepotMemoire();
  for (const [code, value] of thresholds) await store.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const access = new RecordedAccess();
  const compute = creerCalculCorps({ acces: access, contrat, lireSeuil: async () => 5, depot: store, identifiantEquipe: (x) => x, mode });
  const { app } = construireServeur({
    contrat,
    acces: access,
    lireSeuil: async () => 5,
    journal: false,
    fiches: { depot: store, calculerCorps: compute.calculerCorps, verifierCreation: compute.verifierCreation, verifierLecture: compute.verifierLecture, motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const create = (extra: Record<string, unknown> = {}) => app.inject({ method: "POST", url: "/api/sheets", headers: AUTHOR, payload: { ...CREATION, ...extra } });
  const record = (code: string, value: number) => app.inject({ method: "POST", url: "/api/thresholds", headers: AUTHOR, payload: { code, value, setOn: "2026-11-10" } });
  return { app, store, access, create, record };
}

test("synthetic dataset: the product sheet is created and reads the two views only", async () => {
  const { app, store, access, create } = await mount(SYNTHETIC);
  const r = await create();
  assert.equal(r.statusCode, 200, r.body);
  assert.equal(store.fiches.size, 1);
  const got = await app.inject({ method: "GET", url: "/api/sheets/" + [...store.fiches.keys()][0], headers: AUTHOR });
  assert.equal(got.statusCode, 200, got.body);
  assert.deepEqual([...new Set(access.read)].sort(), ["v_wip_age_monthly", "v_wip_cycle_time_monthly"]);
  await app.close();
});

test("scenarios Free query refused and Team scope refused: 400 INVALID_REQUEST, nothing stored, no view read", async () => {
  const { app, store, access, create } = await mount(SYNTHETIC);
  for (const extra of [{ query: "x" }, { wip_cycle_rank_min: 0.2 }, { scope: "team.alpha" }, { scope: "component.alpha" }]) {
    const r = await create(extra);
    assert.equal(r.statusCode, 400, JSON.stringify(extra));
    assert.equal(r.json().error, "INVALID_REQUEST", JSON.stringify(extra));
  }
  assert.equal(store.fiches.size, 0);
  assert.deepEqual(access.read, []);
  await app.close();
});

test("scenario Thresholds missing: each of the five missing in turn answers 409 THRESHOLDS_NOT_SET and records nothing", async () => {
  for (const [missing] of FIVE) {
    const { app, store, create } = await mount(SYNTHETIC, FIVE.filter(([c]) => c !== missing));
    const r = await create();
    assert.equal(r.statusCode, 409, missing);
    assert.deepEqual(r.json(), { error: "THRESHOLDS_NOT_SET" }, missing);
    assert.equal(store.fiches.size, 0, missing);
    assert.equal(store.historique.length, 4, missing);
    await app.close();
  }
});

test("scenarios Unordered rank pair refused and Minimum of pairs under 6 refused, through the route of the history", async () => {
  const { app, store, record } = await mount(SYNTHETIC, [["wip_cycle_rank_min", 0.5]]);
  const pair = await record("wip_cycle_rank_null_max", 0.5);
  assert.equal(pair.statusCode, 400, pair.body);
  const five = await record("wip_cycle_pairs_min", 5);
  assert.equal(five.statusCode, 400, five.body);
  assert.equal(five.json().error, "INVALID_REQUEST");
  assert.equal(store.historique.length, 1);
  assert.equal((await record("wip_cycle_rank_null_max", 0.1)).statusCode, 200);
  assert.equal((await record("wip_cycle_pairs_min", 6)).statusCode, 200);
  await app.close();
});

test("scenario Real dataset before the gate: creation and reading answer 404 NOT_FOUND, nothing stored, no view read", async () => {
  const { app, store, access, create } = await mount(REAL);
  const r = await create();
  assert.equal(r.statusCode, 404);
  assert.deepEqual(r.json(), { error: "NOT_FOUND" });
  assert.equal(store.fiches.size, 0);
  const id = await store.creer({ ...CREATION, createdBy: "agile-lead-1" } as never);
  const got = await app.inject({ method: "GET", url: "/api/sheets/" + id, headers: AUTHOR });
  assert.equal(got.statusCode, 404);
  assert.deepEqual(got.json(), { error: "NOT_FOUND" });
  assert.deepEqual(access.read, []);
  await app.close();
});

test("scenario View outside the generic route: 404 UNKNOWN_VIEW on both datasets before any read", async () => {
  for (const mode of [SYNTHETIC, REAL]) {
    const { app, access } = await mount(mode);
    const r = await app.inject({ method: "GET", url: "/api/views/v_wip_cycle_time_monthly", headers: AUTHOR });
    assert.equal(r.statusCode, 404, mode.jeu);
    assert.deepEqual(r.json(), { error: "UNKNOWN_VIEW" }, mode.jeu);
    assert.deepEqual(access.read, [], mode.jeu);
    await app.close();
  }
});

test("scenario Body built in the service layer: no route and no front file calls the pairs, the rank or the verdict", () => {
  const files = (dir: URL): URL[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(new URL(e.name + "/", dir)) : [new URL(e.name, dir)]));
  for (const dir of [new URL("../src/routes/", import.meta.url), new URL("../../front/src/", import.meta.url)]) {
    for (const f of files(dir).filter((u) => u.pathname.endsWith(".ts"))) {
      assert.doesNotMatch(readFileSync(f, "utf8"), /\b(wipCycleTimePairs|wipCycleTimeVerdict|pairsRho|wipLevelSpread|rhoDeSpearman)\b/, f.pathname);
    }
  }
});
