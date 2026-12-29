// Task 3.1 of mothra-public-demo-rebondine (R-835, design D2, D3, D6; scenario "Verdict of each sheet"): the confirmed stability sheet of Identité, with the
// thresholds the seed records, its three explanations measured and ruled out. Written after the code. Level B: skipped, never failed, without DBTEST_PORT;
// written for the run of `gestes.sh dbtest`.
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

test("after the seed, the stability sheet of Identité is confirmed with its three explanations ruled out", { skip }, async () => {
  const body = await seededBody(base!, "lead_cycle_h5", "Démo Identité");
  assert.deepEqual(body.explanations.map((e) => e.state), ["ruled_out", "ruled_out", "ruled_out"], JSON.stringify(body.explanations));
  assert.equal(body.verdict, "confirmed");
});
