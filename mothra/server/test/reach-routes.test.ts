// Tasks 4.2 and 4.3 (requirements "The Agile Lead declares the reach of a release", "A declaration outside the role or the scope is refused", "An invalid declaration
// body is refused without echo", "The reach is read per product, release by release", "The reach is product-level and ranks nothing", "The reach is labelled declarative
// and indirect"; design D2, D3, D5): the two routes through the service layer, level C, written first by the tester agent. Fixtures and assumptions: ./reach-aide.ts.
// The refusal of another role is 403 FORBIDDEN as the spec says (the routes of the big room answer ROLE_REQUIRED: the difference is flagged to Ulysse, not decided here).
import assert from "node:assert/strict";
import { test } from "node:test";

import { NOM_SENTINELLE, UTILISATEURS_AUTRES_ROLES, appelerReach, declarer, lireProduit, monterReach } from "./reach-aide.ts";

const CHAMPS_INTERDITS = ["team-a", "team-b", "team-z", NOM_SENTINELLE, "lead-a", "\"team\"", "\"account\"", "\"name\""];

test("Declaration by the Agile Lead: 201 with the release identifier and the date, no count, one row stored", async () => {
  const { app, reach } = await monterReach();
  const r = await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 2, need: 3, outcome: 4 });
  assert.equal(r.statut, 201, r.brut);
  assert.deepEqual(Object.keys(r.corps).sort(), ["declaredAt", "release"]);
  assert.equal(r.corps.release, "r-a1");
  assert.match(String(r.corps.declaredAt), /^\d{4}-\d{2}-\d{2}/);
  assert.equal(reach.lignes.length, 1);
  assert.deepEqual({ solution: reach.lignes[0]!.solution, need: reach.lignes[0]!.need, outcome: reach.lignes[0]!.outcome }, { solution: 2, need: 3, outcome: 4 });
  await app.close();
});

test("Declaration by an account holding agile_lead with another role (admin-lead) is accepted too", async () => {
  const { app } = await monterReach();
  const r = await appelerReach(app, "POST", declarer("r-a1"), "admin-lead", { solution: 2, need: 3, outcome: 4 });
  assert.equal(r.statut, 201, r.brut);
  await app.close();
});

test("Last declaration read: a second declaration is the one the product reading uses, and both rows remain", async () => {
  const { app, reach } = await monterReach();
  await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 5, need: 6, outcome: 9 });
  await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 9, need: 8, outcome: 7 });
  assert.equal(reach.lignes.length, 2);
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  assert.equal(r.statut, 200, r.brut);
  const e = r.corps.releases.find((x: { release: string }) => x.release === "r-a1");
  assert.equal(e.state, "declared");
  assert.deepEqual([e.counts.solution.value, e.counts.need.value, e.counts.outcome.value], [9, 8, 7]);
  await app.close();
});

test("Other role refused: management, author, reviewer, administrator and an account with no role get 403 FORBIDDEN, nothing is stored", async () => {
  const { app, reach } = await monterReach();
  for (const utilisateur of [...UTILISATEURS_AUTRES_ROLES.map(([id]) => id), "guest-a"]) {
    const r = await appelerReach(app, "POST", declarer("r-a1"), utilisateur, { solution: 2, need: 3, outcome: 4 });
    assert.equal(r.statut, 403, utilisateur);
    assert.deepEqual(r.corps, { error: "FORBIDDEN" }, utilisateur);
  }
  assert.equal(reach.lignes.length, 0);
  await app.close();
});

test("Release outside the scope: 403 OUTSIDE_WRITE_SCOPE, nothing is stored", async () => {
  const { app, reach } = await monterReach();
  const r = await appelerReach(app, "POST", declarer("r-out"), "lead-a", { solution: 2, need: 3, outcome: 4 });
  assert.equal(r.statut, 403);
  assert.deepEqual(r.corps, { error: "OUTSIDE_WRITE_SCOPE" });
  assert.equal(reach.lignes.length, 0);
  await app.close();
});

test("Unknown release: 404 NOT_FOUND, nothing is stored", async () => {
  const { app, reach } = await monterReach();
  const r = await appelerReach(app, "POST", declarer("r-nope"), "lead-a", { solution: 2, need: 3, outcome: 4 });
  assert.equal(r.statut, 404);
  assert.deepEqual(r.corps, { error: "NOT_FOUND" });
  assert.equal(reach.lignes.length, 0);
  await app.close();
});

