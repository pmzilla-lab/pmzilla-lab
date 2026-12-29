// Task 4.2 (rights half), requirement "The Agile Lead declares the reach of a release" and "A declaration outside the role or the scope is refused": the two actions
// `declare_reach` and `read_reach` are in the closed action table and require the account role agile_lead and no other. Level U (pure data), written first by the tester agent.
// Red by construction: the actions are not in the table yet. Same shape as big-room-droits.test.ts, which stays untouched.
import assert from "node:assert/strict";
import { test } from "node:test";

import { ACTIONS, DROIT_REQUIS, ROLES, roleAutorise } from "../src/roles.ts";

const ACTIONS_REACH = ["declare_reach", "read_reach"];
const AUTRES_ROLES = ROLES.filter((r) => r !== "agile_lead");

test("the two reach actions are in the closed action table", () => {
  for (const a of ACTIONS_REACH) assert.ok((ACTIONS as readonly string[]).includes(a), a + " absent de ACTIONS");
});

test("each reach action requires agile_lead and no other role, the administrator included", () => {
  for (const a of ACTIONS_REACH) {
    assert.equal((DROIT_REQUIS as Record<string, string>)[a], "agile_lead", a);
    assert.equal(roleAutorise(["agile_lead"], a as never, false), true, a);
    for (const role of AUTRES_ROLES) assert.equal(roleAutorise([role], a as never, true), false, role + " : " + a);
    assert.equal(roleAutorise([], a as never, true), false, "no role : " + a);
  }
});
