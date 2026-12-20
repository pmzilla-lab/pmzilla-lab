// Gap (a) found by Ada's review of mothra-bigroom-event-plan: requirements "The event date is proposed and set by the organiser, with warnings and no
// refusal" (the proposal: the first working day of the week before the first day of the next cycle, never a leave-period move) and "The annual calendar is
// proposed from the cadence and the number of cycles is deduced" (scenarios "Cycles of different lengths", "Event week without iteration"). The pure
// functions proposerDateEvenement and proposerAnnee exist in the contract; NO route serves them, so the date field of the page stays empty. Red for that reason.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: the proposals are two reads of the account role agile_lead (BR36),
// `GET /api/big-room/releases/:releaseId/event-date-proposal` answering { date: "YYYY-MM-DD" | null } (the next cycle being the release that starts next after
// this one; null when there is none or the week holds no working day) and `GET /api/big-room/annual-calendar/proposal?year=<yyyy>` answering
// { releases: [{ debut, fin, iterations: [{ debut, fin }] }] }, the first cycle starting on the first Monday of the year, the cadence and the holidays read
// from the model in force; the query is closed (a typed count is refused 400 INVALID_REQUEST); every refusal is decided before any storage write; the
// proposals write nothing.
import assert from "node:assert/strict";
import { test } from "node:test";

import { MATRICE_DROITS } from "../src/routes/serveur.ts";
import { avec, modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const PROPOSITION_DATE = (id: string) => `${BASE}/releases/${id}/event-date-proposal`;
const PROPOSITION_ANNEE = (annee: string) => `${BASE}/annual-calendar/proposal?year=${annee}`;
// Calendar of the organiser: a holiday on Monday 27 December 2027 (invented list).
const FERIES = () => ecrire({ calendars: { "cal-a": ["2027-12-27"] } });
const CADENCE = (iterationsPerCycle: number[], transitionIterations = 0, eventWeekWithoutIteration = false) => ({ iterationsPerCycle, transitionIterations, eventWeekWithoutIteration });
const modeleCadence = (cadence: ReturnType<typeof CADENCE>) => avec(modeleUnNiveau(), (m) => { m.cadence = cadence; });

test("the proposals are registered, each a read of the role agile_lead in the matrix", async () => {
  const { depot } = depotQuiSert([]);
  const { app, routes } = await monter(depot, ecrire(modeleUnNiveau()), FERIES());
  const cles = routes.map((r) => `${r.method} ${r.url}`);
  for (const attendu of [`GET ${BASE}/releases/:releaseId/event-date-proposal`, `GET ${BASE}/annual-calendar/proposal`]) {
    assert.ok(cles.includes(attendu), `route absente : ${attendu}`);
    assert.equal(MATRICE_DROITS[attendu], "read_big_room_release", attendu);
  }
  await app.close();
});

// Scenario of the requirement "The event date is proposed ...".
test("The event date is proposed: the first working day of the week before the first day of the next cycle", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", modele), release("r2", "2027-12-06", "2027-12-17", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: "2027-11-29" }, "next cycle starts Monday 6 December: the week before starts Monday 29 November");
  await app.close();
});

test("The event date is proposed: a holiday of the calendar of the organiser is skipped, never a refusal", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("r1", "2027-11-22", "2027-12-31", modele), release("r2", "2028-01-03", "2028-01-14", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: "2027-12-28" }, "Monday 27 December is a holiday: the first working day of the week before 3 January is the Tuesday");
  await app.close();
});

test("The event date is proposed: no next cycle, no proposal (null), and the proposal writes nothing", async () => {
  const modele = modeleUnNiveau();
  const { depot, appels } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: null });
  assert.ok(!appels.some((a) => /^(creer|modifier|ecrire)/.test(a)), `a write was called: ${appels.join(",")}`);
  await app.close();
});

