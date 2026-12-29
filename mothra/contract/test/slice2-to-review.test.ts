// Change mothra-slice-2, acceptance tests written by the tester before the code. Interface names not fixed by the spec are the tester's
// hypotheses, listed in the report; change them only through the tester.
// Task 29.1 (design D8): sheetsToReview, pure.
import assert from "node:assert/strict";
import { test } from "node:test";

import * as contrat from "../src/index.ts";

const sheet = (id: string, over: Record<string, unknown> = {}) => ({ id, version: 1, state: "published", verdict: "not_settled", recomputedVerdict: "not_settled", dataDate: "2026-10-01", ...over });

function listed(sheets: unknown[], freshnessDays?: number): string[] {
  const f = (contrat as unknown as Record<string, unknown>).sheetsToReview as undefined | ((e: unknown) => Array<{ id: string; code: string }>);
  assert.equal(typeof f, "function", "sheetsToReview is exported by the contract");
  const out = f!({ sheets, today: "2026-12-22", ...(freshnessDays === undefined ? {} : { freshnessDays }) });
  assert.ok(out.every((s) => s.code === "to_review"));
  return out.map((s) => s.id);
}

test("Threshold crossed back: a published sheet whose recomputed verdict differs is listed", () => {
  assert.deepEqual(listed([sheet("1", { recomputedVerdict: "refuted" }), sheet("2")]), ["1"]);
});

test("an old data date lists a sheet only when freshness_days is set", () => {
  const old = sheet("3", { dataDate: "2025-10-01" });
  assert.deepEqual(listed([old], 90), ["3"]);
  assert.deepEqual(listed([old]), []);
});

test("only the latest published version is listed, never a draft or a replaced one", () => {
  const changed = { recomputedVerdict: "refuted" };
  assert.deepEqual(listed([sheet("4", { ...changed, state: "draft" }), sheet("5", { ...changed, state: "replaced" })]), []);
});
