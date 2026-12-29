// Tasks 4.2 and 4.3: the views contract and its loader (named refusals). Since masking-optional the contract names
// the schema flow_app and holds no minimum threshold.
import assert from "node:assert/strict";
import { test } from "node:test";

import { chargerContrat, lireContrat, RefusContrat, validerContrat, vueAcceptee } from "../src/chargeur.ts";

const CONTRAT_REEL = new URL("../../../contrats/vues.json", import.meta.url);

const VUE = {
  name: "v_team_status",
  schema: "flow_app",
  roleKind: "flow",
  countColumns: ["tickets"],
  plainColumns: ["team", "type", "status_category", "status"],
};

function contrat(extra: Record<string, unknown> = {}, vue: Record<string, unknown> = {}): unknown {
  return { views: [{ ...VUE, ...vue }], ...extra };
}

function code(valeur: unknown): string | undefined {
  try {
    validerContrat(valeur);
    return undefined;
  } catch (erreur) {
    if (erreur instanceof RefusContrat) {
      return erreur.code;
    }
    throw erreur;
  }
}

test("the contract lists the status by team view and the five aggregated views of slice 1, with their count columns", () => {
  const lu = chargerContrat(CONTRAT_REEL);
  assert.equal(lu.views.length, 14); // mothra-slice-2 adds the two views of hypothesis 2 (R-20261116-09); status by team, the five aggregated views of slice 1 (task 15.2), the created and done view (task 36.1), the governance wait view (conviction 2, task 3.1), then the weekly view of the WIP-age conviction (conviction C, task 5.1; closed list aligned, R-20261116-09)
  assert.deepEqual([lu.views[9].name, lu.views[9].schema, lu.views[9].roleKind], ["v_team_backlog_age", "flow_app", "flow"]);
  // change mothra-conviction-wip-age, tranche 1, task 9.2 (closed list aligned, R-20261116-09)
  assert.deepEqual(lu.views.slice(11).map((v) => [v.name, v.schema, v.roleKind]), [["v_wip_age_monthly", "flow_app", "flow"], ["v_wip_cycle_time_reference", "flow_app", "flow"], ["v_wip_cycle_time_monthly", "flow_app", "flow"]]); // v_wip_cycle_time_monthly: mothra-conviction-wip-cycle-time, task 4.1 (closed list aligned, R-20261116-09)
  assert.deepEqual(lu.views[13].countColumns, ["finished_n"]);
  assert.deepEqual(lu.views[13].plainColumns, ["month_end"]);
  assert.deepEqual(lu.views[11].countColumns, ["wip_n", "atypical_n", "dormant_n", "start_unknown_n", "defects_wip_n"]);
  assert.deepEqual(lu.views[11].plainColumns, ["month_end"]);
  assert.deepEqual(lu.views[12].countColumns, []);
  assert.deepEqual(lu.views[12].plainColumns, ["period"]);
  assert.deepEqual(lu.views[9].countColumns, ["items", "items_over_year"]);
  assert.deepEqual(lu.views[9].plainColumns, ["team", "kind", "quarter_start"]);
  assert.deepEqual([lu.views[10].name, lu.views[10].schema, lu.views[10].roleKind], ["v_team_unplanned_share", "flow_app", "flow"]);
  assert.deepEqual(lu.views[10].countColumns, ["done", "unplanned", "defects_done", "defects_with_team"]);   // the two counts of the coverage (masking-optional D13)
  assert.deepEqual(lu.views[10].plainColumns, ["team", "quarter_start"]);
  assert.deepEqual(lu.views[8].countColumns, ["started_n", "finished_n", "abandoned_n", "defects_started_n", "defects_finished_n", "defects_abandoned_n"]);
  assert.deepEqual(lu.views[8].plainColumns, ["week"]);
  assert.equal(lu.views[8].name, "v_wip_flow_weekly");
  assert.deepEqual(lu.views[7].countColumns, ["epics_n", "skipped_governance_n", "truncated_history_n"]);
  assert.deepEqual(lu.views[7].plainColumns, ["period"]);
  assert.equal(lu.views[7].name, "v_epic_governance_wait");
  assert.deepEqual(lu.views[6].countColumns, ["created", "done"]);
  assert.deepEqual(lu.views[6].plainColumns, ["team", "quarter_start", "type_group"]);
  assert.equal(lu.views[6].name, "v_team_flow_inout");
  assert.deepEqual(
    lu.views.slice(1, 6).map((v) => [v.name, v.schema, v.roleKind]),
    ["v_team_lead_time_throughput", "v_task_without_team_share", "v_team_ready_queue", "v_team_blocked_share", "v_unplanned_share"].map((nom) => [nom, "flow_app", "flow"]),
  );
  assert.deepEqual(lu.views[1].countColumns, ["throughput", "items_lt", "items_ct", "items_old", "items_without_commitment"]);
  assert.deepEqual(lu.views[2].countColumns, ["tasks_done", "tasks_without_team"]);
  assert.deepEqual(lu.views[3].countColumns, ["ready"]);
  assert.deepEqual(lu.views[4].countColumns, ["blocked_n", "blocked"]);
  assert.deepEqual(lu.views[5].countColumns, ["unplanned_n", "unplanned"]);
  const [vue] = lu.views;
  assert.equal(vue.name, "v_team_status");
  assert.equal(vue.schema, "flow_app");
  assert.equal(vue.roleKind, "flow");
  assert.deepEqual(vue.countColumns, ["tickets"]);
  assert.deepEqual(vue.plainColumns, ["team", "type", "status_category", "status"]);
  assert.equal("minThreshold" in lu, false);
  assert.ok(lu.views.every((v) => v.schema === "flow_app" && v.roleKind === "flow"));
});

