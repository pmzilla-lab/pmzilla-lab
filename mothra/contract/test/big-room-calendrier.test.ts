// Tranche 0 of mothra-bigroom-preparation (task 5.2; written first by the tester agent of #722, R-20261126-104, without reading the code).
// Level U of the design, section "Tests", BR3, with the form decisions of R-20261127-05 (fiche-decisions-tranche-0): module
// `contract/src/big-room/pur.ts` exported by the sub-path `./big-room`; dates "YYYY-MM-DD"; proposerIterations({ debut, fin, longueur }) returns
// [{ debut, fin }]; verifierCalendrier({ debut, fin, iterations }) returns { ok: true } or { ok: false, reason } (reason is a code of the design);
// when several codes apply the first of the design table order is returned: RELEASE_DATES_INVALID, ITERATION_DATES_INVALID,
// ITERATION_OUTSIDE_RELEASE, CALENDAR_OVERLAP, CALENDAR_GAP. The module does not exist yet: these tests are red by construction.
// Assumptions of the tester not settled by the fiche (to confirm, never to weaken a test): unsorted iterations are sorted before the checks;
// an empty list of iterations is CALENDAR_GAP; the codes are exported as the array CODES_CALENDRIER.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { CODES_CALENDRIER, proposerIterations, verifierCalendrier } from "../src/big-room/pur.ts";

type Iter = { debut: string; fin: string };
const it = (debut: string, fin: string): Iter => ({ debut, fin });
const cal = (debut: string, fin: string, iterations: Iter[]) => verifierCalendrier({ debut, fin, iterations });
const reason = (r: { ok: boolean; reason?: string }): string | undefined => (r.ok ? undefined : r.reason);

// Requirement "Proposed iteration dates follow the iteration-end rule and stay editable", scenario "Proposed end on a Friday".
test("proposal: from a Monday start, the proposed end is start + length - 3 days, a Friday", () => {
  const p = proposerIterations({ debut: "2027-01-04", fin: "2027-02-12", longueur: 14 });
  assert.deepEqual(p[0], it("2027-01-04", "2027-01-15"));
  assert.equal(new Date(`${p[0]?.fin}T00:00:00Z`).getUTCDay(), 5);
});

// Same requirement, decision 5: the next iteration starts on the Monday after the previous end. The count is the length of the list, never typed.
test("proposal: successive iterations start on the following Monday over an aligned range", () => {
  const p = proposerIterations({ debut: "2027-01-04", fin: "2027-02-12", longueur: 14 });
  assert.deepEqual(p, [it("2027-01-04", "2027-01-15"), it("2027-01-18", "2027-01-29"), it("2027-02-01", "2027-02-12")]);
});

// Decision 8: on a range not aligned on the length, the proposal stops at the last whole iteration contained in the range, no partial one.
test("proposal: a range not aligned on the length stops at the last whole iteration contained in it", () => {
  const p = proposerIterations({ debut: "2027-01-04", fin: "2027-01-22", longueur: 14 });
  assert.deepEqual(p, [it("2027-01-04", "2027-01-15")]);
});

// Scenario "End of year" and decision 9: the end is bounded at 31 December, the next iteration starts the following Monday, in the next year.
test("proposal: a proposed end after 31 December is bounded at 31 December and the next iteration starts the following Monday", () => {
  const p = proposerIterations({ debut: "2027-12-27", fin: "2028-01-14", longueur: 14 });
  assert.deepEqual(p, [it("2027-12-27", "2027-12-31"), it("2028-01-03", "2028-01-14")]);
});

// Requirement "Load logic lives in pure functions": a proposal is deterministic and leaves its input unchanged.
test("proposal: pure, same input gives the same output and the input is not modified", () => {
  const entree = { debut: "2027-01-04", fin: "2027-02-12", longueur: 14 };
  const copie = structuredClone(entree);
  assert.deepEqual(proposerIterations(entree), proposerIterations(entree));
  assert.deepEqual(entree, copie);
});

// Consistency of the two functions (level U): an unedited proposal is accepted by the check of the same release.
test("proposal then check: an unedited proposal over an aligned range is accepted by verifierCalendrier", () => {
  const entree = { debut: "2027-01-04", fin: "2027-02-12", longueur: 14 };
  assert.deepEqual(cal(entree.debut, entree.fin, proposerIterations(entree)), { ok: true });
});

// Requirement "The calendar refuses a gap, an overlap or an iteration outside its release", scenario "Weekend between iterations" (the valid case).
test("check: a Friday end and the next Monday start are accepted, no gap", () => {
  assert.deepEqual(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-18", "2027-01-29")]), { ok: true });
});

test("check: release end before its start gives RELEASE_DATES_INVALID", () => {
  assert.equal(reason(cal("2027-01-29", "2027-01-04", [it("2027-01-04", "2027-01-15")])), "RELEASE_DATES_INVALID");
});

test("check: an iteration ending before its start gives ITERATION_DATES_INVALID", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-29", "2027-01-18")])), "ITERATION_DATES_INVALID");
});

// Scenario "Iteration outside the release".
test("check: the last iteration ending after the release end gives ITERATION_OUTSIDE_RELEASE", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-18", "2027-02-05")])), "ITERATION_OUTSIDE_RELEASE");
});

