// Amendment of the spec of need 1a (Q10, open question O3 applied; design BR3, table "Exit codes"): the write route refuses a release start with no Friday
// before the planned end of its first iteration with 422 RELEASE_START_NO_FRIDAY, on POST and on PUT, before any storage. Written first by the tester agent.
// Level U: a storage double that records every call. Scenario "No Friday, write refused": Saturday 2027-02-06, configured iteration length 7.
// Assumption of the tester, to confirm and never to weaken: the configured iteration length of the route is the option `bigRoom: { depot, longueurIteration }`
// (a number of days, the neutral 14 when absent), the deployment setting of the design; the first iteration of a written release starts on the release start.
import assert from "node:assert/strict";
import { test } from "node:test";

import { motifsDeNoms } from "@mothra/contract";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

const motifsNoms = motifsDeNoms(["Zorglub Martin"]);
const BASE = "/api/big-room/releases";

function depotEnregistreur() {
  const appels: string[] = [];
  const depot = new Proxy({}, {
    get: (_cible, propriete) => {
      if (propriete === "then" || typeof propriete === "symbol") return undefined;
      return async (..._args: unknown[]) => {
        appels.push(String(propriete));
        throw new Error("storage called");
      };
    },
  });
  return { depot, appels };
}

async function monter(longueurIteration: number) {
  const utilisateurs = new DepotMemoire();
  utilisateurs.utilisateurs.add("lead-a");
  utilisateurs.roles.set("lead-a", ["agile_lead", "author"]);
  const { depot, appels } = depotEnregistreur();
  const options = {
    contrat,
    acces: new AccesFictif([]),
    reglageSeuil: null,
    journal: { level: "info", stream: journalCapture().stream },
    fiches: { depot: utilisateurs, calculerCorps: async () => corpsSynthetique(), motifsNoms, reduite: false, aujourdhui: () => "2026-12-14" },
    bigRoom: { depot, longueurIteration },
  };
  const { app } = construireServeur(options as unknown as Parameters<typeof construireServeur>[0]);
  await app.ready();
  appels.length = 0;
  return { app, appels };
}

// Saturday 2027-02-06 to 2027-02-26, one iteration Monday-to-Friday after it: a well-formed calendar except for its start.
// Aligned on need 1b (requirement "The display name and the product are required at the creation of a release": an empty name is 400 INVALID_REQUEST): the two bodies carry a synthetic name and product.
const SANS_VENDREDI = { name: "R1", productId: "P1", debut: "2027-02-06", fin: "2027-02-26", iterations: [{ debut: "2027-02-06", fin: "2027-02-12" }, { debut: "2027-02-15", fin: "2027-02-26" }] };
const AVEC_VENDREDI = { name: "R1", productId: "P1", debut: "2027-02-01", fin: "2027-02-26", iterations: [{ debut: "2027-02-01", fin: "2027-02-12" }, { debut: "2027-02-15", fin: "2027-02-26" }] };

for (const [methode, url] of [["POST", BASE], ["PUT", BASE + "/1"]] as const) {
  test(`${methode}: a start with no Friday (Saturday 2027-02-06, length 7) is 422 RELEASE_START_NO_FRIDAY and reaches no storage`, async () => {
    const { app, appels } = await monter(7);
    try {
      const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": "lead-a" }, payload: SANS_VENDREDI });
      assert.equal(r.statusCode, 422);
      assert.deepEqual(r.json(), { error: "RELEASE_START_NO_FRIDAY" });
      assert.deepEqual(appels, [], "a refusal is decided before any read or write");
    } finally {
      await app.close();
    }
  });

  test(`${methode}: a start holding a Friday before the planned end of the first iteration is not refused for that code (it reaches the storage)`, async () => {
    const { app, appels } = await monter(7);
    try {
      const r = await app.inject({ method: methode, url, headers: { "x-mothra-user": "lead-a" }, payload: AVEC_VENDREDI });
      assert.notDeepEqual(r.json(), { error: "RELEASE_START_NO_FRIDAY" });
      assert.ok(appels.length >= 1, "the storage is reached");
    } finally {
      await app.close();
    }
  });
}

test("with the neutral length (14 days) every start holds a Friday: the same Saturday start is not refused for that code", async () => {
  const { app } = await monter(14);
  try {
    const r = await app.inject({ method: "POST", url: BASE, headers: { "x-mothra-user": "lead-a" }, payload: SANS_VENDREDI });
    assert.notDeepEqual(r.json(), { error: "RELEASE_START_NO_FRIDAY" });
  } finally {
    await app.close();
  }
});
