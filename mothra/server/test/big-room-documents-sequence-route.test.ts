// Review of 253 (Argus), P3 and P4, level U (a storage double): the SEQUENCE of the documents answer comes from the storage (one more per rewritten event date),
// and a readiness criterion absent from the catalogues makes the model invalid. Written by the tester agent after the first slice; invented values only (BR35).
// Red for the right reason before the code: the answer serves the sequence given by the storage (it does already), the model refuses an unlisted criterion (it does not yet).
import assert from "node:assert/strict";
import { test } from "node:test";

import { avec, modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const modele = (criteres: string[]) =>
  avec(modeleUnNiveau(), (m) => {
    m.event = { days: 1, startTime: "09:00", endOfDay: "17:00", mode: "onSite", sessions: [[{ session: "opening", minutes: 30, role: "organiser", audience: ["all"], perGroup: false }]] };
    m.readiness = { criteria: criteres };
  });
const FERIES = () => ecrire({ calendars: { "cal-a": [] } });

test("the invitations answer carries the sequence of the storage: 0 for a first date, 1 once the date was rewritten", async () => {
  const m = modele(["cutLineSet"]);
  const { depot } = depotQuiSert([
    { ...release("rel-0", "2027-03-01", "2027-03-12", m, "2027-03-08"), sequence: 0 },
    { ...release("rel-1", "2027-04-05", "2027-04-16", m, "2027-04-12"), sequence: 1 },
  ]);
  const { app } = await monter(depot, ecrire(m), FERIES());
  for (const [id, attendu] of [["rel-0", 0], ["rel-1", 1]] as const) {
    const r = await app.inject({ method: "GET", url: `${BASE}/releases/${id}/documents/invitations`, headers: ORGANISATEUR });
    assert.equal(r.statusCode, 200, r.body);
    assert.equal((r.json() as { sequence: number }).sequence, attendu, id);
  }
  await app.close();
});

test("a readiness criterion absent from the catalogues makes the model invalid: the documents answer 500 BIG_ROOM_MODEL_INVALID", async () => {
  const m = modele(["criterionNobodyListed"]);
  const { depot } = depotQuiSert([release("rel-1", "2027-03-01", "2027-03-12", m, "2027-03-08")]);
  const { app } = await monter(depot, ecrire(m), FERIES());
  const r = await app.inject({ method: "GET", url: `${BASE}/releases/rel-1/documents/checklist`, headers: ORGANISATEUR });
  assert.equal(r.statusCode, 500, r.body);
  assert.deepEqual(r.json(), { error: "BIG_ROOM_MODEL_INVALID" });
  await app.close();
});
