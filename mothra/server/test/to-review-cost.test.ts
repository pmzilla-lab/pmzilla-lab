// Unit tests of the cost of the "to review" list: one pass shares its view reads between the sheets, and concurrent requests share one pass.
// Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const A = { "x-mothra-user": "agile-lead-1" };
const B = { "x-mothra-user": "agile-lead-2" };
const TODAY = "2026-11-12";

test("two concurrent requests make one pass, and every sheet of a pass gets the same view reads", async () => {
  const depot = new DepotMemoire();
  const reads: unknown[] = [];
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    journal: false,
    fiches: {
      depot,
      calculerCorps: async (_context: unknown, sharedReads?: unknown) => {
        if (sharedReads !== undefined) reads.push(sharedReads);
        return corpsSynthetique({});
      },
      motifsNoms: [],
      aujourdhui: () => TODAY,
    },
  });
  for (let i = 0; i < 2; i += 1) {
    const created = await app.inject({ method: "POST", url: "/api/sheets", headers: A, payload: { chart: "lead_cycle_h5", scope: "team-a", dataDate: TODAY, managementQuestion: "predictability", effect: { text: "E.", lang: "en" }, cause: { text: "C.", lang: "en" } } });
    const id = (created.json() as { id: string }).id;
    assert.equal((await app.inject({ method: "POST", url: "/api/sheets/" + id + "/review", headers: B, payload: readContent("E.", "C.") })).statusCode, 200);
    assert.equal((await app.inject({ method: "POST", url: "/api/sheets/" + id + "/publish", headers: A })).statusCode, 200);
  }
  const ask = () => app.inject({ method: "GET", url: "/api/sheets/to-review", headers: A });
  const answers = await Promise.all([ask(), ask()]);
  for (const answer of answers) assert.equal(answer.statusCode, 200, answer.body);
  assert.equal(reads.length, 2);
  assert.equal(reads[0], reads[1]);
  assert.equal((await ask()).statusCode, 200);
  assert.equal(reads.length, 4);
  assert.notEqual(reads[2], reads[0]);
});
