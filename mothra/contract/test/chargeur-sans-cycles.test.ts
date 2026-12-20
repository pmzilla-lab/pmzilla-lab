// Removal of the preparation of a cycle: the loader's list of forbidden tables (change mothra-cycle-preparation-removal, task 5.2, design D5; R-20261205-02).
// It states the ABSENCE of `ref_cycles` (the table is dropped by the removal migration) and the PRESENCE of every other table of the referential and of the definitions.
// Red before task 5.2. Synthetic only: no real data, no database. Removal: permanent while the loader keeps its list.
//
// Open point reported to the orchestrator, not settled here: tables-interdites.test.ts compares this list with the tables CREATEd by the migrations, in both directions; migration 0023
// still creates `ref_cycles` (an applied migration is never modified) and the removal migration only drops it, so that existing test would report `ref_cycles` as missing
// once the loader no longer lists it. That test is not changed here.
import assert from "node:assert/strict";
import { test } from "node:test";

import { TABLES_INTERDITES } from "../src/chargeur.ts";

test("the loader no longer forbids ref_cycles (the table no longer exists after the removal migration)", () => {
  assert.equal(TABLES_INTERDITES.has("ref_cycles"), false);
});

test("the loader still forbids every other table of the referential and of the definitions", () => {
  for (const table of [
    "ref_labels",
    "ref_dw_columns",
    "ref_dw_statuses",
    "ref_state",
    "ref_flow_statuses",
    "ref_unplanned_types",
    "ref_blocking_link_types",
    "ref_not_done_resolutions",
  ]) {
    assert.equal(TABLES_INTERDITES.has(table), true, table);
  }
});
