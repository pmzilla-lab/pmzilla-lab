// The WIP-age conviction (change mothra-conviction-wip-age), task 7.1: the server rows of slice 0 on a `wip_age` sheet, written against the SERVICE LAYER of the kind with
// a store double, before the page (task 7.2): the routes keep refusing `wip_age` as a kind outside the closed list (400, nothing stored; mothra/server/test/conviction-wip-age-cache.test.ts
// stays as it is until 7.2) and these rows run through the routes only from task 7.2. No database, no route, no real data; invented figures.
//
// Interface the rows expect of the service layer (to be written by task 7.1; a different shape is a spec question, not a reason to loosen a row):
//   mothra/server/src/fiches/age-travail.ts exports `creerServiceAgeTravail(dep: DependancesCorps)`, the same dependencies as `creerCalculCorps` (access, contract, threshold, store, mode, refusal list),
//   returning `{ verifierCreation(entree), calculerCorps(contexte) }`. `verifierCreation` refuses before any read or write: a request that carries a query text or a threshold value
//   (any property of the entry beyond chart, scope and dataDate), a team scope, a component scope while no component is collected, the real dataset (FicheNonServie, the route's 404), a missing
//   threshold of the seven (SeuilsNonFixes, the route's 409). `calculerCorps` reads v_wip_flow_weekly through the one masked path and hands it with the history to `corpsAgeTravailEnCours` and
//   `verdictAgeTravailEnCours` of the contract, and computes nothing else.
// Scenarios: "Free query refused", "Team scope refused", "Component scope before collection", "Product scope accepted", "Thresholds missing", "Minimum missing", "Real dataset before the gate",
// "Front receives computed body" (server side). Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { PorteeNonServie, SeuilsNonFixes } from "@mothra/contract";
import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { FicheNonServie } from "../src/fiches/corps.ts";
import { creerServiceAgeTravail } from "../src/fiches/age-travail.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const DATE = "2026-10-05";
const REEL: ModeDonnees = { jeu: "real" };
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic" };
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2],
  ["wip_inflow_ratio_balance_max", 1.1],
  ["wip_age_rise_min", 20],
  ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5],
  ["sample_p85_min_items", 20],
  ["wip_start_coverage_min", 80],
];

class AccesEnregistre implements AccesVues {
  lues: string[] = [];
  private readonly lignes: LigneBase[];
  constructor(lignes: LigneBase[] = []) {
    this.lignes = lignes;
  }
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.lues.push(vue.name);
    return vue.name === "v_wip_flow_weekly" ? this.lignes : [];
  }
}

const SEMAINES: LigneBase[] = [
  { week: "2026-W40", started_n: 12, finished_n: 9, abandoned_n: 5, defects_started_n: 6, defects_finished_n: 6, defects_abandoned_n: 5 },
  { week: "2026-W41", started_n: 15, finished_n: 10, abandoned_n: 6, defects_started_n: 7, defects_finished_n: 5, defects_abandoned_n: 5 },
  { week: "pooled_year", started_n: 27, finished_n: 19, abandoned_n: 11, defects_started_n: 13, defects_finished_n: 11, defects_abandoned_n: 10 },
];

async function depotAvec(codes: Array<[string, number]> = SEPT): Promise<DepotMemoire> {
  const depot = new DepotMemoire();
  for (const [code, value] of codes) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  return depot;
}

async function monter(mode: ModeDonnees, depot: DepotMemoire, acces = new AccesEnregistre(SEMAINES)) {
  const service = creerServiceAgeTravail({
    acces,
    contrat,
    lireSeuil: async () => 5,
    depot,
    identifiantEquipe: (x) => x,
    mode,
  });
  return { service, acces };
}

const entree = (extra: Record<string, unknown> = {}, scope = "product") => ({ chart: "wip_age", scope, dataDate: DATE, ...extra });

// ---- scenario Product scope accepted --------------------------------------------------------------------------------------------------------
test("scenario Product scope accepted: a creation at the product scope with the seven thresholds is checked; the body holds no team, person, key or name", async () => {
  const depot = await depotAvec();
  const { service } = await monter(SYNTHETIQUE, depot);
  await service.verifierCreation(entree());
  const corps = await service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: DATE });
  const texte = JSON.stringify(corps);
  // The contract carries explanations[].name (the five fixed explanation codes, read by the page): "name" is allowed there and only there, with those five values.
  assert.doesNotMatch(texte, /"(team|teams|person|ticketKey|key|assignee)"\s*:/);
  const noms: string[] = [];
  JSON.stringify(corps, (cle, valeur) => {
    if (cle === "name") noms.push(String(valeur));
    return valeur;
  });
  const CINQ = ["dormant_items_inflate_wip", "waiting_not_working", "larger_items_started", "capacity_change", "seasonal_dip"];
  for (const nom of noms) assert.ok(CINQ.includes(nom), "a name that is not one of the five explanations: " + nom);
  assert.match(texte, /2026-W40/);
});

