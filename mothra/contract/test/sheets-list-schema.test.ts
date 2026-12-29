// Acceptance test of mothra-conviction-published-sheets (R-1112), design "Tests", level C: the schema of the query and of the answer of the list of
// sheets. Scenarios "Nothing beside the verdict" and "Unknown kind". Invented values only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Value } from "typebox/value";

import { SchemaEtatDeListe, SchemaListeFiches } from "../src/fiche-schema.ts";

const entry = { id: "17", chart: "lead_cycle_h1", scope: "team.0123456789abcdef", dataDate: "2026-12-20", state: "published" };

test("the query takes a state and, at most, a kind of the closed list, nothing else", () => {
  for (const ok of [{ state: "published" }, { state: "published", chart: "lead_cycle_h1" }, { state: "draft", chart: "backlog_h2" }]) assert.ok(Value.Check(SchemaEtatDeListe, ok), JSON.stringify(ok));
  for (const refused of [{ state: "published", chart: "other" }, { state: "published", chart: "LEAD_CYCLE_H1" }, { state: "published", chart: "" }, { state: "published", team: "a" }, { state: "published", sort: "verdict" }, { chart: "lead_cycle_h1" }]) {
    assert.ok(!Value.Check(SchemaEtatDeListe, refused), JSON.stringify(refused));
  }
});

test("the answer holds the verdict and the team beside the five fields of a sheet, and no other field", () => {
  assert.ok(Value.Check(SchemaListeFiches, { sheets: [entry] }));
  assert.ok(Value.Check(SchemaListeFiches, { sheets: [{ ...entry, verdict: "masked", teamNumber: 1 }, { ...entry, verdict: "confirmed", team: "Atelier Test" }], more: true }));
  for (const field of ["reason", "reasons", "count", "coverage", "value", "fingerprint", "toReview", "effect", "createdBy", "rank"]) {
    assert.ok(!Value.Check(SchemaListeFiches, { sheets: [{ ...entry, verdict: "confirmed", [field]: 1 }] }), "entry " + field);
  }
  for (const field of ["total", "count", "older"]) assert.ok(!Value.Check(SchemaListeFiches, { sheets: [entry], [field]: 1 }), "answer " + field);
  assert.ok(!Value.Check(SchemaListeFiches, { sheets: [entry], more: 3 }), "more says whether, never how many");
});