test("the proposal of an unknown release answers 422 RELEASE_UNKNOWN", async () => {
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modeleUnNiveau()), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("inconnue"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 422, r.body);
  assert.deepEqual(r.json(), { error: "RELEASE_UNKNOWN" });
  await app.close();
});

// Scenario "Cycles of different lengths".
test("Cycles of different lengths: the proposal holds each cycle with its own number of iterations, the number of cycles being deduced", async () => {
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modeleCadence(CADENCE([6, 4]))), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_ANNEE("2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  const { releases: cycles } = r.json() as { releases: Array<{ debut: string; fin: string; iterations: unknown[] }> };
  assert.equal(cycles.length, 2, "two cycles: the length of the cadence, never an input");
  assert.deepEqual(cycles.map((c) => c.iterations.length), [6, 4]);
  assert.deepEqual([cycles[0]!.debut, cycles[0]!.fin], ["2027-01-04", "2027-03-26"]);
  assert.equal(cycles[1]!.debut, "2027-03-29");
  await app.close();
});

// Scenario "Event week without iteration".
test("Event week without iteration: no proposed iteration covers the week before the first day of the next cycle", async () => {
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modeleCadence(CADENCE([6, 4], 0, true))), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_ANNEE("2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  const { releases: cycles } = r.json() as { releases: Array<{ debut: string; iterations: Array<{ debut: string; fin: string }> }> };
  assert.equal(cycles[1]!.debut, "2027-04-05");
  const semaine = ["2027-03-29", "2027-03-30", "2027-03-31", "2027-04-01", "2027-04-02"];
  for (const c of cycles) for (const it of c.iterations) assert.ok(!semaine.some((j) => it.debut <= j && j <= it.fin), `iteration ${it.debut} to ${it.fin} covers the event week`);
  await app.close();
});

test("the annual proposal accepts no number of cycles: an undeclared query field is refused 400 INVALID_REQUEST", async () => {
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modeleCadence(CADENCE([6, 4]))), FERIES());
  for (const url of [`${PROPOSITION_ANNEE("2027")}&cycles=5`, `${BASE}/annual-calendar/proposal?year=27`, `${BASE}/annual-calendar/proposal`]) {
    const r = await app.inject({ method: "GET", url, headers: ORGANISATEUR });
    assert.equal(r.statusCode, 400, url);
    assert.deepEqual(r.json(), { error: "INVALID_REQUEST" }, url);
  }
  await app.close();
});

test("Without the role: 403 ROLE_REQUIRED to every account without agile_lead on both proposals, no storage read", async () => {
  for (const utilisateur of ["manager-a", "author-a", "guest-a"]) {
    const modele = modeleUnNiveau();
    const { depot, appels } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", modele)]);
    const { app } = await monter(depot, ecrire(modele), FERIES());
    for (const url of [PROPOSITION_DATE("r1"), PROPOSITION_ANNEE("2027")]) {
      const r = await app.inject({ method: "GET", url, headers: { "x-mothra-user": utilisateur } });
      assert.equal(r.statusCode, 403, `${url} par ${utilisateur}`);
      assert.deepEqual(r.json(), { error: "ROLE_REQUIRED" });
    }
    assert.deepEqual(appels, []);
    await app.close();
  }
});

test("An invalid or absent model: both proposals answer 500 BIG_ROOM_MODEL_INVALID before any storage", async () => {
  for (const fichier of [null, ecrire("{ not json")]) {
    const { depot, appels } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", null)]);
    const { app } = await monter(depot, fichier, FERIES());
    for (const url of [PROPOSITION_DATE("r1"), PROPOSITION_ANNEE("2027")]) {
      const r = await app.inject({ method: "GET", url, headers: ORGANISATEUR });
      assert.equal(r.statusCode, 500, url);
      assert.deepEqual(r.json(), { error: "BIG_ROOM_MODEL_INVALID" });
    }
    assert.deepEqual(appels, []);
    await app.close();
  }
});