test("The role is checked before the release: another role on an unknown release is 403 FORBIDDEN, never 404", async () => {
  const { app } = await monterReach();
  const r = await appelerReach(app, "POST", declarer("r-nope"), "manager-a", { solution: 2, need: 3, outcome: 4 });
  assert.equal(r.statut, 403);
  assert.deepEqual(r.corps, { error: "FORBIDDEN" });
  await app.close();
});

const INVALIDES: Array<[string, unknown]> = [
  ["a negative count", { solution: -1, need: 3, outcome: 4 }],
  ["a decimal count", { solution: 1.5, need: 3, outcome: 4 }],
  ["a total of 0", { solution: 0, need: 0, outcome: 0 }],
  ["an extra field", { solution: 2, need: 3, outcome: 4, note: "x" }],
  ["a missing level", { solution: 2, need: 3 }],
];
for (const [nom, corps] of INVALIDES) {
  test("Invalid count refused: " + nom + " gives 400 INVALID_REQUEST, nothing stored", async () => {
    const { app, reach } = await monterReach();
    const r = await appelerReach(app, "POST", declarer("r-a1"), "lead-a", corps);
    assert.equal(r.statut, 400);
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
    assert.equal(reach.lignes.length, 0);
    await app.close();
  });
}

test("Key-shaped value refused: 400 INVALID_REQUEST, the value is in neither the answer nor the log, nothing is stored", async () => {
  const { app, reach, journal } = await monterReach();
  const r = await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 2, need: 3, outcome: 4, ref: "ABC-1234" });
  assert.equal(r.statut, 400);
  assert.deepEqual(r.corps, { error: "INVALID_REQUEST" });
  assert.ok(!r.brut.includes("ABC-1234"), "echoed in the answer");
  assert.ok(!journal.texte().includes("ABC-1234"), "echoed in the log");
  assert.equal(reach.lignes.length, 0);
  await app.close();
});

test("A refused body reaches no storage at all: the validation comes before any read or write", async () => {
  const { app, reach } = await monterReach();
  await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: -1, need: 3, outcome: 4 });
  assert.deepEqual(reach.appels, []);
  await app.close();
});

test("Undeclared release: its entry is not_declared and holds no count, no zero and no share", async () => {
  const { app } = await monterReach();
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  assert.equal(r.statut, 200, r.brut);
  assert.ok(r.corps.releases.length >= 1);
  for (const e of r.corps.releases) {
    assert.equal(e.state, "not_declared");
    for (const cle of ["counts", "total", "shares"]) assert.ok(!(cle in e), cle);
  }
  await app.close();
});

test("Releases are listed by release date, only the readable ones of the product: the release outside the scope and the other product are absent", async () => {
  const { app } = await monterReach();
  await appelerReach(app, "POST", declarer("r-a2"), "lead-a", { solution: 30, need: 1, outcome: 1 });
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  assert.deepEqual(r.corps.releases.map((e: { release: string }) => e.release), ["r-a1", "r-a2"]);
  for (const e of r.corps.releases) assert.match(String(e.releaseDate), /^\d{4}-\d{2}-\d{2}$/);
  const dates = r.corps.releases.map((e: { releaseDate: string }) => e.releaseDate);
  assert.deepEqual([...dates].sort(), dates);
  await app.close();
});

test("A threshold set above five is applied to the reading: with 8, { 7, 9, 12 } masks solution only, need and outcome stay visible, the total 28 is masked, no share", async () => {
  const { app } = await monterReach("synthetic", undefined, 8);
  assert.equal((await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 7, need: 9, outcome: 12 })).statut, 201);
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  assert.equal(r.statut, 200, r.brut);
  const e = r.corps.releases.find((x: { release: string }) => x.release === "r-a1");
  assert.equal(e.state, "declared");
  const masque = { state: "masked", reason: "under_threshold" };
  assert.deepEqual(e.counts.solution, masque);
  assert.deepEqual(e.counts.need, { state: "value", value: 9 });
  assert.deepEqual(e.counts.outcome, { state: "value", value: 12 });
  assert.deepEqual(e.total, masque);
  for (const n of ["solution", "need", "outcome"]) assert.deepEqual(e.shares[n], masque, n);
  await app.close();
});

test("Product answer holds no team, no release display name, no account and no person name", async () => {
  const { app } = await monterReach();
  await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 5, need: 6, outcome: 9 });
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  for (const interdit of CHAMPS_INTERDITS) assert.ok(!r.brut.includes(interdit), "the answer holds " + interdit);
  for (const e of r.corps.releases) assert.deepEqual(Object.keys(e).filter((k) => ["team", "teams", "name", "account", "author"].includes(k)), []);
  await app.close();
});

