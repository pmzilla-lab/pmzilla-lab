// Finding F1 of the review of slice G (argus-376): the schema of the year admits "0000", and the storage read now casts the bounds to a date, which PostgreSQL
// refuses for the year 0 (no year zero): the answer would be 503 DATABASE_UNAVAILABLE. Hypothesis H-7 (review): a year that is not a date for the database is refused
// before any read by the answer already in the contract, 400 INVALID_REQUEST. Level U (route with the double); the red here is the missing refusal (200 on the double).
import assert from "node:assert/strict";
import { test } from "node:test";

import { modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const ANNUEL = (annee: string) => `${BASE}/annual-calendar?year=${annee}`;

test("the annual calendar of the year 0000 is refused with 400 INVALID_REQUEST, never 503", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("r-2027", "2027-01-04", "2027-01-15", modele)]);
  const { app } = await monter(depot, ecrire(modele), ecrire({ calendars: { "cal-a": ["2027-12-25"] } }));
  const r = await app.inject({ method: "GET", url: ANNUEL("0000"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 400, r.body);
  assert.deepEqual(r.json(), { error: "INVALID_REQUEST" });
  await app.close();
});

test("control: the year 2027 still answers 200 with its release", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([release("r-2027", "2027-01-04", "2027-01-15", modele)]);
  const { app } = await monter(depot, ecrire(modele), ecrire({ calendars: { "cal-a": ["2027-12-25"] } }));
  const r = await app.inject({ method: "GET", url: ANNUEL("2027"), headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  await app.close();
});

test("control: the year 0001, a date for the database, is not refused by the schema", async () => {
  const modele = modeleUnNiveau();
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modele), ecrire({ calendars: { "cal-a": [] } }));
  const r = await app.inject({ method: "GET", url: ANNUEL("0001"), headers: ORGANISATEUR });
  assert.notEqual(r.statusCode, 400, r.body);
  await app.close();
});
