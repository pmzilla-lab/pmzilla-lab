// Argus finding P4 on mothra-bigroom-event-plan (route `GET /api/big-room/annual-calendar/proposal`; design "year of four digits"): written first by the tester
// agent, without changing any existing test. A year of four digits below 0100 is read as that year, never as 19xx (Date.UTC reads 0 to 99 as 1900 to 1999).
// The spec leaves the choice open: the request is refused 400 INVALID_REQUEST, or every cycle proposed starts in the year asked. Red while 1950 is proposed.
import assert from "node:assert/strict";
import { test } from "node:test";

import { modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, depotQuiSert, ecrire, monter } from "./big-room-aide-propositions.ts";

test("year=0050 is never read as 1950: refused 400 INVALID_REQUEST, or every cycle starts with 0050-", async () => {
  const { depot } = depotQuiSert([]);
  const { app } = await monter(depot, ecrire(modeleUnNiveau()), ecrire({ calendars: { "cal-a": [] } }));
  const r = await app.inject({ method: "GET", url: `${BASE}/annual-calendar/proposal?year=0050`, headers: ORGANISATEUR });
  await app.close();
  if (r.statusCode === 400) {
    assert.deepEqual(r.json(), { error: "INVALID_REQUEST" });
    return;
  }
  assert.equal(r.statusCode, 200, r.body);
  const { releases } = r.json() as { releases: Array<{ debut: string; fin: string; iterations: Array<{ debut: string }> }> };
  assert.ok(releases.length > 0, "a 200 proposes cycles");
  for (const c of releases) {
    assert.match(c.debut, /^0050-/, `cycle starts ${c.debut}`);
    for (const i of c.iterations) assert.match(i.debut, /^0050-/, `iteration starts ${i.debut}`);
  }
});
