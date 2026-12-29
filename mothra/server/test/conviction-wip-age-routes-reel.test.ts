// The WIP-age conviction (change mothra-conviction-wip-age), task 7.2, P2 of the review of 38c086bdb: on the real dataset the sheet kind `wip_age` is not served and the
// ROUTE answers 404 NOT_FOUND (D9), never 400, never 200, with nothing stored and no view read. The service test (conviction-wip-age-service.test.ts) admits two error classes; this one fixes
// the answer of the route itself. Real storage code of the routes over the storage double, no database. Invented figures.
// Scenario: "Real dataset before the gate". Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const AUTEUR = { "x-mothra-user": "agile-lead-1" };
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
  async lireVue(vue: Vue): Promise<LigneBase[]> {
    this.lues.push(vue.name);
    return [];
  }
}

async function monter(mode: ModeDonnees) {
  const depot = new DepotMemoire();
  for (const [code, value] of SEPT) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  const acces = new AccesEnregistre();
  const calcul = creerCalculCorps({ acces, contrat, lireSeuil: async () => 5, depot, identifiantEquipe: (x) => x, mode });
  const { app } = construireServeur({
    contrat,
    acces,
    lireSeuil: async () => 5,
    journal: false,
    fiches: {
      depot,
      calculerCorps: calcul.calculerCorps,
      verifierCreation: calcul.verifierCreation,
      verifierLecture: calcul.verifierLecture,
      motifsNoms: [],
      aujourdhui: () => "2026-11-12",
    },
  });
  return { app, depot, acces };
}

const CREATION = { chart: "wip_age", scope: "product", dataDate: "2026-10-05", managementQuestion: "predictability", effect: { text: "Effect.", lang: "en" }, cause: { text: "Cause.", lang: "en" } };

test("scenario Real dataset before the gate: POST /api/sheets of a wip_age sheet answers 404 NOT_FOUND on the real dataset, stores nothing and reads no view", async () => {
  const { app, depot, acces } = await monter(REEL);
  const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTEUR, payload: CREATION });
  assert.equal(r.statusCode, 404);
  assert.deepEqual(r.json(), { error: "NOT_FOUND" });
  assert.equal(depot.fiches.size, 0, "nothing stored");
  assert.deepEqual(acces.lues, [], "no view read");
  await app.close();
});

test("scenario Real dataset before the gate: the same request is accepted on the synthetic dataset (the 404 is the real dataset's alone)", async () => {
  const { app, depot } = await monter(SYNTHETIQUE);
  const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTEUR, payload: CREATION });
  assert.equal(r.statusCode, 200);
  assert.equal(depot.fiches.size, 1);
  await app.close();
});
