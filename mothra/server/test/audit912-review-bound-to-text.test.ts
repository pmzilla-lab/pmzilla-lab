// Audit R-912, B3: a review is tied to the text the reviewer read. A review request that names no read content, sent after
// the author changed the draft, reviews nothing. Fake storage, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat, journalCapture } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const AUTHOR = { "x-mothra-user": "agile-lead-1" };
const REVIEWER = { "x-mothra-user": "agile-lead-2" };

test("a draft changed after it was read is not reviewed by a request that names no read content", async () => {
  const depot = new DepotMemoire();
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    lireSeuil: async () => 5,
    journal: { level: "info", stream: journalCapture().stream },
    fiches: { depot, calculerCorps: async () => corpsSynthetique(), motifsNoms: [], aujourdhui: () => "2026-11-12" },
  });
  const created = await app.inject({
    method: "POST",
    url: "/api/sheets",
    headers: AUTHOR,
    payload: { chart: "lead_cycle_h5", scope: "team-a", dataDate: "2026-10-01", managementQuestion: "predictability", effect: { text: "Read effect.", lang: "en" }, cause: { text: "Read cause.", lang: "en" } },
  });
  const url = `/api/sheets/${String(created.json().id)}`;
  assert.equal((await app.inject({ method: "GET", url, headers: REVIEWER })).statusCode, 200);
  const changed = await app.inject({ method: "PATCH", url, headers: AUTHOR, payload: { effect: { text: "Changed effect.", lang: "en" } } });
  assert.equal(changed.statusCode, 200);
  const review = await app.inject({ method: "POST", url: `${url}/review`, headers: REVIEWER });
  assert.notEqual(review.statusCode, 200);
  assert.equal(depot.fiches.get(String(created.json().id))?.state, "draft");
  // The same request with the content read before the change is refused too.
  const stale = await app.inject({ method: "POST", url: `${url}/review`, headers: REVIEWER, payload: readContent("Read effect.", "Read cause.") });
  assert.deepEqual([stale.statusCode, stale.json()], [409, { error: "SHEET_CHANGED" }]);
  assert.equal(depot.fiches.get(String(created.json().id))?.state, "draft");
  await app.close();
});
