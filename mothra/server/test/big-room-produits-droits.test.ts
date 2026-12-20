// Tests U of `GET /api/big-room/products` (mothra-bigroom-release-calendar, need 1b), written by the tester agent after the code: what the tests of the task do not pin.
// Requirement "The organiser reads the active products and value streams for the release form" (spec mothra-bigroom-preparation): right refused (403 ROLE_REQUIRED, the
// designated administrator included), active ones only, identifier and name only, no team, no account identifier, no person name. Synthetic data; the storage is a double.
import assert from "node:assert/strict";
import { test } from "node:test";

import { DepotOrganisationMemoire, appeler, monter, motifsNoms } from "./organisation-aide.ts";

const URL_PRODUITS = "/api/big-room/products";

async function avec(remplir: (depot: DepotOrganisationMemoire) => void) {
  const refuse = async (): Promise<never> => {
    throw new Error("not used");
  };
  const depot = Object.assign(new DepotOrganisationMemoire(), { lireReleases: refuse, creerRelease: refuse, modifierRelease: refuse });
  remplir(depot);
  return monter({ bigRoom: { depot, motifsNoms } });
}

test("Right refused: an unknown account and the other synthetic roles are refused, the answer carries no product", async () => {
  const { app } = await avec((d) => d.produits.push({ id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v1", name: "VS1", retired: false, teams: ["team-a"] }] }));
  for (const [utilisateur, code] of [["admin-a", "ROLE_REQUIRED"], ["guest-a", "ROLE_REQUIRED"], ["inconnu-z", "UNKNOWN_USER"]] as const) {
    const r = await appeler(app, "GET", URL_PRODUITS, utilisateur);
    assert.equal(r.statut, 403, utilisateur);
    assert.deepEqual(r.corps, { error: code }, utilisateur);
    assert.ok(!r.brut.includes("P1") && !r.brut.includes("VS1"), utilisateur);
  }
  await app.close();
});

test("Right granted to every account holding agile_lead (admin-lead holds admin and agile_lead), not to the author alone", async () => {
  const { app } = await avec((d) => d.produits.push({ id: "p1", name: "P1", retired: false, valueStreams: [] }));
  for (const utilisateur of ["lead-a", "admin-lead"]) {
    const r = await appeler(app, "GET", URL_PRODUITS, utilisateur);
    assert.equal(r.statut, 200, utilisateur + " " + r.brut);
  }
  await app.close();
});

test("Active products and value streams only: a retired value stream of an active product and the value streams of a retired product are never served", async () => {
  const { app } = await avec((d) =>
    d.produits.push(
      { id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v1", name: "VS1", retired: false, teams: [] }, { id: "v2", name: "VS2", retired: true, teams: [] }] },
      { id: "p2", name: "P2", retired: true, valueStreams: [{ id: "v3", name: "VS3", retired: false, teams: [] }] },
    ),
  );
  const r = await appeler(app, "GET", URL_PRODUITS, "lead-a");
  assert.equal(r.statut, 200, r.brut);
  assert.deepEqual(r.corps, { products: [{ id: "p1", name: "P1", valueStreams: [{ id: "v1", name: "VS1" }] }] });
  for (const interdit of ["VS2", "P2", "VS3"]) assert.ok(!r.brut.includes(interdit), interdit);
  await app.close();
});

test("An active product with only retired value streams is served with an empty list; no product at all gives an empty list", async () => {
  const un = await avec((d) => d.produits.push({ id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v2", name: "VS2", retired: true, teams: [] }] }));
  const r = await appeler(un.app, "GET", URL_PRODUITS, "lead-a");
  assert.deepEqual(r.corps, { products: [{ id: "p1", name: "P1", valueStreams: [] }] });
  await un.app.close();
  const aucun = await avec(() => undefined);
  const vide = await appeler(aucun.app, "GET", URL_PRODUITS, "lead-a");
  assert.equal(vide.statut, 200, vide.brut);
  assert.deepEqual(vide.corps, { products: [] });
  await aucun.app.close();
});

test("No team, account identifier or person name: every level holds its identifier and name only", async () => {
  const { app } = await avec((d) =>
    d.produits.push({ id: "p1", name: "P1", retired: false, valueStreams: [{ id: "v1", name: "VS1", retired: false, teams: ["team-a", "team-b"] }, { id: "v4", name: "VS4", retired: false, teams: [] }] }),
  );
  const r = await appeler(app, "GET", URL_PRODUITS, "lead-a");
  const corps = r.corps as { products: Array<Record<string, unknown> & { valueStreams: Array<Record<string, unknown>> }> };
  for (const produit of corps.products) {
    assert.deepEqual(Object.keys(produit).sort(), ["id", "name", "valueStreams"]);
    for (const flux of produit.valueStreams) assert.deepEqual(Object.keys(flux).sort(), ["id", "name"]);
  }
  for (const interdit of ["team-a", "team-b", "lead-a", "admin-a", "retired", "teams"]) assert.ok(!r.brut.includes(interdit), interdit);
  await app.close();
});

test("The route only reads: a POST on it is not served", async () => {
  const { app } = await avec(() => undefined);
  const r = await appeler(app, "POST", URL_PRODUITS, "lead-a", {});
  assert.ok(r.statut === 404 || r.statut === 405, String(r.statut));
  await app.close();
});
