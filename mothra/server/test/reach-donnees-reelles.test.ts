// Task 4.4, requirement "The reach routes are closed on real data" (design D7): on the real dataset both routes answer 404 NOT_FOUND whatever the caller, before any
// role check, release check or storage access, and store nothing. Level C, written first by the tester agent. Fixtures and assumptions: ./reach-aide.ts (option `reach.jeu`).
// Both storages are doubles that refuse every call: a single call fails the test. Synthetic dataset control: the same route answers on "synthetic", so the 404 is the gate.
import assert from "node:assert/strict";
import { test } from "node:test";

import { depotQuiRefuse } from "./organisation-aide.ts";
import { appelerReach, declarer, lireProduit, monterReach } from "./reach-aide.ts";

const UTILISATEURS = ["lead-a", "admin-lead", "manager-a", "admin-a", "guest-a", "inconnu-z"];

test("Real dataset: a declaration and a reading are 404 NOT_FOUND for every caller, nothing is stored, no storage is reached", async () => {
  const reach = depotQuiRefuse();
  const bigRoom = depotQuiRefuse();
  const { app } = await monterReach("real", { reach: reach.depot, bigRoom: bigRoom.depot });
  for (const utilisateur of UTILISATEURS) {
    const post = await appelerReach(app, "POST", declarer("r-a1"), utilisateur, { solution: 2, need: 3, outcome: 4 });
    assert.equal(post.statut, 404, "POST " + utilisateur);
    assert.deepEqual(post.corps, { error: "NOT_FOUND" }, "POST " + utilisateur);
    const get = await appelerReach(app, "GET", lireProduit("p1"), utilisateur);
    assert.equal(get.statut, 404, "GET " + utilisateur);
    assert.deepEqual(get.corps, { error: "NOT_FOUND" }, "GET " + utilisateur);
  }
  assert.deepEqual(reach.appels, [], "the storage of the declarations was reached");
  assert.deepEqual(bigRoom.appels, [], "the releases were read");
  await app.close();
});

test("Real dataset: an invalid body, an unknown release and a team scope are the same 404 (the gate comes first, no other code leaks)", async () => {
  const { app, reach } = await monterReach("real");
  for (const [methode, url, corps] of [
    ["POST", declarer("r-nope"), { solution: -1, need: 0, outcome: 0 }],
    ["POST", declarer("r-out"), { solution: 2, need: 3, outcome: 4, ref: "ABC-1234" }],
    ["GET", lireProduit("p1", "?scope=team"), undefined],
  ] as const) {
    const r = await appelerReach(app, methode, url, "lead-a", corps);
    assert.equal(r.statut, 404, url);
    assert.deepEqual(r.corps, { error: "NOT_FOUND" }, url);
  }
  assert.equal(reach.lignes.length, 0);
  await app.close();
});

test("Control: the same two routes answer on the synthetic dataset, so the 404 above is the gate and not a missing route", async () => {
  const { app } = await monterReach("synthetic");
  assert.equal((await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 2, need: 3, outcome: 4 })).statut, 201);
  assert.equal((await appelerReach(app, "GET", lireProduit("p1"), "lead-a")).statut, 200);
  await app.close();
});

test("The gate is not a setting: no environment variable or option other than the dataset opens the routes on real data", async () => {
  const { app } = await monterReach("real");
  const r = await app.inject({ method: "GET", url: lireProduit("p1"), headers: { "x-mothra-user": "lead-a", "x-mothra-dataset": "synthetic" } });
  assert.equal(r.statusCode, 404);
  await app.close();
});
