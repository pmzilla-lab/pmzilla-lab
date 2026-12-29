// The WIP-age conviction (change mothra-conviction-wip-age), task 6.3, server side (design D6 ordered pair): the history refuses an
// unordered pair of ratio thresholds. The hidden-kind cases of this file fell at task 7.2, as their header said. Real storage code of the routes over the storage double, no database. Invented figures, no real data.
// Scenarios: "Unordered ratio pair refused", "Minimum of month ends under 6 refused". Replaces: nothing. Removal: permanent while the kind is served.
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
const SYNTHETIQUE: ModeDonnees = { jeu: "synthetic" };

class AccesVide implements AccesVues {
  async lireVue(_vue: Vue): Promise<LigneBase[]> {
    return [];
  }
}

function monter(depot: DepotMemoire, mode: ModeDonnees) {
  const acces = new AccesVide();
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
  return app;
}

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

// ---- scenario Minimum of month ends under 6 refused (task 6.5, R-20261219-18) ------------------------------------------------------------
test("scenario Minimum of month ends under 6 refused: writing wip_age_month_ends_min 5 answers 400 INVALID_REQUEST and stores nothing; 6 is accepted", async () => {
  const depot = new DepotMemoire();
  const app = monter(depot, SYNTHETIQUE);
  const refuse = await ecrire(app, "wip_age_month_ends_min", 5);
  assert.equal(refuse.statusCode, 400);
  assert.deepEqual(refuse.json(), { error: "INVALID_REQUEST" });
  assert.equal(depot.historique.length, 0, "nothing stored");
  const ok = await ecrire(app, "wip_age_month_ends_min", 6);
  assert.equal(ok.statusCode, 200);
  assert.equal(depot.historique.length, 1);
  await app.close();
});
