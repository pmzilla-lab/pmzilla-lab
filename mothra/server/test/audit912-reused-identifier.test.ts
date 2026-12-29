// Audit R-912, B4: an account identifier deleted and created again holds no authority over the sheets of the former account.
// Either the creation is refused, or the new account cannot change them. Fake storage, invented identifiers, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

test("a recreated identifier cannot change a sheet written by the deleted account", async () => {
  const depot = new DepotMemoire();
  depot.utilisateurs.clear();
  depot.roles.clear();
  for (const [id, roles] of [["lead-a", ["agile_lead", "author"]], ["admin-a", ["admin"]]] as const) {
    depot.utilisateurs.add(id);
    depot.roles.set(id, [...roles]);
  }
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: { level: "info", stream: journalCapture().stream },
    administrateur: "admin-a",
    comptes: { depot, motifsIdentifiants: [] },
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const author = { "x-mothra-user": "lead-a" };
  const admin = { "x-mothra-user": "admin-a" };
  const created = await app.inject({ method: "POST", url: "/api/sheets", headers: author, payload: { chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01", effect: { text: "Former effect.", lang: "en" } } });
  assert.equal(created.statusCode, 200);
  const id = String(created.json().id);
  assert.equal((await app.inject({ method: "DELETE", url: "/api/accounts/lead-a", headers: admin })).statusCode, 200);
  const again = await app.inject({ method: "POST", url: "/api/accounts", headers: admin, payload: { id: "lead-a", roles: ["agile_lead", "author"] } });
  if (again.statusCode === 200) {
    const change = await app.inject({ method: "PATCH", url: `/api/sheets/${id}`, headers: author, payload: { effect: { text: "Taken over.", lang: "en" } } });
    assert.notEqual(change.statusCode, 200);
  }
  assert.equal(depot.fiches.get(id)?.effect?.text, "Former effect.");
  await app.close();
});
