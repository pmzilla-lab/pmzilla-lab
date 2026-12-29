// Task 3.1 of mothra-bigroom-readiness-checkpoint (requirements of its spec; design RC1 to RC3, H-13): written first by the tester agent, without reading the code.
// Level U, synthetic models only. Texts are those of design RC2, word for word.
// Assumption of the tester, to confirm and never to weaken: the checklist document of the route is `GET /api/big-room/releases/:id/documents/checklist`, as in
// big-room-documents-route.test.ts, whose helpers are reused; its `readiness` part is { date, criteria } as pinned in contract/test/big-room-documents-aide.ts.
import assert from "node:assert/strict";
import { test } from "node:test";

import { avec, modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const CODES = ["solutionEpicsChecked", "solutionEpicsStoryMap", "solutionEpicsRiskiestAssumptions", "solutionEpicsAssumptionTests"];
const modele = () => avec(modeleUnNiveau(), (m) => {
  m.event = { days: 1, startTime: "09:00", endOfDay: "17:00", mode: "onSite", sessions: [[{ session: "opening", minutes: 30, role: "organiser", audience: ["all"], perGroup: false }]] };
  m.readiness = { criteria: ["rankedListFrozen", ...CODES] };
});

test("Nothing computed for the checkpoint: the route answers the four codes as codes, with the review date, no epic identifier, no team, no count", async () => {
  const m = modele();
  const { depot } = depotQuiSert([release("rel-1", "2027-03-01", "2027-03-12", m, "2027-03-08")]);
  const { app } = await monter(depot, ecrire(m), ecrire({ calendars: { "cal-a": [] } }));
  const r = await app.inject({ method: "GET", url: `${BASE}/releases/rel-1/documents/checklist`, headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  const corps = r.json() as { readiness: Record<string, unknown> };
  assert.deepEqual(Object.keys(corps.readiness).sort(), ["criteria", "date"]);
  assert.deepEqual(corps.readiness.criteria, ["rankedListFrozen", ...CODES]);
  assert.ok(!/epic|team|count|status|share/i.test(JSON.stringify(Object.keys(corps.readiness))));
  assert.ok(!/"(epics?|teams?|counts?|total|status)"/i.test(r.body), "no epic, team, count or status key in the answer");
  await app.close();
});