test("check: an iteration starting before the release start gives ITERATION_OUTSIDE_RELEASE", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-01", "2027-01-15"), it("2027-01-18", "2027-01-29")])), "ITERATION_OUTSIDE_RELEASE");
});

// Scenario "Overlap".
test("check: an iteration starting before the end of the previous one gives CALENDAR_OVERLAP", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-14", "2027-01-29")])), "CALENDAR_OVERLAP");
});

// Exact bound of the overlap: the next iteration starting on the end day of the previous one is an overlap of one day.
test("check: an overlap of a single day gives CALENDAR_OVERLAP", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-15", "2027-01-29")])), "CALENDAR_OVERLAP");
});

// Scenario "Gap".
test("check: a working day between two iterations gives CALENDAR_GAP", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-14"), it("2027-01-18", "2027-01-29")])), "CALENDAR_GAP");
});

// Scenario "Release start uncovered".
test("check: the first iteration starting on a working day after the release start gives CALENDAR_GAP", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-05", "2027-01-15"), it("2027-01-18", "2027-01-29")])), "CALENDAR_GAP");
});

// Requirement: "after its last one".
test("check: a working day of the release after the last iteration gives CALENDAR_GAP", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-18", "2027-01-28")])), "CALENDAR_GAP");
});

// Decision 7: the coverage of the bounds counts working days, a release starting on a Saturday has no gap.
test("check: a release starting on a Saturday whose first iteration starts the next Monday has no gap", () => {
  assert.deepEqual(cal("2027-01-02", "2027-01-15", [it("2027-01-04", "2027-01-15")]), { ok: true });
});

// Symmetric of the previous one: a release ending on a Saturday whose last iteration ends the Friday has no gap.
test("check: a release ending on a weekend whose last iteration ends the Friday has no gap", () => {
  assert.deepEqual(cal("2027-01-04", "2027-01-16", [it("2027-01-04", "2027-01-15")]), { ok: true });
});

// Boundary of ITERATION_DATES_INVALID: an iteration of a single day (start = end) is valid.
test("check: an iteration of a single day is accepted", () => {
  assert.deepEqual(cal("2027-01-04", "2027-01-04", [it("2027-01-04", "2027-01-04")]), { ok: true });
});

// Tester assumption (not in the fiche): the order of the list given does not change the verdict.
test("check: unsorted iterations give the verdict of the same iterations sorted", () => {
  assert.deepEqual(cal("2027-01-04", "2027-01-29", [it("2027-01-18", "2027-01-29"), it("2027-01-04", "2027-01-15")]), { ok: true });
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-18", "2027-01-29"), it("2027-01-04", "2027-01-14")])), "CALENDAR_GAP");
});

// Tester assumption (not in the fiche): no iteration at all leaves every working day uncovered.
test("check: an empty list of iterations gives CALENDAR_GAP", () => {
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [])), "CALENDAR_GAP");
});

// Decision 6: when several codes apply, the first in the order of the table of the design is returned.
test("check: several violations give the first code of the design order", () => {
  // release reversed and iteration reversed: RELEASE_DATES_INVALID comes first.
  assert.equal(reason(cal("2027-01-29", "2027-01-04", [it("2027-01-15", "2027-01-04")])), "RELEASE_DATES_INVALID");
  // iteration reversed, also outside the release and leaving a gap: ITERATION_DATES_INVALID before the others.
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-02-05", "2027-02-01")])), "ITERATION_DATES_INVALID");
  // outside the release and overlapping: ITERATION_OUTSIDE_RELEASE before CALENDAR_OVERLAP.
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-20"), it("2027-01-15", "2027-02-05")])), "ITERATION_OUTSIDE_RELEASE");
  // overlapping and leaving a gap at the end: CALENDAR_OVERLAP before CALENDAR_GAP.
  assert.equal(reason(cal("2027-01-04", "2027-01-29", [it("2027-01-04", "2027-01-15"), it("2027-01-14", "2027-01-20")])), "CALENDAR_OVERLAP");
});

// A refused release stores nothing: the decision is pure and never mutates what it is given.
test("check: pure, the input is not modified", () => {
  const entree = { debut: "2027-01-04", fin: "2027-01-29", iterations: [it("2027-01-04", "2027-01-14"), it("2027-01-18", "2027-01-29")] };
  const copie = structuredClone(entree);
  verifierCalendrier(entree);
  assert.deepEqual(entree, copie);
});

// Task 5.2: the sub-path `./big-room` of the contract package carries the module and the eight codes of the design (RELEASE_START_NO_FRIDAY added by the decision R-20261213-74 of Q10, RELEASE_COVERAGE_FIXED added by the decision of reserve#358; element added to a closed list, R-20261116-09).
test("sub-path: ./big-room points at src/big-room/pur.ts and the eight codes are exported", () => {
  const paquet = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8")) as { exports: Record<string, string> };
  assert.equal(paquet.exports["./big-room"], "./src/big-room/pur.ts");
  assert.deepEqual([...CODES_CALENDRIER].sort(), [
    "CALENDAR_GAP",
    "CALENDAR_OVERLAP",
    "ITERATION_DATES_INVALID",
    "ITERATION_OUTSIDE_RELEASE",
    "RELEASE_COVERAGE_FIXED",
    "RELEASE_DATES_INVALID",
    "RELEASE_START_NO_FRIDAY",
    "RELEASE_UNKNOWN",
  ]);
});