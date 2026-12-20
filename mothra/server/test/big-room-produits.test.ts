// Unit tests of `GET /api/big-room/products` (mothra-bigroom-release-calendar, need 1b): the active products and value streams offered to the organiser for the release
// form, names and identifiers only (no team), reserved to the account role agile_lead. Own tests of the code of the task; the storage is a double, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { MATRICE_DROITS } from "../src/routes/serveur.ts";
import { DepotOrganisationMemoire, appeler, monter, motifsNoms } from "./organisation-aide.ts";

const URL_PRODUITS = "/api/big-room/products";

async function avecProduits() {
  // The release storage is not used by this route: stubs that refuse, so that the registration of the routes is satisfied.
  const refuse = async (): Promise<never> => {
    throw new Error("not used");
  };
  const depot = Object.assign(new DepotOrganisationMemoire(), { lireReleases: refuse, creerRelease: refuse, modifierRelease: refuse });
  depot.produits.push(
    { id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v1", name: "VS1", retired: false, teams: ["team-a"] }, { id: "v2", name: "VS2", retired: true, teams: [] }] },
    { id: "p2", name: "P2", retired: true, valueStreams: [{ id: "v3", name: "VS3", retired: false, teams: [] }] },
  );
  const m = await monter({ bigRoom: { depot, motifsNoms } });
  return m;
}

test("the route is classified for the organiser, like the read of the releases", () => {
  assert.equal(MATRICE_DROITS["GET " + URL_PRODUITS], "read_big_room_release");
});

test("the organiser reads the active products and active value streams, without any team", async () => {
  const { app } = await avecProduits();
  const r = await appeler(app, "GET", URL_PRODUITS, "lead-a");
  assert.equal(r.statut, 200, r.brut);
  assert.deepEqual(r.corps, { products: [{ id: "p1", name: "P1", valueStreams: [{ id: "v1", name: "VS1" }] }] });
  assert.ok(!r.brut.includes("team-a"));
  await app.close();
});

test("an account without the role agile_lead is refused 403 ROLE_REQUIRED", async () => {
  const { app } = await avecProduits();
  for (const utilisateur of ["admin-a", "guest-a"]) {
    const r = await appeler(app, "GET", URL_PRODUITS, utilisateur);
    assert.equal(r.statut, 403, utilisateur);
    assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" });
  }
  await app.close();
});
