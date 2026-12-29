// Audit R-912, I1 (= S4) and S5: an answer of the API is not kept by a cache, and the security headers close the form and cross-origin doors.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";

async function headers() {
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: false,
    fiches: { depot: new DepotMemoire(), calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const answer = await app.inject({ method: "GET", url: "/api/sheets?state=draft" });
  await app.close();
  assert.equal(answer.statusCode, 200);
  return answer.headers;
}

test("an API answer says no-store", async () => {
  assert.match(String((await headers())["cache-control"]), /no-store/);
});

test("the content policy holds form-action, and the answer isolates its origin", async () => {
  const h = await headers();
  assert.match(String(h["content-security-policy"]), /form-action '(self|none)'/);
  assert.equal(h["cross-origin-opener-policy"], "same-origin");
  assert.equal(h["cross-origin-resource-policy"], "same-origin");
});
