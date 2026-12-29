// Task 4.1 of #714 (L1, L3, codes of the summary): the five roles, the grantable roles, the action table and the pure guard function.
// The pure sub-path `@mothra/contract/roles`: pure data and functions, no schema, no import.
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  ACTION_PETITS_NOMBRES,
  ACTIONS,
  CODES_COMPTES,
  DROIT_REQUIS,
  ROLES,
  ROLES_ATTRIBUABLES,
  roleAutorise,
  type Action,
  type Role,
} from "../src/roles.ts";

test("the closed list holds the five roles, the grantable ones are the same without admin", () => {
  assert.deepEqual([...ROLES], ["agile_lead", "management", "author", "reviewer", "admin"]);
  assert.deepEqual([...ROLES_ATTRIBUABLES], ["agile_lead", "management", "author", "reviewer"]);
});

// The closed action table gains the actions of the big room planning (element added to a closed list, BR5, BR22, R-20261116-09): they are
// granted to agile_lead only, and their exact list is held by big-room-droits.test.ts, which covers every later change of the module.
const ACTIONS_DE_714 = ["create_sheet", "complete_draft", "review_sheet", "publish_sheet", "set_threshold", "manage_accounts", "read_self"];
const ACTIONS_DU_MODULE = (ACTIONS as readonly string[]).filter((a) => !ACTIONS_DE_714.includes(a)) as Action[];

test("the action table holds the seven actions of L1, each with the role it requires, and the actions of the big room planning for agile_lead", () => {
  assert.deepEqual((ACTIONS as readonly string[]).filter((a) => ACTIONS_DE_714.includes(a)), ACTIONS_DE_714);
  assert.deepEqual(Object.fromEntries(ACTIONS_DE_714.map((a) => [a, (DROIT_REQUIS as Record<string, string>)[a]])), {
    create_sheet: "author",
    complete_draft: "author",
    review_sheet: "reviewer",
    publish_sheet: "author",
    set_threshold: "author",
    manage_accounts: "admin",
    read_self: "any_known_user",
  });
  assert.deepEqual(ACTIONS_DU_MODULE, ["manage_big_room_calendar", "read_big_room_release", "export_big_room_documents", "declare_reach", "read_reach", "contest_sheet"] as Action[]);   // exact list, closed table: one element added by spec 5.4 (BR32), two by mothra-reach-by-release, never opened (T4)
  for (const action of ACTIONS_DU_MODULE) assert.equal((DROIT_REQUIS as Record<string, string>)[action], "agile_lead", action);
  assert.deepEqual(Object.keys(DROIT_REQUIS).sort(), [...ACTIONS].sort());
});

test("the lists and the table are frozen", () => {
  assert.ok(Object.isFrozen(ROLES));
  assert.ok(Object.isFrozen(ROLES_ATTRIBUABLES));
  assert.ok(Object.isFrozen(ACTIONS));
  assert.ok(Object.isFrozen(DROIT_REQUIS));
  assert.ok(Object.isFrozen(CODES_COMPTES));
});

test("the account codes are the six codes of the summary", () => {
  assert.deepEqual({ ...CODES_COMPTES }, {
    ROLE_REQUIRED: "ROLE_REQUIRED",
    UNKNOWN_ACCOUNT: "UNKNOWN_ACCOUNT",
    ACCOUNT_EXISTS: "ACCOUNT_EXISTS",
    ADMIN_PROTECTED: "ADMIN_PROTECTED",
    IDENTIFIER_REFUSED: "IDENTIFIER_REFUSED",
    ROLE_REFUSED_IN_HYDRA: "ROLE_REFUSED_IN_HYDRA",
  });
});

const ACTIONS_SANS_LECTURE = ACTIONS.filter((a) => a !== "read_self" && a !== "manage_accounts");

// Every role against every action, the administrator flag set (it only matters for manage_accounts).
const ATTENDU: Record<Role, readonly Action[]> = {
  agile_lead: ["read_self", ...ACTIONS_DU_MODULE],
  management: ["read_self"],
  author: ["create_sheet", "complete_draft", "publish_sheet", "set_threshold", "read_self"],
  reviewer: ["review_sheet", "read_self"],
  admin: ["manage_accounts", "read_self"],
};

for (const role of ROLES) {
  for (const action of ACTIONS) {
    test(`the role ${role} ${ATTENDU[role].includes(action) ? "allows" : "refuses"} ${action}`, () => {
      assert.equal(roleAutorise([role], action, true), ATTENDU[role].includes(action));
    });
  }
}

test("admin gives manage_accounts only with the administrator flag", () => {
  assert.equal(roleAutorise(["admin"], "manage_accounts", true), true);
  assert.equal(roleAutorise(["admin"], "manage_accounts", false), false);
  assert.equal(roleAutorise(["author"], "manage_accounts", true), false);
  assert.equal(roleAutorise([], "manage_accounts", true), false);
});

test("admin gives no sheet action and no threshold", () => {
  for (const action of ACTIONS_SANS_LECTURE) assert.equal(roleAutorise(["admin"], action, true), false, action);
});

test("admin and author together give the actions of an author and manage_accounts (R-20261115-86 (a))", () => {
  for (const action of ["create_sheet", "complete_draft", "publish_sheet", "set_threshold", "manage_accounts", "read_self"] as const) {
    assert.equal(roleAutorise(["admin", "author"], action, true), true, action);
  }
  assert.equal(roleAutorise(["admin", "author"], "review_sheet", true), false);
  assert.equal(roleAutorise(["admin", "author"], "set_threshold", false), true);
  assert.equal(roleAutorise(["admin", "author"], "manage_accounts", false), false);
});

test("an empty list of roles gives nothing but read_self", () => {
  for (const action of ACTIONS_SANS_LECTURE) assert.equal(roleAutorise([], action, true), false, action);
  assert.equal(roleAutorise([], "read_self", false), true);
});

test("read_self is allowed to every known user, whatever the roles and the flag", () => {
  assert.equal(roleAutorise([], "read_self", false), true);
  assert.equal(roleAutorise(["reviewer"], "read_self", false), true);
  assert.equal(roleAutorise(["agile_lead", "management"], "read_self", true), true);
});

test("the cumulative roles add up", () => {
  assert.equal(roleAutorise(["author", "reviewer"], "review_sheet", false), true);
  assert.equal(roleAutorise(["author", "reviewer"], "create_sheet", false), true);
});

test("an unknown role or an unknown action gives nothing", () => {
  assert.equal(roleAutorise(["root"], "create_sheet", true), false);
  assert.equal(roleAutorise(["author"], "delete_everything" as Action, true), false);
});

test("Other account: only the designated administrator manages the small numbers (masking-optional, D6)", () => {
  assert.equal(ACTION_PETITS_NOMBRES, "manage_small_numbers");
  assert.equal(roleAutorise(["admin"], ACTION_PETITS_NOMBRES, true), true);
  assert.equal(roleAutorise(["admin"], ACTION_PETITS_NOMBRES, false), false);
  assert.equal(roleAutorise(["author", "agile_lead", "reviewer", "management"], ACTION_PETITS_NOMBRES, true), false);
});