test("a valid contract is accepted", () => {
  assert.equal(code(contrat()), undefined);
});

test("Contract threshold under the floor: the former field of a minimum threshold is CONTRACT_INVALID, whatever its value", () => {
  for (const minThreshold of [0, 3, 4, 5, 10]) assert.equal(code(contrat({ minThreshold })), "CONTRACT_INVALID", String(minThreshold));
});

test("a contract that does not match the schema is CONTRACT_INVALID", () => {
  assert.equal(code(null), "CONTRACT_INVALID");
  assert.equal(code([]), "CONTRACT_INVALID");
  assert.equal(code({}), "CONTRACT_INVALID");
  assert.equal(code({ views: [] }), "CONTRACT_INVALID");
  assert.equal(code(contrat({ extra: 1 })), "CONTRACT_INVALID");
  assert.equal(code(contrat({ minThreshold: -1 })), "CONTRACT_INVALID");
  assert.equal(code(contrat({ minThreshold: 7.5 })), "CONTRACT_INVALID");
  assert.equal(code(contrat({ minThreshold: "10" })), "CONTRACT_INVALID");
  assert.equal(code(contrat({}, { roleKind: "write" })), "CONTRACT_INVALID");
  assert.equal(code(contrat({}, { countColumns: [] })), "CONTRACT_INVALID");
  assert.equal(code(contrat({}, { owner: "x" })), "CONTRACT_INVALID");
});

test("a table name, a schema-qualified name or an injection text is not a view name", () => {
  for (const nom of ["issues", "teams", "transitions", "items", "assessments", "flow.v_team_status", "V_TEAM_STATUS", "v_team_status; drop", ""]) {
    assert.equal(code(contrat({}, { name: nom })), "CONTRACT_INVALID", nom);
  }
});

test("a text column or a key column is refused", () => {
  for (const colonne of ["title", "summary", "description", "issue_key", "key", "assignee", "reporter", "email"]) {
    assert.equal(code(contrat({}, { plainColumns: ["team", colonne] })), "CONTRACT_INVALID", colonne);
    assert.equal(code(contrat({}, { countColumns: ["tickets", colonne] })), "CONTRACT_INVALID", colonne);
  }
});

test("a column listed both as count and as plain, a repeated column or a repeated view is refused", () => {
  assert.equal(code(contrat({}, { plainColumns: ["team", "tickets"] })), "CONTRACT_INVALID");
  assert.equal(code(contrat({}, { plainColumns: ["team", "team"] })), "CONTRACT_INVALID");
  assert.equal(code({ views: [VUE, VUE] }), "CONTRACT_INVALID");
});

test("a schema that differs from the role kind is refused", () => {
  assert.equal(code(contrat({}, { schema: "quality" })), "CONTRACT_INVALID");
});

test("unreadable text is CONTRACT_INVALID, never a fallback", () => {
  for (const texte of ["", "not json", "{", "undefined"]) {
    assert.throws(
      () => lireContrat(texte),
      (erreur: unknown) => erreur instanceof RefusContrat && erreur.code === "CONTRACT_INVALID",
      texte,
    );
  }
});

test("a missing file is CONTRACT_MISSING and the refusal names no path", () => {
  const absent = new URL("./inexistant/vues.json", import.meta.url);
  assert.throws(
    () => chargerContrat(absent),
    (erreur: unknown) => {
      assert.ok(erreur instanceof RefusContrat);
      assert.equal(erreur.code, "CONTRACT_MISSING");
      assert.equal(erreur.message, "contrat des vues absent");
      assert.equal(erreur.message.includes("inexistant"), false);
      return true;
    },
  );
});

test("a folder in place of the file is CONTRACT_INVALID, not a built-in list", () => {
  assert.throws(
    () => chargerContrat(new URL("./", import.meta.url)),
    (erreur: unknown) => erreur instanceof RefusContrat && erreur.code === "CONTRACT_INVALID",
  );
});

test("the refusals carry the phrases of design D2, French, without path", () => {
  const phrases: Record<string, string> = {
    CONTRACT_MISSING: "contrat des vues absent",
    CONTRACT_INVALID: "contrat des vues invalide",
  };
  for (const [valeur, attendu] of [
    [null, "CONTRACT_INVALID"],
    [contrat({ minThreshold: 3 }), "CONTRACT_INVALID"],
  ] as const) {
    try {
      validerContrat(valeur);
      assert.fail("a refusal was expected");
    } catch (erreur) {
      assert.ok(erreur instanceof RefusContrat);
      assert.equal(erreur.message, phrases[attendu]);
    }
  }
});

test("a view is accepted only when the contract lists it, by exact name", () => {
  const lu = validerContrat(contrat());
  assert.equal(vueAcceptee(lu, "v_team_status"), true);
  for (const nom of ["v_teams", "flow.v_team_status", "V_TEAM_STATUS", " v_team_status", "v_team_status ", "issues", "", "v_team_status; DROP TABLE flow.issues"]) {
    assert.equal(vueAcceptee(lu, nom), false, nom);
  }
});
