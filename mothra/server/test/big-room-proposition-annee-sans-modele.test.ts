// Scenarios added on 2026-12-15 by Ada to mothra-bigroom-preparation (BR27, precision of 2026-12-15): "Proposed event date", "No next cycle" and "Annual calendar of
// a year holding a release without a model". Decisions under test: the proposal of the event date of a release that holds no copied model is computed from the model
// in force and never answers 409 (it precedes the first write that poses the copy); the query of the annual calendar is closed (`year` of four digits, required,
// alone, once; anything else 400 INVALID_REQUEST decided before any storage read); a release counts for a year when its dates overlap it, the year of its start or
// of its end alike. Assumption of the tester, to confirm and never to weaken: a release ending on 31 December of the previous year does not count for the year.
import assert from "node:assert/strict";
import { test } from "node:test";

import { modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const PROPOSITION_DATE = (id: string) => `${BASE}/releases/${id}/event-date-proposal`;
const ANNUEL = (requete: string) => `${BASE}/annual-calendar${requete}`;
const FERIES = () => ecrire({ calendars: { "cal-a": ["2027-12-27"] } });
const ECRITURES = /^(creer|modifier|ecrire)/;

test("Proposed event date: a release without a copied model is proposed from the model in force, 200 and never 409, nothing stored", async () => {
  const modele = modeleUnNiveau();
  const { depot, appels } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", null), release("r2", "2027-12-06", "2027-12-17", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: "2027-11-29" });
  assert.ok(!appels.some((a) => ECRITURES.test(a)), `a write was called: ${appels.join(",")}`);
  await app.close();
});

test("Proposed event date: Monday holiday of the week before the next release, release without a copy: the Tuesday", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("r1", "2027-11-22", "2027-12-31", null), release("r2", "2028-01-03", "2028-01-14", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: "2027-12-28" });
  await app.close();
});

test("No next cycle: a release without a copy and with no later release is proposed null, 200, nothing stored", async () => {
  const modele = modeleUnNiveau();
  const { depot, appels } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", null)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: null });
  assert.ok(!appels.some((a) => ECRITURES.test(a)), `a write was called: ${appels.join(",")}`);
  await app.close();
});

test("No next cycle: only a release that starts before or at the end of this one does not count as next, null", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("r0", "2027-09-06", "2027-09-17", modele), release("r1", "2027-11-22", "2027-12-03", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: PROPOSITION_DATE("r1"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual(r.json(), { date: null });
  await app.close();
});

test("Annual calendar: the query is closed, year of four digits required, alone and once, 400 INVALID_REQUEST before any storage read", async () => {
  const modele = modeleUnNiveau();
  const casRefuses = ["", "?year=27", "?year=20277", "?year=2027x", "?year=", "?year=2027&year=2028", "?year=2027&cycles=5", "?annee=2027", "?Year=2027"];
  for (const requete of casRefuses) {
    const { depot, appels } = depotQuiSert([release("r1", "2027-03-01", "2027-03-12", modele)]);
    const { app } = await monter(depot, ecrire(modele), FERIES());
    const r = await app.inject({ method: "GET", url: ANNUEL(requete), headers: ORGANISATEUR });
    assert.equal(r.statusCode, 400, `${requete} -> ${r.statusCode} ${r.body}`);
    assert.deepEqual(r.json(), { error: "INVALID_REQUEST" }, requete);
    assert.equal(appels.length, 0, `storage read before the refusal of ${requete}: ${appels.join(",")}`);
    await app.close();
  }
});

test("Annual calendar of a year holding a release without a model: a release counts for a year whose dates it overlaps, by its start or by its end", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("a-cheval", "2026-12-28", "2027-01-08", null), release("2027-ok", "2027-03-01", "2027-03-12", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  for (const annee of ["2026", "2027"]) {
    const r = await app.inject({ method: "GET", url: ANNUEL(`?year=${annee}`), headers: ORGANISATEUR });
    assert.equal(r.statusCode, 409, `${annee}: ${r.body}`);
    assert.deepEqual(r.json(), { error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" }, annee);
  }
  const autre = await app.inject({ method: "GET", url: ANNUEL("?year=2028"), headers: ORGANISATEUR });
  assert.equal(autre.statusCode, 200, autre.body);
  await app.close();
});

test("Annual calendar: a release without a copy that ended the day before the year does not count for it, 200", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("fini", "2026-12-14", "2026-12-31", null), release("2027-ok", "2027-03-01", "2027-03-12", modele)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: ANNUEL("?year=2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  await app.close();
});
