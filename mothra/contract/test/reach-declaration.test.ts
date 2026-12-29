// Task 3.2, requirement "An invalid declaration body is refused without echo" (design D2). Level U.
// Written first by the tester agent (mothra-reach-by-release, slice 0), without code to read: red by construction, the module `mothra/contract/src/reach/pur.ts`
// (sub-path `@mothra/contract/reach`) does not exist yet. Synthetic counts only. Assumptions of the tester, to confirm and never to weaken (one place to correct
// if the code names things otherwise): the module exports REACH_LEVELS (the closed list of codes), REACH_COUNT_MAX, validateReachDeclaration(body) and
// reachByRelease({ threshold, releases: [{ release, releaseDate, declaration: { solution, need, outcome, declaredAt } | null }] }); a cell is
// { state: "value", value } or { state: "masked", reason: "under_threshold" }; the answer is { releases, trend, limits, competingExplanations }.
import assert from "node:assert/strict";
import { test } from "node:test";

const MODULE = new URL("../src/reach/pur.ts", import.meta.url).href;
async function chargerModule(): Promise<Record<string, any>> {
  return (await import(MODULE)) as Record<string, any>;
}

const REFUSES: Array<[string, unknown]> = [
  ["a negative count", { solution: -1, need: 3, outcome: 4 }],
  ["a decimal count", { solution: 1.5, need: 3, outcome: 4 }],
  ["a count as text", { solution: "2", need: 3, outcome: 4 }],
  ["a total of 0", { solution: 0, need: 0, outcome: 0 }],
  ["a missing level", { solution: 2, need: 3 }],
  ["an extra field", { solution: 2, need: 3, outcome: 4, note: "x" }],
  ["a body that is not an object", [2, 3, 4]],
  ["a null body", null],
];

test("Declaration accepted: { 2, 3, 4 } is valid and carries the three counts", async () => {
  const { validateReachDeclaration } = await chargerModule();
  const v = validateReachDeclaration({ solution: 2, need: 3, outcome: 4 });
  assert.equal(v.ok, true);
  assert.deepEqual(v.counts, { solution: 2, need: 3, outcome: 4 });
});

test("Zero is a valid count when the total is at least 1", async () => {
  const { validateReachDeclaration } = await chargerModule();
  assert.equal(validateReachDeclaration({ solution: 0, need: 0, outcome: 1 }).ok, true);
});

for (const [nom, corps] of REFUSES) {
  test("Invalid count refused: " + nom + " gives INVALID_REQUEST", async () => {
    const { validateReachDeclaration } = await chargerModule();
    const v = validateReachDeclaration(corps);
    assert.equal(v.ok, false);
    assert.equal(v.code, "INVALID_REQUEST");
  });
}

test("The contract bound: the bound itself is accepted, one above is refused", async () => {
  const { validateReachDeclaration, REACH_COUNT_MAX } = await chargerModule();
  assert.ok(Number.isInteger(REACH_COUNT_MAX) && REACH_COUNT_MAX >= 1);
  assert.equal(validateReachDeclaration({ solution: REACH_COUNT_MAX, need: 0, outcome: 0 }).ok, true);
  assert.equal(validateReachDeclaration({ solution: REACH_COUNT_MAX + 1, need: 0, outcome: 0 }).ok, false);
});

test("Key-shaped value refused and never echoed: the verdict holds neither the value nor the field name that carried it", async () => {
  const { validateReachDeclaration } = await chargerModule();
  for (const valeur of ["ABC-1234", "SYN-77"]) {
    const v = validateReachDeclaration({ solution: 2, need: 3, outcome: 4, ref: valeur });
    assert.equal(v.ok, false);
    assert.equal(v.code, "INVALID_REQUEST");
    assert.ok(!JSON.stringify(v).includes(valeur), "the refused value is echoed");
  }
  const dans = validateReachDeclaration({ solution: "ABC-1234", need: 3, outcome: 4 });
  assert.equal(dans.ok, false);
  assert.ok(!JSON.stringify(dans).includes("ABC-1234"));
});
