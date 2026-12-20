// Gap (b) found by Ada's review of mothra-bigroom-event-plan: scenario "Release created without a model" of the requirement "A release keeps the big room
// model copied at its creation": while a release holds no copied model, a read of the generic model on it answers 409 `BIG_ROOM_RELEASE_WITHOUT_MODEL`
// (design, "Exit codes": reads of the generic model on a release). The event-plan read does it; the annual calendar route reads the model in force instead
// and answers 200 (`evenement.modele ?? modeleEnVigueur`), which writes the scenario away. Red for that reason.
// Assumption of the tester, to confirm and never to weaken: the annual calendar of a year that holds one release without its copy answers 409 as a whole
// (no partial calendar), the code only in the body and in the log, decided before any date is composed; a year without such a release answers 200.
import assert from "node:assert/strict";
import { test } from "node:test";

import { modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const ANNUEL = (annee: string) => `${BASE}/annual-calendar?year=${annee}`;
const FERIES = () => ecrire({ calendars: { "cal-a": ["2027-12-25"] } });

test("Release created without a model: the annual calendar of its year answers 409 BIG_ROOM_RELEASE_WITHOUT_MODEL, and the log holds the code only", async () => {
  const { depot } = depotQuiSert([release("sans-copie", "2027-03-01", "2027-03-12", null)]);
  const { app, journal } = await monter(depot, ecrire(modeleUnNiveau()), FERIES());
  const r = await app.inject({ method: "GET", url: ANNUEL("2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 409, r.body);
  assert.deepEqual(r.json(), { error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
  assert.match(journal.texte(), /BIG_ROOM_RELEASE_WITHOUT_MODEL/);
  await app.close();
});

test("Release created without a model: one release without its copy among releases with theirs still answers 409, no partial calendar", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("avec-copie", "2027-01-04", "2027-01-15", modele), release("sans-copie", "2027-03-01", "2027-03-12", null)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: ANNUEL("2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 409, r.body);
  assert.deepEqual(r.json(), { error: "BIG_ROOM_RELEASE_WITHOUT_MODEL" });
  await app.close();
});

test("control: a year whose releases all hold their copy answers 200, and a release without its copy in another year does not refuse it", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("avec-copie", "2027-01-04", "2027-01-15", modele), release("autre-annee", "2028-03-06", "2028-03-17", null)]);
  const { app } = await monter(depot, ecrire(modele), FERIES());
  const r = await app.inject({ method: "GET", url: ANNUEL("2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  assert.equal((r.json() as { cycles: unknown[] }).cycles.length, 1);
  await app.close();
});
