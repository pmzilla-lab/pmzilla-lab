// Task 3.29 of mothra-bigroom-release-calendar, row U1 of the table "Tests" of the design (tasks 3.25 and 3.17; requirement "The Settings entry is shown to
// the designated administrator only", BR48): written first by the tester agent, without reading the code. Level U, invented identifiers, a storage double.
// Scenarios: Account role agile_lead, Administrator. Assumptions: see organisation-aide.ts.
import assert from "node:assert/strict";
import { test } from "node:test";

import { MATRICE_DROITS } from "../src/routes/serveur.ts";
import { ORG, ROUTES_ORGANISATION, appeler, depotQuiRefuse, monter, motifsNoms } from "./organisation-aide.ts";

test("every route of the organisation page is registered and classified manage_organisation in the rights matrix", async () => {
  const { app, routes } = await monter();
  const cles = routes.map((r) => `${r.method} ${r.url}`);
  for (const [, , cle] of ROUTES_ORGANISATION) {
    assert.ok(cles.includes(cle), `route absente : ${cle}`);
    assert.equal(MATRICE_DROITS[cle], "manage_organisation", cle);
  }
  await app.close();
});

test("the accounts routes stay classified manage_accounts, unchanged by the Settings entry", () => {
  for (const cle of ["GET /api/accounts", "POST /api/accounts", "PUT /api/accounts/:id/roles", "DELETE /api/accounts/:id"]) {
    assert.equal(MATRICE_DROITS[cle], "manage_accounts", cle);
  }
});

test("Scenario \"Account role agile_lead\": 403 ROLE_REQUIRED on every route of the organisation page, no data, no storage call", async () => {
  for (const utilisateur of ["lead-a", "guest-a"]) {
    for (const [methode, url, , corps] of ROUTES_ORGANISATION) {
      const { depot, appels } = depotQuiRefuse();
      const { app } = await monter({ organisation: { depot, motifsNoms, nomsEquipes: { ouvert: () => true, nom: () => "Zorglub" } } });
      const r = await appeler(app, methode as "GET", url, utilisateur, corps);
      const quoi = `${methode} ${url} par ${utilisateur}`;
      assert.equal(r.statut, 403, quoi);
      assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" }, quoi);
      assert.deepEqual(appels, [], `${quoi} : rien lu, rien écrit`);
      await app.close();
    }
  }
});

test("Scenario \"Administrator\": the designated administrator is served the organisation page", async () => {
  const { app } = await monter();
  const r = await appeler(app, "GET", ORG, "admin-a");
  assert.equal(r.statut, 200, r.brut);
  assert.ok(Array.isArray(r.corps.products), "the answer holds the list of products");
  assert.ok(Array.isArray(r.corps.teams), "the answer holds the list of teams");
  await app.close();
});

test("an account that holds the stored role admin but is not the designated administrator is refused 403 ROLE_REQUIRED", async () => {
  const { app } = await monter({ administrateur: "admin-lead" });
  const r = await appeler(app, "GET", ORG, "admin-a");
  assert.equal(r.statut, 403);
  assert.deepEqual(r.corps, { error: "ROLE_REQUIRED" });
  await app.close();
});

test("no route of the organisation page makes a secret, the Jira scope or a protection editable (BR48)", async () => {
  const { app, routes } = await monter();
  for (const r of routes.filter((x) => x.url.startsWith(ORG))) {
    assert.doesNotMatch(r.url, /secret|token|password|jira|scope|masking|protection|threshold|setting/i, `${r.method} ${r.url}`);
  }
  await app.close();
});
