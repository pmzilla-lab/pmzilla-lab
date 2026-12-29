// Task 2.2 of mothra-public-demo-rebondine (R-835, design D6, scenario "Motivation says it improves"): the seeded stability sheet of Motivation carries
// its sentence, so "refuted" is not read as a bad news. Independent of R-1109. The seed is run against a client that only notes what it posts.
// The sheet is found by the name of the team in the organisation file, not by a position copied here.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { semer } from "../../outils/graine.ts";

interface SheetBody {
  chart: string;
  scope: string;
  effect: { text: string; lang: string };
}

test("the stability sheet of Motivation is seeded with its sentence saying that the team is improving", async () => {
  const sheets: SheetBody[] = [];
  await semer(async (q) => {
    if (q.methode === "GET") return { statut: 200, corps: { thresholds: [], sheets: [] } };
    if (q.url === "/api/sheets") sheets.push(q.corps as SheetBody);
    return { statut: 201, corps: { id: "noted" } };
  }, "2026-12-27");
  const scope = "team." + identifiantEquipe("Démo Motivation");
  const sheet = sheets.find((s) => s.chart === "lead_cycle_h5" && s.scope === scope);
  assert.ok(sheet !== undefined, "no stability sheet seeded on Démo Motivation");
  assert.deepEqual(sheet.effect, { text: "Here, refuted means not stable because the team is improving: its cycle time fell from 16 to 3 days.", lang: "en" });
});
