// Task 2.2 of mothra-public-demo-rebondine (R-835): no unsettled argument sheet stays in the demo. Every sheet the real seed creates is computed by the real
// calculation and reads confirmed, refuted or contradicted, and each computed conviction keeps a sheet. The seed positions are not copied here.
// Level B: skipped, never failed, without DBTEST_PORT.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { sautBaseJetable } from "../aide.ts";
import type { BaseJetable } from "./base-jetable.ts";
import { computeVerdicts, createDemoBase, noteSeed } from "./demo-verdicts-aide.ts";

const skip = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (skip === false) base = await createDemoBase();
});

after(async () => {
  await base?.supprimer();
});

test("on the demo profile, every sheet of the seed is settled and every computed conviction has one", { skip }, async () => {
  const { sheets } = await noteSeed(new Date().toISOString().slice(0, 10));
  assert.deepEqual([...new Set(sheets.map((s) => s.chart))].sort(), ["backlog_h2", "lead_cycle_h1", "lead_cycle_h5", "wip_age", "wip_cycle_time"]);
  const verdicts = await computeVerdicts(base!, sheets);
  const unsettled = sheets.flatMap((s, i) => (["confirmed", "refuted", "contradicted"].includes(verdicts[i]!) ? [] : [[s.chart, s.scope, verdicts[i]].join(" ")]));
  assert.deepEqual(unsettled, []);
});
