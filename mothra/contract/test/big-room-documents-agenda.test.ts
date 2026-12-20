// Task 5.1 of mothra-bigroom-event-documents (task 5.2; requirement "The event agenda is computed from session templates"; BR30): written first by the tester agent, without reading the code. Level U, invented values only (design
// BR35). Red by construction. Assumptions of the tester not settled by the spec, to confirm and never to weaken: the pure functions are exported by
// `contract/src/big-room/pur.ts` (package export `@mothra/contract/big-room`); every input shape is pinned in `big-room-documents-aide.ts`, the one place to
// correct if the closed schema of task 5.4 names a key otherwise.
import assert from "node:assert/strict";
import { test } from "node:test";

import { fonction } from "./big-room-documents-aide.ts";

type Session = { session: string; minutes: number; role: string; audience: string[]; perGroup: boolean };
const s = (session: string, minutes: number, perGroup = false): Session => ({ session, minutes, role: "organiser", audience: ["all"], perGroup });
const agenda = (sessions: Session[], groups = 3, endOfDay = "17:00") =>
  fonction("composerAgenda")({ startTime: "09:00", endOfDay, groups, days: [{ sessions }] }) as {
    days: Array<{ sessions: Array<{ session: string; start: string; end: string; minutes: number }>; warnings: string[] }>;
  };

test("Session repeated per group: a plan review of ten minutes with three groups lasts thirty minutes and the next session starts after them", () => {
  const [jour] = agenda([s("opening", 30), s("planReview", 10, true), s("break", 15)]).days;
  assert.deepEqual(jour!.sessions.map((x) => [x.session, x.start, x.end]), [["opening", "09:00", "09:30"], ["planReview", "09:30", "10:00"], ["break", "10:00", "10:15"]]);
  assert.equal(jour!.sessions[1]!.minutes, 30);
  assert.deepEqual(jour!.warnings, []);
});

test("a per-group session with one group keeps its own duration, and a session not repeated is not multiplied", () => {
  const [jour] = agenda([s("planReview", 10, true), s("opening", 20)], 1).days;
  assert.deepEqual(jour!.sessions.map((x) => x.end), ["09:10", "09:30"]);
});

test("Overrun: sessions ending after the end of day are all kept and the day carries agenda_overrun, nothing cut", () => {
  const [jour] = agenda([s("opening", 60), s("planReview", 60, true), s("closing", 30)], 3, "12:00").days;
  assert.equal(jour!.sessions.length, 3);
  assert.deepEqual(jour!.sessions.map((x) => x.end), ["10:00", "13:00", "13:30"]);
  assert.deepEqual(jour!.warnings, ["agenda_overrun"]);
});

test("a day ending exactly at the end of day carries no warning", () => {
  const [jour] = agenda([s("opening", 480)]).days;
  assert.equal(jour!.sessions[0]!.end, "17:00");
  assert.deepEqual(jour!.warnings, []);
});

test("one to three days: each day starts again at the start time, and a three-day variant needs no other code", () => {
  const r = fonction("composerAgenda")({ startTime: "09:00", endOfDay: "17:00", groups: 2, days: [{ sessions: [s("opening", 30)] }, { sessions: [s("planReview", 15, true)] }, { sessions: [s("closing", 45)] }] });
  assert.deepEqual(r.days.map((d: any) => d.sessions[0].start), ["09:00", "09:00", "09:00"]);
  assert.equal(r.days[1].sessions[0].end, "09:30");
});

test("the agenda is a pure function: the same input gives the same answer and the input is not modified", () => {
  const entree = { startTime: "09:00", endOfDay: "17:00", groups: 3, days: [{ sessions: [s("planReview", 10, true)] }] };
  const copie = JSON.parse(JSON.stringify(entree));
  const f = fonction("composerAgenda");
  assert.deepEqual(f(entree), f(entree));
  assert.deepEqual(entree, copie);
});
