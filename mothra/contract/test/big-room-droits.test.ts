// Task 3.1 of mothra-bigroom-release-calendar (tasks 3.4 and 3.13; requirement "The big room planning names three functions, distinct from the
// account role", BR5, BR36): written first by the tester agent, without reading the code. Level U (action table of the contract, pure data).
// Scenarios: "Actions of the functions", "Write without the role" (rights half). The module's actions are the actions of the table that are not
// one of the seven of #714, so that every later change of the big room planning is covered by the same test (R-20261206-163 Q3).
// Assumption of the tester, to confirm and never to weaken: the action of the calendar is named `manage_big_room_calendar` (BR5, task 3.4).
import assert from "node:assert/strict";
import { test } from "node:test";

import { ACTIONS, DROIT_REQUIS, ROLES, ROLES_ATTRIBUABLES, roleAutorise } from "../src/roles.ts";

const ACTIONS_DE_714 = ["create_sheet", "complete_draft", "review_sheet", "publish_sheet", "set_threshold", "manage_accounts", "read_self"];
const toutes = ACTIONS as readonly string[];
const ACTIONS_DU_MODULE = toutes.filter((a) => !ACTIONS_DE_714.includes(a));
const AUTRES_ROLES = ROLES.filter((r) => r !== "agile_lead");

test("the action of the calendar is in the closed action table", () => {
  assert.ok(toutes.includes("manage_big_room_calendar"), "manage_big_room_calendar absent de ACTIONS");
  assert.ok(ACTIONS_DU_MODULE.length >= 1);
});

test("every action of the module requires the account role agile_lead and no other", () => {
  assert.ok(ACTIONS_DU_MODULE.length >= 1, "aucune action du module dans la table");
  for (const action of ACTIONS_DU_MODULE) {
    assert.equal((DROIT_REQUIS as Record<string, string>)[action], "agile_lead", action);
    assert.equal(roleAutorise(["agile_lead"], action as never, false), true, `agile_lead : ${action}`);
    for (const role of AUTRES_ROLES) {
      assert.equal(roleAutorise([role], action as never, true), false, `${role} : ${action}`);
    }
    assert.equal(roleAutorise([], action as never, true), false, `sans rôle : ${action}`);
  }
});

test("the account roles are unchanged: five, none added, renamed or named after a function", () => {
  assert.deepEqual([...ROLES], ["agile_lead", "management", "author", "reviewer", "admin"]);
  assert.deepEqual([...ROLES_ATTRIBUABLES], ["agile_lead", "management", "author", "reviewer"]);
  for (const fonction of ["organiser", "organizer", "team_referent", "referent", "reader"]) {
    assert.ok(!(ROLES as readonly string[]).includes(fonction), fonction);
    assert.equal(roleAutorise([fonction], "manage_big_room_calendar" as never, true), false, `la fonction ${fonction} ne décide aucun droit`);
  }
});

test("the seven actions of #714 keep their required role", () => {
  assert.deepEqual(
    Object.fromEntries(ACTIONS_DE_714.map((a) => [a, (DROIT_REQUIS as Record<string, string>)[a]])),
    { create_sheet: "author", complete_draft: "author", review_sheet: "reviewer", publish_sheet: "author", set_threshold: "author", manage_accounts: "admin", read_self: "any_known_user" },
  );
});

test("the action names and the table stay frozen", () => {
  assert.ok(Object.isFrozen(ACTIONS));
  assert.ok(Object.isFrozen(DROIT_REQUIS));
});

// Review 251-1a (D5, T4): the exact list of the actions of the module and the exact role each requires, frozen here (R-20261116-09 allows adding an element
// by a decision, never opening the list). An action added under any name, or the removal of one of them, breaks this test.
test("the exact list of the actions of the module is frozen, each for agile_lead", () => {
  assert.deepEqual(ACTIONS_DU_MODULE, ["manage_big_room_calendar", "read_big_room_release", "export_big_room_documents", "declare_reach", "read_reach", "contest_sheet"]);
  assert.deepEqual(
    Object.fromEntries(ACTIONS_DU_MODULE.map((a) => [a, (DROIT_REQUIS as Record<string, string>)[a]])),
    { manage_big_room_calendar: "agile_lead", read_big_room_release: "agile_lead", export_big_room_documents: "agile_lead", declare_reach: "agile_lead", read_reach: "agile_lead", contest_sheet: "agile_lead" },
  );
});
