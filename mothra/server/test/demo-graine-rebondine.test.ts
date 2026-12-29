// Task 2.2 of mothra-public-demo-rebondine (R-835, design D6): the sheets the demo seed creates, in their order of publication, and the three explanation
// thresholds it records. The seed is run against a client that only notes what it posts; teams are found by their name. Level U, no database.
import assert from "node:assert/strict";
import { test } from "node:test";

import { identifiantEquipe } from "@mothra/contract/equipe";

import { EXPLANATION_DEFAULT_THRESHOLDS } from "../src/fiches/seuils-defaut.ts";
import { noteSeed } from "./db/demo-verdicts-aide.ts";

const team = (name: string) => "team." + identifiantEquipe("Démo " + name);

test("the seed creates exactly the sheets of design D6, refuted before confirmed, and none on a team that left the demo", async () => {
  const { sheets } = await noteSeed("2026-12-27");
  const scopes = (chart: string) => sheets.filter((s) => s.chart === chart).map((s) => s.scope);
  assert.deepEqual(scopes("lead_cycle_h1"), [team("Agenda"), team("Catalogue")]);
  assert.deepEqual(scopes("lead_cycle_h5"), [team("Motivation"), team("Identité")]);
  assert.deepEqual(scopes("backlog_h2"), [team("Motivation"), team("Notifications")]);
  assert.deepEqual(scopes("wip_age"), ["product"]);
  assert.deepEqual(scopes("wip_cycle_time"), ["product"]);
  assert.equal(sheets.length, 8);
});

test("on an empty history the seed records each explanation threshold once, at the product default", async () => {
  const { thresholds } = await noteSeed("2026-12-27");
  for (const { code, value } of EXPLANATION_DEFAULT_THRESHOLDS) {
    assert.deepEqual(thresholds.filter((t) => t.code === code).map((t) => t.value), [value], code);
  }
});
