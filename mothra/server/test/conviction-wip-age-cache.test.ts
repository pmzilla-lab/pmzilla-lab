// The WIP-age conviction (change mothra-conviction-wip-age), task 6.3, server side (design D6 ordered pair, D11 exposure of the kind, H-15): before
// the page of the kind (task 7.2) the server refuses `wip_age` as a kind outside the closed list, on both datasets, and the history refuses an
// unordered pair of ratio thresholds. Real storage code of the routes over the storage double, no database. Invented figures, no real data.
// Scenarios: "Kind hidden before its page", "Unordered ratio pair refused". Replaces: nothing. Removal: the hidden-kind cases fall at task 7.2.
import assert from "node:assert/strict";
import { test } from "node:test";

import type { Vue } from "@mothra/contract";

import type { AccesVues, LigneBase } from "../src/db/acces.ts";
import { creerCalculCorps } from "../src/fiches/corps.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import type { ModeDonnees } from "../src/service.ts";
import { contrat, refusReel, refusSynthetique } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

const AUTEUR = { "x-mothra-user": "agile-lead-1" };
const REEL: ModeDonnees = { jeu: "real", comptesAutorises: false };
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic", comptesAutorises: true };
const DATE = "2026-10-05";

class AccesVide implements AccesVues {
  async lireVue(_vue: Vue): Promise<LigneBase[]> {
    return [];
  }
}

// The seven thresholds of the kind recorded: the only reason left to refuse a creation of the kind is that it is hidden.
const SEPT: Array<[string, number]> = [
  ["wip_inflow_ratio_min", 1.2],
  ["wip_inflow_ratio_balance_max", 1.1],
  ["wip_age_rise_min", 20],
  ["wip_age_month_ends_min", 6],
  ["wip_age_trend_rank_min", 0.5],
  ["sample_p85_min_items", 20],
  ["wip_start_coverage_min", 80],
];

async function depotAvecSept(): Promise<DepotMemoire> {
  const depot = new DepotMemoire();
  for (const [code, value] of SEPT) await depot.ajouterSeuil({ code, value, setOn: "2026-10-27", setBy: "author-1", setByRole: "author" });
  return depot;
}

function monter(depot: DepotMemoire, mode: ModeDonnees) {
  const refus = mode.jeu === "real" ? refusReel() : refusSynthetique();
  const acces = new AccesVide();
  const calcul = creerCalculCorps({ acces, contrat, seuil: 5, depot, identifiantEquipe: (x) => x, mode, refus });
  const { app } = construireServeur({
    contrat,
    acces,
    reglageSeuil: null,
    journal: false,
    refus,
    fiches: {
      depot,
      calculerCorps: calcul.calculerCorps,
      verifierCreation: calcul.verifierCreation,
      verifierLecture: calcul.verifierLecture,
      motifsNoms: [],
      reduite: mode.jeu === "real",
      aujourdhui: () => "2026-11-12",
    },
  });
  return app;
}

// ---- scenario Kind hidden before its page ------------------------------------------------------------------------------------------------
for (const [nom, mode] of [["synthetic", SYNTHETIQUE], ["real", REEL]] as const) {
  test("scenario Kind hidden before its page: a creation of kind wip_age answers 400 INVALID_REQUEST and stores nothing, on the " + nom + " dataset, whatever the scope", async () => {
    const depot = await depotAvecSept();
    const app = monter(depot, mode);
    for (const scope of ["product", "team.alpha", "component.alpha"]) {
      const r = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTEUR, payload: { chart: "wip_age", scope, dataDate: DATE } });
      assert.equal(r.statusCode, 400, scope);
      assert.deepEqual(r.json(), { error: "INVALID_REQUEST" }, scope);
    }
    assert.equal(depot.fiches.size, 0, "nothing stored");
    assert.ok(!depot.appels.includes("creer"));
    await app.close();
  });
}

test("scenario Kind hidden before its page: a creation of the kind is refused like any other kind outside the list: the same status and the same body", async () => {
  const depot = await depotAvecSept();
  const app = monter(depot, SYNTHETIQUE);
  const inconnu = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTEUR, payload: { chart: "lead-cycle", scope: "product", dataDate: DATE } });
  const cache = await app.inject({ method: "POST", url: "/api/sheets", headers: AUTEUR, payload: { chart: "wip_age", scope: "product", dataDate: DATE } });
  assert.equal(cache.statusCode, inconnu.statusCode);
  assert.deepEqual(cache.json(), inconnu.json());
  await app.close();
});

test("scenario Kind hidden before its page: no request on the kind answers 500; a sheet of the kind found in the storage is read as an invalid request, with no body", async () => {
  const depot = await depotAvecSept();
  // A sheet of the kind that no route could create (written to the storage double directly): its reading is refused, never a 500.
  const id = await depot.creer({ chart: "wip_age", scope: "product", dataDate: DATE, createdBy: "agile-lead-1" });
  const app = monter(depot, SYNTHETIQUE);
  const r = await app.inject({ method: "GET", url: "/api/sheets/" + id });
  assert.ok(r.statusCode < 500, "status " + String(r.statusCode));
  assert.equal(r.statusCode, 400);
  assert.deepEqual(r.json(), { error: "INVALID_REQUEST" });
  await app.close();
});

// ---- scenario Unordered ratio pair refused -----------------------------------------------------------------------------------------------
const ecrire = (app: ReturnType<typeof monter>, code: string, value: number) =>
  app.inject({ method: "POST", url: "/api/thresholds", headers: AUTEUR, payload: { code, value, setOn: "2026-11-10" } });

test("scenario Unordered ratio pair refused: balance_max 1.2 while ratio_min is 1.2 answers 400 INVALID_REQUEST, stores nothing; 1.1 is accepted", async () => {
  const depot = new DepotMemoire();
  const app = monter(depot, SYNTHETIQUE);
  assert.equal((await ecrire(app, "wip_inflow_ratio_min", 1.2)).statusCode, 200);
  const avant = structuredClone(depot.historique);
  const refuse = await ecrire(app, "wip_inflow_ratio_balance_max", 1.2);
  assert.equal(refuse.statusCode, 400);
  assert.deepEqual(refuse.json(), { error: "INVALID_REQUEST" });
  assert.deepEqual(depot.historique, avant, "nothing stored");
  const plus = await ecrire(app, "wip_inflow_ratio_balance_max", 1.3);
  assert.equal(plus.statusCode, 400);
  assert.deepEqual(depot.historique, avant, "nothing stored");
  const ok = await ecrire(app, "wip_inflow_ratio_balance_max", 1.1);
  assert.equal(ok.statusCode, 200);
  assert.equal(depot.historique.length, avant.length + 1);
  await app.close();
});

test("scenario Unordered ratio pair refused: the other order of writing is refused as well (the minimum written under the balance maximum)", async () => {
  const depot = new DepotMemoire();
  const app = monter(depot, SYNTHETIQUE);
  assert.equal((await ecrire(app, "wip_inflow_ratio_balance_max", 1.3)).statusCode, 200);
  const avant = structuredClone(depot.historique);
  const refuse = await ecrire(app, "wip_inflow_ratio_min", 1.3);
  assert.equal(refuse.statusCode, 400);
  assert.deepEqual(refuse.json(), { error: "INVALID_REQUEST" });
  assert.deepEqual(depot.historique, avant);
  assert.equal((await ecrire(app, "wip_inflow_ratio_min", 1.4)).statusCode, 200);
  await app.close();
});
