// Amendment of the spec of need 1a (author's answers of 2026-12-13, Q10; design BR3; requirements "Proposed iteration dates follow the iteration-end rule and
// stay editable" and "A release start with no Friday before the first planned end is refused"): written first by the tester agent. Level U, the nine
// dated scenarios of the spec, the dates being those of the spec. Rule: planned end = start + length - 3 days; a Monday start ends on it; any other start ends on
// the last Friday on or before it; every end is bounded at 31 December; the next iteration starts on the first working day after the previous end (January
// included); a start with no Friday from the start to the planned end, both included, is refused with RELEASE_START_NO_FRIDAY and nothing is proposed.
// Assumptions of the tester, to confirm and never to weaken: the refusal is an Error whose message is the code (as RELEASE_DATES_INVALID of the same function);
// the code is the seventh of CODES_CALENDRIER.
import assert from "node:assert/strict";
import { test } from "node:test";

import { CODES_CALENDRIER, proposerIterations } from "../src/big-room/pur.ts";

type Iter = { debut: string; fin: string };
const it = (debut: string, fin: string): Iter => ({ debut, fin });
const jour = (d: string): number => new Date(`${d}T00:00:00Z`).getUTCDay();
const L14 = (debut: string, fin: string) => proposerIterations({ debut, fin, longueur: 14 });

// Scenarios "Proposed end on a Friday", "Start on a Tuesday" ... "Start on a Sunday": every start of the week of 2027-02-01, the first iteration ends on
// Friday 2027-02-12, the second starts on Monday 2027-02-15 and ends on its own planned end, Friday 2027-02-26.
const SEPT_JOURS: Array<[string, string]> = [
  ["Monday", "2027-02-01"],
  ["Tuesday", "2027-02-02"],
  ["Wednesday", "2027-02-03"],
  ["Thursday", "2027-02-04"],
  ["Friday", "2027-02-05"],
  ["Saturday", "2027-02-06"],
  ["Sunday", "2027-02-07"],
];
for (const [nom, debut] of SEPT_JOURS) {
  test(`proposal: a start on a ${nom} (${debut}) ends on Friday 2027-02-12 and the second iteration starts on Monday 2027-02-15`, () => {
    const p = L14(debut, "2027-02-26");
    assert.deepEqual(p, [it(debut, "2027-02-12"), it("2027-02-15", "2027-02-26")]);
    assert.equal(jour(p[0]!.fin), 5, "the first end is a Friday");
    assert.equal(jour(p[1]!.debut), 1, "the second start is a Monday");
  });
}

test("proposal: no iteration exceeds the configured length, whatever the start day", () => {
  for (const [, debut] of SEPT_JOURS) {
    for (const i of L14(debut, "2027-04-30")) {
      const jours = (Date.parse(`${i.fin}T00:00:00Z`) - Date.parse(`${i.debut}T00:00:00Z`)) / 86_400_000;
      assert.ok(jours <= 14 - 3, `${i.debut} to ${i.fin} exceeds the length`);
    }
  }
});

// Scenario "End of year": an end after 31 December is 31 December; the next iteration starts on the first working day after, 2027-01-01 (a Friday).
test("proposal: an end after 31 December is bounded at 31 December, the next start is the first working day after", () => {
  const p = L14("2026-12-28", "2027-01-08");
  assert.deepEqual(p[0], it("2026-12-28", "2026-12-31"));
  assert.equal(p[1]?.debut, "2027-01-01");
});

// Scenario "31 December in mid-week": 2026-12-21 to Thursday 2026-12-31, then Friday 2027-01-01 to Friday 2027-01-08, then Monday 2027-01-11.
test("proposal: 31 December in mid-week, the second iteration starts on Friday 2027-01-01 and ends on Friday 2027-01-08, the third on Monday 2027-01-11", () => {
  const p = L14("2026-12-21", "2027-01-22");
  assert.deepEqual(p, [it("2026-12-21", "2026-12-31"), it("2027-01-01", "2027-01-08"), it("2027-01-11", "2027-01-22")]);
  assert.equal(jour(p[0]!.fin), 4, "Thursday 31 December");
});

test("proposal: the next iteration starts on the first working day after the previous end, never on a weekend", () => {
  for (const [, debut] of SEPT_JOURS) {
    const p = L14(debut, "2027-06-30");
    for (let k = 1; k < p.length; k++) {
      const d = jour(p[k]!.debut);
      assert.ok(d >= 1 && d <= 5, `${p[k]!.debut} is not a working day`);
    }
  }
});

// Scenario "No Friday, proposal refused": Saturday 2027-02-06 with a length of 7, planned end Wednesday 2027-02-10.
test("proposal: a start with no Friday up to the planned end is refused with RELEASE_START_NO_FRIDAY and nothing is proposed", () => {
  assert.throws(() => proposerIterations({ debut: "2027-02-06", fin: "2027-03-05", longueur: 7 }), (e: unknown) => e instanceof Error && e.message === "RELEASE_START_NO_FRIDAY");
});

test("proposal: both ends of the span count for the Friday (a Friday start, a Friday planned end) and a Monday start of 7 days is not refused", () => {
  assert.doesNotThrow(() => proposerIterations({ debut: "2027-02-05", fin: "2027-03-05", longueur: 7 }), "a Friday start holds a Friday");
  assert.doesNotThrow(() => proposerIterations({ debut: "2027-02-01", fin: "2027-03-05", longueur: 7 }), "Monday to Friday holds a Friday");
  assert.throws(() => proposerIterations({ debut: "2027-02-07", fin: "2027-03-05", longueur: 7 }), (e: unknown) => e instanceof Error && e.message === "RELEASE_START_NO_FRIDAY", "Sunday to Thursday holds none");
});

// Closed list, element added by the decision of reserve#358 (RELEASE_COVERAGE_FIXED, eighth code; R-20261116-09): RELEASE_START_NO_FRIDAY stays the seventh.
test("the code RELEASE_START_NO_FRIDAY is the seventh code of the calendar, the list is exactly the eight codes", () => {
  assert.ok((CODES_CALENDRIER as readonly string[]).includes("RELEASE_START_NO_FRIDAY"));
  assert.equal(CODES_CALENDRIER.indexOf("RELEASE_START_NO_FRIDAY"), 6);
  assert.deepEqual([...CODES_CALENDRIER], [
    "RELEASE_DATES_INVALID",
    "ITERATION_DATES_INVALID",
    "ITERATION_OUTSIDE_RELEASE",
    "CALENDAR_OVERLAP",
    "CALENDAR_GAP",
    "RELEASE_UNKNOWN",
    "RELEASE_START_NO_FRIDAY",
    "RELEASE_COVERAGE_FIXED",
  ]);
  assert.equal(CODES_CALENDRIER.length, 8);
});
