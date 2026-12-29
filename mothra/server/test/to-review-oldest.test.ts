// R-814, end-of-slice review of slice 2, finding B2 (design D8): the age criterion covers every published sheet, not only the newest ones that the list
// route returns (LIMITE_LISTE_FICHES). Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { LIMITE_LISTE_FICHES } from "../src/fiches/depot.ts";
import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const A = { "x-mothra-user": "agile-lead-1" };
const B = { "x-mothra-user": "agile-lead-2" };
const PAST = "2025-09-12";
const TODAY = "2026-11-12";

test("more published sheets than the list holds: the oldest, past the admitted freshness, is still listed to review", async () => {
  const depot = new DepotMemoire();
  await depot.ajouterSeuil({ code: "freshness_days", value: 90, setOn: "2025-09-01", setBy: "agile-lead-1" } as never);
  let today = PAST;
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    journal: false,
    fiches: { depot, calculerCorps: async () => corpsSynthetique({}), motifsNoms: [], aujourdhui: () => today },
  });
  const publish = async (day: string) => {
    today = day;
    const created = await app.inject({ method: "POST", url: "/api/sheets", headers: A, payload: { chart: "lead_cycle_h5", scope: "team-a", dataDate: day, managementQuestion: "predictability", effect: { text: "E.", lang: "en" }, cause: { text: "C.", lang: "en" } } });
    const id = (created.json() as { id: string }).id;
    assert.equal((await app.inject({ method: "POST", url: "/api/sheets/" + id + "/review", headers: B, payload: readContent("E.", "C.") })).statusCode, 200);
    assert.equal((await app.inject({ method: "POST", url: "/api/sheets/" + id + "/publish", headers: A })).statusCode, 200);
    return id;
  };
  const oldest = await publish(PAST);
  for (let i = 0; i < LIMITE_LISTE_FICHES; i += 1) await publish(TODAY);

  const list = await app.inject({ method: "GET", url: "/api/sheets?state=published", headers: A });
  assert.equal((list.json() as { sheets: unknown[] }).sheets.length, LIMITE_LISTE_FICHES, "control: the list route stays bounded");
  const r = await app.inject({ method: "GET", url: "/api/sheets/to-review", headers: A });
  assert.equal(r.statusCode, 200, r.body);
  assert.deepEqual((r.json() as { sheets: Array<{ id: string }> }).sheets.map((s) => s.id), [oldest]);
});
