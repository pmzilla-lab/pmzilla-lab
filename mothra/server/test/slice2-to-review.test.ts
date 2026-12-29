// Tasks 29.1 and 29.2 (mothra-slice-2, design D8, H-23): the "to review" list and the mention of a sheet older than its tickets, outside the demo walk
// (no route admits a past data date). The sheets are made through the routes with the day of the server injected, then the day is moved.
// Scenario "Sheets of a past quarter outside the walk". Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";

import { construireServeur } from "../src/routes/serveur.ts";
import { AccesFictif, contrat } from "./aide.ts";
import { DepotMemoire, corpsSynthetique } from "./depot-memoire.ts";
import { readContent } from "./review-read.ts";

const A = { "x-mothra-user": "agile-lead-1" };
const B = { "x-mothra-user": "agile-lead-2" };
const PAST = "2025-09-12"; // fourteen months before TODAY
const TODAY = "2026-11-12";

async function setup(freshness: boolean) {
  const depot = new DepotMemoire();
  if (freshness) await depot.ajouterSeuil({ code: "freshness_days", value: 90, setOn: "2025-09-01", setBy: "agile-lead-1" } as never);
  let today = PAST;
  const verdicts = new Map<string, string>(); // verdict recomputed for a sheet, when it differs
  const { app } = construireServeur({
    contrat,
    acces: new AccesFictif([]),
    journal: false,
    fiches: {
      depot,
      calculerCorps: async (e: { id?: string }) => corpsSynthetique(verdicts.has(e.id ?? "") ? { verdict: verdicts.get(e.id ?? "") } : {}),
      motifsNoms: [],
      aujourdhui: () => today,
    },
  });
  const publish = async (day: string) => {
    today = day;
    const created = await app.inject({ method: "POST", url: "/api/sheets", headers: A, payload: { chart: "lead_cycle_h5", scope: "team-a", dataDate: day, managementQuestion: "predictability", effect: { text: "E.", lang: "en" }, cause: { text: "C.", lang: "en" } } });
    const id = (created.json() as { id: string }).id;
    assert.equal((await app.inject({ method: "POST", url: "/api/sheets/" + id + "/review", headers: B, payload: readContent("E.", "C.") })).statusCode, 200);
    assert.equal((await app.inject({ method: "POST", url: "/api/sheets/" + id + "/publish", headers: A })).statusCode, 200);
    return id;
  };
  const old = await publish(PAST);
  const changed = await publish(TODAY);
  const same = await publish(TODAY);
  verdicts.set(changed, "refuted");
  const listed = async () => {
    const r = await app.inject({ method: "GET", url: "/api/sheets/to-review", headers: A });
    assert.equal(r.statusCode, 200, r.body);
    return (r.json() as { sheets: Array<{ id: string; code: string }> }).sheets;
  };
  const read = async (id: string) => (await app.inject({ method: "GET", url: "/api/sheets/" + id, headers: A })).json() as Record<string, unknown>;
  const frozen = () => structuredClone([...depot.fiches.values()].map((f) => [f.id, f.state, f.dataDate, f.published]));
  return { old, changed, same, listed, read, frozen };
}

test("Sheets of a past quarter outside the walk: the old sheet and the sheet whose verdict differs are listed, not the other", async () => {
  const { old, changed, listed, frozen } = await setup(true);
  const before = frozen();
  const sheets = await listed();
  assert.deepEqual(sheets.map((s) => s.id).sort(), [old, changed].sort());
  assert.ok(sheets.every((s) => s.code === "to_review"));
  assert.deepEqual(frozen(), before);
});

test("Sheet older than the purge: fingerprint kept on the old sheet only, frozen content unchanged", async () => {
  const { old, changed, same, read, frozen } = await setup(true);
  const before = frozen();
  const sheet = await read(old);
  assert.equal(sheet.fingerprintKept, true);
  assert.equal(sheet.verdict, "not_settled");
  for (const id of [changed, same]) assert.notEqual((await read(id)).fingerprintKept, true);
  assert.deepEqual(frozen(), before);
});

test("without a frozen freshness threshold, only the recomputed verdict lists a sheet (H-16)", async () => {
  const { changed, listed } = await setup(false);
  assert.deepEqual((await listed()).map((s) => s.id), [changed]);
});