// ---- scenario Free query refused --------------------------------------------------------------------------------------------------------------
for (const extra of [{ query: "select 1" }, { threshold: 1.3 }, { thresholds: { wip_age_rise_min: 10 } }, { sql: "x" }]) {
  test("scenario Free query refused: " + JSON.stringify(extra) + " is refused before any read or write, nothing computed or stored", async () => {
    const depot = await depotAvec();
    const { service, acces } = await monter(SYNTHETIQUE, depot);
    await assert.rejects(service.verifierCreation(entree(extra)), (e: unknown) => e instanceof Error && !(e instanceof SeuilsNonFixes) && !(e instanceof FicheNonServie));
    assert.deepEqual(acces.lues, []);
    assert.equal(depot.fiches.size, 0);
    assert.ok(!depot.appels.includes("creer"));
  });
}

// ---- scenarios Team scope refused and Component scope before collection ----------------------------------------------------------------------
test("scenario Team scope refused: team.<identifier> is refused, nothing read, nothing stored", async () => {
  const depot = await depotAvec();
  const { service, acces } = await monter(SYNTHETIQUE, depot);
  await assert.rejects(service.verifierCreation(entree({}, "team.alpha")), PorteeNonServie);
  assert.deepEqual(acces.lues, []);
  assert.equal(depot.fiches.size, 0);
});

test("scenario Component scope before collection: component.<identifier> is refused while no component is collected, nothing read, nothing stored", async () => {
  const depot = await depotAvec();
  const { service, acces } = await monter(SYNTHETIQUE, depot);
  await assert.rejects(service.verifierCreation(entree({}, "component.alpha")), PorteeNonServie);
  assert.deepEqual(acces.lues, []);
  assert.equal(depot.fiches.size, 0);
});

// ---- scenarios Thresholds missing and Minimum missing ------------------------------------------------------------------------------------------
for (const [manquant] of SEPT) {
  test("scenario " + (manquant === "wip_age_month_ends_min" ? "Minimum missing" : "Thresholds missing") + ": without " + manquant + " the creation check and the body answer SeuilsNonFixes (409 THRESHOLDS_NOT_SET)", async () => {
    const depot = await depotAvec(SEPT.filter(([code]) => code !== manquant));
    const { service } = await monter(SYNTHETIQUE, depot);
    await assert.rejects(service.verifierCreation(entree()), SeuilsNonFixes);
    await assert.rejects(service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: DATE }), SeuilsNonFixes);
    assert.equal(depot.fiches.size, 0);
  });
}

test("scenario Thresholds missing: a history that holds an unordered ratio pair is read as inconsistent thresholds, never a verdict", async () => {
  const depot = await depotAvec(SEPT.map(([code, v]) => (code === "wip_inflow_ratio_balance_max" ? [code, 1.2] : [code, v])) as Array<[string, number]>);
  const { service } = await monter(SYNTHETIQUE, depot);
  await assert.rejects(service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: DATE }), SeuilsNonFixes);
});

// ---- scenario Real dataset before the gate -----------------------------------------------------------------------------------------------------
test("scenario Real dataset before the gate: on the real dataset the creation check and the body refuse the kind (the route's 404), no view is read, nothing is stored", async () => {
  const depot = await depotAvec();
  const { service, acces } = await monter(REEL, depot);
  await assert.rejects(service.verifierCreation(entree()), FicheNonServie);
  await assert.rejects(service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: DATE }), FicheNonServie);
  assert.deepEqual(acces.lues, [], "no view read before the gate");
  assert.equal(depot.fiches.size, 0);
});

// ---- scenario Front receives computed body (server side) --------------------------------------------------------------------------------------
test("scenario Front receives computed body: the service layer calls corpsAgeTravailEnCours and verdictAgeTravailEnCours and holds no count, state or verdict of its own", () => {
  const source = readFileSync(new URL("../src/fiches/age-travail.ts", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/[^\n]*/g, "");
  assert.match(source, /corpsAgeTravailEnCours/);
  assert.match(source, /verdictAgeTravailEnCours/);
  for (const code of ["supported", "contradicted", "inconclusive", "insufficient_data", "not_measurable", "ruled_out"]) {
    assert.doesNotMatch(source, new RegExp('"' + code + '"'), "no verdict or state literal in the service layer: " + code);
  }
  assert.doesNotMatch(source, /\bMath\.|\.reduce\(|\.sort\(/, "no arithmetic of its own");
});

test("the routes serve the kind since task 7.2: wip_age is in the closed list of the contract (inverted from \"the routes still refuse the kind\", which its header made fall at 7.2)", async () => {
  const { SHEET_CHARTS } = await import("@mothra/contract/listes-fiche");
  assert.ok((SHEET_CHARTS as readonly string[]).includes("wip_age"));
});
