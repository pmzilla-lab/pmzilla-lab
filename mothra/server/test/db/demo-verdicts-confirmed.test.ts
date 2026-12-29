// Tasks 2.1, 3.1 and 3.2 of mothra-public-demo-rebondine (R-835, design D6): the confirmed sheets of the demo. Each team is judged on its own data against
// thresholds fixed in advance, never against another team; when a verdict differs, a profile or a team changes, never a threshold. Red until the piece of
// R-1109 and the data of its conviction are there: a case reaches main only with them. Level B: skipped, never failed, without DBTEST_PORT.
import { after, before, test } from "node:test";

import { sautBaseJetable } from "../aide.ts";
import type { BaseJetable } from "./base-jetable.ts";
import { assertVerdicts, createDemoBase } from "./demo-verdicts-aide.ts";

const skip = sautBaseJetable();
let base: BaseJetable | null = null;

before(async () => {
  if (skip === false) base = await createDemoBase();
});

after(async () => {
  await base?.supprimer();
});

for (const [name, expected] of [
  ["waiting, Catalogue (task 2.1)", { kind: "lead_cycle_h1", position: [1, 1], verdict: "confirmed" }],
  ["stability, Identité (task 3.1)", { kind: "lead_cycle_h5", position: [3, 0], verdict: "confirmed" }],
  ["backlog, Notifications (task 3.2)", { kind: "backlog_h2", position: [2, 0], verdict: "confirmed" }],
] as const) {
  test("on the demo profile, confirmed by the real calculation: " + name, { skip }, async () => {
    await assertVerdicts(base!, [expected]);
  });
}
