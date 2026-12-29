// Task 3.4 of mothra-public-demo-rebondine (R-835, design D6): the seed writes the conclusion of the two product sheets as their effect.
// The seed is run against a client that only notes what it posts.
import assert from "node:assert/strict";
import { test } from "node:test";

import { semer } from "../../outils/graine.ts";

interface SheetBody {
  chart: string;
  scope: string;
  effect: { text: string; lang: string };
}

const EXPECTED: ReadonlyArray<readonly [string, string]> = [
  ["wip_age", "This is not true at the scale of the product: it finishes about as many items as it starts."],
  ["wip_cycle_time", "This is not true at the scale of the product: more work in progress does not go with a longer cycle time."],
];

test("each product sheet is seeded once, with its written conclusion", async () => {
  const sheets: SheetBody[] = [];
  await semer(async (q) => {
    if (q.methode === "GET") return { statut: 200, corps: { thresholds: [], sheets: [] } };
    if (q.url === "/api/sheets") sheets.push(q.corps as SheetBody);
    return { statut: 201, corps: { id: "noted" } };
  }, "2026-12-27");
  for (const [chart, text] of EXPECTED) {
    const seeded = sheets.filter((s) => s.chart === chart);
    assert.deepEqual(seeded.map((s) => [s.scope, s.effect]), [["product", { text, lang: "en" }]], chart);
  }
});
