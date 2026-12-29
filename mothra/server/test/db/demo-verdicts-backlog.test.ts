// Task 3.2 of mothra-public-demo-rebondine (R-835, design D3, D6; scenarios "Verdict of each sheet" and "Confirmed backlog mostly to do"): the confirmed backlog
// sheet of Notifications, with the thresholds the seed records. Its ready queue holds 3 to 5 items for 25 finished in the judged quarter, and its backlog
// at least 60 items never committed. Written after the code. Level B: skipped, never failed, without DBTEST_PORT; written for the run of `gestes.sh dbtest`.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { sautBaseJetable } from "../aide.ts";
import type { BaseJetable } from "./base-jetable.ts";
import { seededBody } from "./demo-seeded-sheet-aide.ts";
import { createDemoBase } from "./demo-verdicts-aide.ts";

const skip = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (skip === false) base = await createDemoBase();
});

after(async () => {
  await base?.supprimer();
});

test("after the seed, the backlog sheet of Notifications is confirmed, mostly to do, with a short ready queue", { skip }, async () => {
  const body = await seededBody(base!, "backlog_h2", "Démo Notifications");
  assert.deepEqual(body.explanations.map((e) => e.state), ["ruled_out", "ruled_out", "ruled_out"], JSON.stringify(body.explanations));
  assert.equal(body.verdict, "confirmed");

  const items = body.backlog?.items;
  assert.equal(items?.state, "value", JSON.stringify(items));
  assert.ok(items!.value! >= 60, "items never committed: " + items!.value);
  const capacity = body.explanations.find((e) => e.name === "capacity")?.measure;
  assert.ok(capacity?.items !== undefined && capacity.items >= 3 && capacity.items <= 5, "ready items: " + JSON.stringify(capacity));
  assert.equal(capacity.part, 25, "finished in the judged quarter");
});
