// Change mothra-bigroom-release-product-fixed (reserve#358), requirement "The coverage of a release is fixed once set", design "Exit codes, messages and
// labels": the new refusal code is in the code list of the contract sub-path ./big-room. Written first by the tester agent, without reading the code. Level U.
// Q1 settled by Ulysse: the dedicated code 422 RELEASE_COVERAGE_FIXED.
// Note for Ulysse and Argus: the existing test "sub-path: ./big-room ... the seven codes are exported" of big-room-calendrier.test.ts compares the list with
// deepEqual to seven codes; adding the code makes it red. It is a closed list receiving an element (R-20261116-09): left untouched, to be aligned on a
// decision, never by this agent.
import assert from "node:assert/strict";
import { test } from "node:test";

import { CODES_CALENDRIER } from "@mothra/contract/big-room";

test("the contract list holds RELEASE_COVERAGE_FIXED, once", () => {
  const liste: readonly string[] = CODES_CALENDRIER;
  assert.equal(liste.filter((c) => c === "RELEASE_COVERAGE_FIXED").length, 1);
});

test("the codes already in the list stay in it (nothing removed to make room)", () => {
  const liste: readonly string[] = CODES_CALENDRIER;
  for (const code of ["CALENDAR_GAP", "CALENDAR_OVERLAP", "ITERATION_DATES_INVALID", "ITERATION_OUTSIDE_RELEASE", "RELEASE_DATES_INVALID", "RELEASE_START_NO_FRIDAY", "RELEASE_UNKNOWN"]) {
    assert.ok(liste.includes(code), code);
  }
});
