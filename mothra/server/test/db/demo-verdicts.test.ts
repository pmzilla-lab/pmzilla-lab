// Task 1.1 of mothra-public-demo-rebondine (R-835, design D6): the refuted sheets of the demo, written before the data. When a verdict differs, a profile or
// a team changes, never a threshold. The confirmed sheets enter with their piece of R-1109. Level B: skipped, never failed, without DBTEST_PORT; written
// for the run of `gestes.sh dbtest`. Not covered here: the same verdicts on any load day (the throwaway database is loaded at the clock of the run).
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

test("on the demo profile, the refuted sheets of the teams and the two product sheets get their verdict from the real calculation", { skip }, async () => {
  await assertVerdicts(base!, [
    { kind: "lead_cycle_h1", position: [0, 1], verdict: "refuted" },
    { kind: "lead_cycle_h5", position: [2, 1], verdict: "refuted" },
    { kind: "backlog_h2", position: [2, 1], verdict: "refuted" },
    { kind: "wip_age", position: "product", verdict: "contradicted" },
    { kind: "wip_cycle_time", position: "product", verdict: "contradicted" },
  ]);
});
