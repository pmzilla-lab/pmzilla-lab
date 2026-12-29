// masking-published-verdicts (R-1119, review): neither the quarters left out of a frozen stability sheet nor its attachment signal may tell a masked
// number. Invented figures; no database, no real data.
import assert from "node:assert/strict";
import { test } from "node:test";

import { masquerCorps } from "../src/regle-petits-nombres.ts";
import { fiche } from "./fiche-de-vues.ts";

const sheet = (items: number) => fiche("lead_cycle_h5", [{ ctN: items }, {}, {}], {}, { sample_median_min_items: 10 });

test("Stability sheet read with a number above the median size: a quarter of 9 and one of 10 items read alike", () => {
  const short = sheet(9);
  assert.deepEqual(short.method.excluded.median, [0], "the case under test: the quarter of 9 is left out of the median");
  assert.deepEqual(sheet(10).method.excluded.median, [], "the case under test: the quarter of 10 is not");

  const read = masquerCorps(short, 11);
  assert.deepEqual(read, masquerCorps(sheet(10), 11));
  assert.deepEqual(read.method.excluded, { median: [], p85: [], throughput: [] });
});

test("Stability sheet read with its share of tasks without a team masked: the frozen attachment signal is withdrawn", () => {
  const frozen = sheet(30);
  const raised = { ...frozen, attachmentSignal: "raised" as const, attachmentSignalShown: true };

  const read = masquerCorps(raised, 11);
  assert.equal(read.tasksWithoutTeamShare?.state, "masked", "the case under test: the share is masked at reading");
  assert.equal(read.attachmentSignal, "not_raised");
  assert.equal(read.attachmentSignalShown, false);
  assert.deepEqual(read.attachmentSignalReasons, ["tasks_without_team_share_masked"]);
  assert.deepEqual(read, masquerCorps(frozen, 11));
});
