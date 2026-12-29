// R-1109: the demo seed against the refusal of the threshold route (a date after the day of the server), with the clocks of the database suites of the
// seed. Written by the tester before the fix, red while a clock is before the date of a threshold the seed records. Fake client: no database.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { semer } from "../../outils/graine.ts";

const SUITES = ["demo-graine", "demo-graine-complet", "demo-graine-big-room", "demo-graine-reach"];

async function thresholdsSent(today: string) {
  const sent: Array<{ code: string; setOn: string }> = [];
  const refused: string[] = [];
  let sheetsReached = false;
  const client = async (request: { methode: string; url: string; corps?: unknown }) => {
    if (request.methode === "GET") return { statut: 200, corps: { sheets: [], thresholds: [] } };
    if (request.url === "/api/thresholds") {
      const entry = request.corps as { code: string; setOn: string };
      if (entry.setOn > today) {
        refused.push(entry.code + " " + entry.setOn);
        return { statut: 400, corps: { error: "INVALID_REQUEST" } };
      }
      sent.push(entry);
    }
    if (request.url === "/api/sheets") {
      sheetsReached = true;
      return { statut: 422, corps: { error: "STOP" } };
    }
    return { statut: 200, corps: {} };
  };
  await semer(client, today).catch(() => undefined);
  return { sent, refused, sheetsReached };
}

for (const suite of SUITES) {
  test("the seed records its thresholds under the clock of " + suite, async () => {
    const source = readFileSync(new URL("db/" + suite + ".test.ts", import.meta.url), "utf8");
    const today = /const AUJOURDHUI = "(\d{4}-\d{2}-\d{2})"/.exec(source)?.[1];
    assert.ok(today !== undefined, "no clock found in " + suite);
    const { refused, sheetsReached } = await thresholdsSent(today);
    assert.deepEqual(refused, [], "refused under " + today);
    assert.ok(sheetsReached, "the seed stopped before the sheets");
  });
}

test("from the day of the decision, the three explanation thresholds are dated 2026-12-26", async () => {
  const { sent } = await thresholdsSent("2026-12-27");
  const dates = Object.fromEntries(sent.filter((s) => /capacity_ready|dependencies_blocked|unplanned_share_max/.test(s.code)).map((s) => [s.code, s.setOn]));
  assert.deepEqual(dates, { capacity_ready_weeks_max: "2026-12-26", dependencies_blocked_share_max: "2026-12-26", unplanned_share_max: "2026-12-26" });
});
