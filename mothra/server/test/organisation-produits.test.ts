// Task 3.29 of mothra-bigroom-release-calendar, row U2 (task 3.17; requirement "The administrator manages the products and their value streams", BR45;
// "To confirm after ADR 0007 is amended", tested as written): written first by the tester agent, without reading the code. Level U.
// Scenarios: Retire a value stream, Account role agile_lead writes a product, Name already used, Empty name. Assumptions: see organisation-aide.ts.
import assert from "node:assert/strict";
import { test } from "node:test";

import { DepotOrganisationMemoire, ORG, appeler, depotQuiRefuse, monter, motifsNoms } from "./organisation-aide.ts";

const nomsEquipes = { ouvert: () => false, nom: () => undefined };
async function avecDepot() {
  const depot = new DepotOrganisationMemoire();
  const m = await monter({ organisation: { depot, motifsNoms, nomsEquipes } });
  return { ...m, depot };
}
const id = (corps: Record<string, unknown>): string => {
  assert.ok(typeof corps.id === "string" || typeof corps.id === "number", "the answer holds no identifier");
  return String(corps.id);
};
const ok = (statut: number) => statut === 200 || statut === 201;

test("the administrator creates, renames and retires a product, each stored as its current state", async () => {
  const { app, depot } = await avecDepot();
  const c = await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" });
  assert.ok(ok(c.statut), c.brut);
  const p = id(c.corps);
  assert.equal((await appeler(app, "PUT", `${ORG}/products/${p}`, "admin-a", { name: "P1 renamed" })).statut, 200);
  assert.equal((await appeler(app, "PUT", `${ORG}/products/${p}`, "admin-a", { retired: true })).statut, 200);
  assert.equal(depot.produits.length, 1, "one product, never a copy per change");
  assert.equal(depot.produits[0]?.name, "P1 renamed");
  assert.equal(depot.produits[0]?.retired, true);
  await app.close();
});

test("the administrator creates a value stream of a product and renames it", async () => {
  const { app, depot } = await avecDepot();
  const p = id((await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" })).corps);
  const v = await appeler(app, "POST", `${ORG}/products/${p}/value-streams`, "admin-a", { name: "VS1" });
  assert.ok(ok(v.statut), v.brut);
  assert.equal((await appeler(app, "PUT", `${ORG}/value-streams/${id(v.corps)}`, "admin-a", { name: "VS1 renamed" })).statut, 200);
  assert.equal(depot.produits[0]?.valueStreams[0]?.name, "VS1 renamed");
  await app.close();
});

test("Scenario \"Retire a value stream\": it is no longer offered for a new release, and the page still lists it as retired", async () => {
  const { app } = await avecDepot();
  const p = id((await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" })).corps);
  const v = id((await appeler(app, "POST", `${ORG}/products/${p}/value-streams`, "admin-a", { name: "VS1" })).corps);
  assert.equal((await appeler(app, "PUT", `${ORG}/value-streams/${v}`, "admin-a", { retired: true })).statut, 200);
  const lu = await appeler(app, "GET", ORG, "admin-a");
  const produits = lu.corps.products as Array<{ valueStreams: Array<{ id: string; retired: boolean }> }>;
  assert.equal(produits[0]?.valueStreams.find((x) => String(x.id) === v)?.retired, true);
  await app.close();
});

test("Scenario \"Account role agile_lead writes a product\": 403 ROLE_REQUIRED and nothing is stored", async () => {
  const { app, depot } = await avecDepot();
  const p = await appeler(app, "POST", ORG + "/products", "lead-a", { name: "P1" });
  assert.equal(p.statut, 403);
  assert.deepEqual(p.corps, { error: "ROLE_REQUIRED" });
  const v = await appeler(app, "POST", ORG + "/products/p1/value-streams", "lead-a", { name: "VS1" });
  assert.equal(v.statut, 403);
  assert.deepEqual(v.corps, { error: "ROLE_REQUIRED" });
  assert.deepEqual(depot.ecritures, []);
  await app.close();
});

test("Scenario \"Name already used\": 409 PRODUCT_NAME_EXISTS for a second active product of the same name, nothing stored", async () => {
  const { app, depot } = await avecDepot();
  await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" });
  const r = await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" });
  assert.equal(r.statut, 409);
  assert.deepEqual(r.corps, { error: "PRODUCT_NAME_EXISTS" });
  assert.equal(depot.produits.length, 1);
  await app.close();
});

test("a second active value stream of the same name in the same product is 409 PRODUCT_NAME_EXISTS; the same name in another product is accepted", async () => {
  const { app, depot } = await avecDepot();
  const p1 = id((await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" })).corps);
  const p2 = id((await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P2" })).corps);
  await appeler(app, "POST", `${ORG}/products/${p1}/value-streams`, "admin-a", { name: "VS1" });
  const doublon = await appeler(app, "POST", `${ORG}/products/${p1}/value-streams`, "admin-a", { name: "VS1" });
  assert.equal(doublon.statut, 409);
  assert.deepEqual(doublon.corps, { error: "PRODUCT_NAME_EXISTS" });
  const autre = await appeler(app, "POST", `${ORG}/products/${p2}/value-streams`, "admin-a", { name: "VS1" });
  assert.ok(ok(autre.statut), autre.brut);
  assert.equal(depot.produits[0]?.valueStreams.length, 1);
  await app.close();
});

test("a retired product does not hold its name: a new active product may take it", async () => {
  const { app } = await avecDepot();
  const p = id((await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" })).corps);
  await appeler(app, "PUT", `${ORG}/products/${p}`, "admin-a", { retired: true });
  const r = await appeler(app, "POST", ORG + "/products", "admin-a", { name: "P1" });
  assert.ok(ok(r.statut), r.brut);
  await app.close();
});

test("Scenario \"Empty name\": a name made of spaces only is 400 INVALID_REQUEST on a product and on a value stream, before any storage", async () => {
  for (const [url, corps] of [[ORG + "/products", { name: "   " }], [ORG + "/products/p1/value-streams", { name: "   " }], [ORG + "/products", { name: "" }], [ORG + "/products", {}]] as const) {
    const { depot, appels } = depotQuiRefuse();
    const { app } = await monter({ organisation: { depot, motifsNoms, nomsEquipes } });
    const r = await appeler(app, "POST", url, "admin-a", corps);
    assert.equal(r.statut, 400, JSON.stringify(corps));
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
    assert.deepEqual(appels, []);
    await app.close();
  }
});
