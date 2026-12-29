// R-1109 task 2.1, scenario "Demo seeded twice": a second run of the seed on the same history adds no explanation threshold. Written by the tester
// after the code, not run at writing. Fake client: no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { semer } from "../../outils/graine.ts";

const CODES = ["capacity_ready_weeks_max", "dependencies_blocked_share_max", "unplanned_share_max"];

test("the seed run twice on the same history leaves one entry per explanation threshold, dated 2026-12-26", async () => {
  const history: Array<{ code: string; value: number; setOn: string }> = [];
  let sheetsAsked = 0;
  const client = async (request: { methode: string; url: string; corps?: unknown }) => {
    if (request.url === "/api/thresholds") {
      if (request.methode === "GET") return { statut: 200, corps: { thresholds: [...history] } };
      history.push(request.corps as { code: string; value: number; setOn: string });
      return { statut: 200, corps: {} };
    }
    if (request.methode === "GET") return { statut: 200, corps: { sheets: [] } };
    if (request.url === "/api/sheets") {
      sheetsAsked += 1;
      return { statut: 422, corps: { error: "STOP" } };
    }
    return { statut: 200, corps: {} };
  };
  for (const today of ["2026-12-27", "2026-12-28"]) await semer(client, today).catch(() => undefined);
  assert.equal(sheetsAsked, 2, "both runs went past the thresholds");
  for (const code of CODES) assert.deepEqual(history.filter((t) => t.code === code).map((t) => t.setOn), ["2026-12-26"], code);
});