test("The reading does not leak the counts of another product", async () => {
  const { app } = await monterReach();
  await appelerReach(app, "POST", declarer("r-b1"), "lead-a", { solution: 11, need: 12, outcome: 13 });
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  assert.ok(!r.brut.includes("r-b1"));
  await app.close();
});

test("The reading is masked in the answer: { 1, 2, 12 } serves two masked counts with their reason, outcome 12, the total 15 is masked, no share", async () => {
  const { app } = await monterReach();
  await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 1, need: 2, outcome: 12 });
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  const e = r.corps.releases[0];
  const masque = { state: "masked", reason: "under_threshold" };
  assert.deepEqual(e.counts.solution, masque);
  assert.deepEqual(e.counts.need, masque);
  assert.deepEqual(e.counts.outcome, { state: "value", value: 12 });
  assert.deepEqual(e.total, masque);
  assert.ok(!r.brut.includes('"value":15}'), "the total would give the masked counts back");
  for (const n of ["solution", "need", "outcome"]) assert.deepEqual(e.shares[n], masque, n);
  assert.ok(!r.brut.includes('"value":1}') && !r.brut.includes('"value":2}'));
  await app.close();
});

test("Limits always shown: the four limit codes and the four competing explanations, declared or not", async () => {
  const { app } = await monterReach();
  for (const declarerAvant of [false, true]) {
    if (declarerAvant) await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 5, need: 6, outcome: 9 });
    const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
    assert.deepEqual(r.corps.limits, ["declared_not_measured", "indirect_indicator", "coverage_unknown", "competing_explanations"]);
    assert.deepEqual(r.corps.competingExplanations, ["product_mix", "epic_size", "season", "declarer_change"]);
  }
  await app.close();
});

test("Trend from three releases is decided by the contract: with two declared releases the answer holds too_few_releases", async () => {
  const { app } = await monterReach();
  await appelerReach(app, "POST", declarer("r-a1"), "lead-a", { solution: 5, need: 6, outcome: 9 });
  await appelerReach(app, "POST", declarer("r-a2"), "lead-a", { solution: 6, need: 6, outcome: 8 });
  const r = await appelerReach(app, "GET", lireProduit("p1"), "lead-a");
  assert.equal(r.corps.trend.drawn, false);
  assert.equal(r.corps.trend.reason, "too_few_releases");
  await app.close();
});

test("Team scope refused: the reading with a team scope is 400 INVALID_REQUEST and serves nothing; the product scope is accepted", async () => {
  const { app } = await monterReach();
  for (const requete of ["?scope=team", "?scope=team-a", "?scope="]) {
    const r = await appelerReach(app, "GET", lireProduit("p1", requete), "lead-a");
    assert.equal(r.statut, 400, requete);
    assert.deepEqual(r.corps, { error: "INVALID_REQUEST" }, requete);
  }
  assert.equal((await appelerReach(app, "GET", lireProduit("p1", "?scope=product"), "lead-a")).statut, 200);
  assert.equal((await appelerReach(app, "GET", lireProduit("p1"), "lead-a")).statut, 200);
  await app.close();
});

test("No team ranking: no route of the reach serves a team, and the registered reach routes are the two of the spec", async () => {
  const { app } = await monterReach();
  const routes = app.printRoutes({ commonPrefix: false });
  const reach = routes.split("\n").filter((l) => l.includes("reach"));
  assert.ok(reach.length >= 1, "the reach routes are not registered");
  for (const l of reach) assert.doesNotMatch(l, /team|equipe|rank|compar/i, l);
  const r = await appelerReach(app, "GET", "/api/reach/teams/team-a", "lead-a");
  assert.equal(r.statut, 404);
  await app.close();
});

test("Right to read: only the agile_lead role reads; the other roles get 403 FORBIDDEN and an unknown account is refused", async () => {
  const { app } = await monterReach();
  for (const utilisateur of [...UTILISATEURS_AUTRES_ROLES.map(([id]) => id), "guest-a"]) {
    const r = await appelerReach(app, "GET", lireProduit("p1"), utilisateur);
    assert.equal(r.statut, 403, utilisateur);
    assert.deepEqual(r.corps, { error: "FORBIDDEN" }, utilisateur);
  }
  const inconnu = await appelerReach(app, "GET", lireProduit("p1"), "inconnu-z");
  assert.equal(inconnu.statut, 403);
  await app.close();
});
