// Task 4.1 of mothra-bigroom-event-plan (tasks 4.5; requirements "Sync dates follow the holidays and leave periods with a reason", "Levels of the big room model
// are capped at three" (scenarios "One level", "Two levels"), "The annual calendar is proposed from the cadence ..."; BR27, BR28, BR33): written first by the
// tester agent, without reading the code. Level U, invented dates. Red by construction.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken, exported by `contract/src/big-room/pur.ts`:
// `placerSynchros({ levels, iterations, syncs, feries, conges })` with `syncs` = the `syncs` record of the model ({ group, program }: { active, weekday,
// weekOfIteration, ... }), `iterations` = [{ debut, fin }] (a Monday start), the nominal date being the iteration start + (weekOfIteration - 1) weeks + the
// weekday (monday = +0); it returns [{ type: "group" | "program", iteration: <1-based>, date, status: "planned" | "moved" | "cancelled", code? }]: a moved
// occurrence carries its new date and `sync_moved_holiday`; a cancelled one keeps its nominal date (it is shown in the annual calendar) and carries
// `sync_cancelled_leave` or `sync_cancelled_no_working_day`. `composerCalendrierAnnuel({ modele, releases, feries })` with `releases` = [{ id, debut, fin,
// iterations, dateEvenement: string | null }] returns { cycles: [{ id, debut, fin, iterations, dateEvenement, avertissements: string[], jalons: [{ label, date,
// code? }], synchros: [...as placerSynchros...] }] } in the order of the releases, the milestones and the syncs of the model placed by the pure functions
// from the model's own leave periods and the given holidays; without a date of event a cycle has no milestone.
import assert from "node:assert/strict";
import { test } from "node:test";

import { composerCalendrierAnnuel, placerSynchros } from "../src/big-room/pur.ts";
import { avec, modeleDeuxNiveaux, modeleUnNiveau } from "./modele-synthetique.ts";

type Occ = { type: string; iteration: number; date: string; status: string; code?: string };
const ITERATIONS = [
  { debut: "2027-01-04", fin: "2027-01-15" },
  { debut: "2027-01-18", fin: "2027-01-29" },
  { debut: "2027-02-01", fin: "2027-02-12" },
];
const syncs = (groupe: Record<string, unknown>, programme: Record<string, unknown>) => ({
  group: { active: true, weekday: "tuesday", weekOfIteration: 2, durationMinutes: 30, firstDurationMinutes: 45, ...groupe },
  program: { active: true, weekday: "wednesday", weekOfIteration: 2, durationMinutes: 60, firstDurationMinutes: 90, ...programme },
});
const placer = (levels: number, s: ReturnType<typeof syncs>, feries: string[] = [], conges: Array<{ from: string; to: string }> = []): Occ[] =>
  placerSynchros({ levels, iterations: ITERATIONS, syncs: s, feries, conges }) as Occ[];
const de = (occ: Occ[], type: string) => occ.filter((o) => o.type === type);

// Scenario "One level": no group sync, no sync at all.
test("One level: no sync is placed, even when the syncs are declared active", () => {
  assert.deepEqual(placer(1, syncs({}, {})), []);
});

// Scenario "Two levels": a group sync before each Program Sync, in the same iteration.
test("Two levels: each Program Sync occurrence is preceded, in the same iteration, by one group sync occurrence", () => {
  const occ = placer(2, syncs({}, {}));
  assert.equal(de(occ, "program").length, 3, "one Program Sync per iteration");
  assert.equal(de(occ, "group").length, 3, "one group sync per iteration before it (not one per group)");
  for (const p of de(occ, "program")) {
    const g = de(occ, "group").filter((x) => x.iteration === p.iteration);
    assert.equal(g.length, 1, `iteration ${p.iteration}`);
    assert.ok(g[0]!.date < p.date, `group sync ${g[0]!.date} before Program Sync ${p.date}`);
  }
  assert.deepEqual(de(occ, "program").map((o) => o.date), ["2027-01-13", "2027-01-27", "2027-02-10"]);
  assert.deepEqual(de(occ, "group").map((o) => o.date), ["2027-01-12", "2027-01-26", "2027-02-09"]);
  assert.ok(occ.every((o) => o.status === "planned" && o.code === undefined));
});

test("three levels: the same mechanics repeat one level up, the group syncs still precede the Program Sync", () => {
  const occ = placer(3, syncs({}, {}));
  assert.ok(de(occ, "program").length === 3 && de(occ, "group").length >= 3);
  for (const p of de(occ, "program")) {
    assert.ok(de(occ, "group").some((g) => g.iteration === p.iteration && g.date < p.date));
  }
});

test("an inactive sync is not placed", () => {
  assert.deepEqual(de(placer(2, syncs({ active: false }, {})), "group"), []);
  assert.deepEqual(de(placer(2, syncs({}, { active: false })), "program"), []);
});

// Scenario "Holiday".
test("Holiday: an occurrence on a holiday moves to the nearest working day of the same week with sync_moved_holiday", () => {
  const occ = placer(2, syncs({ active: false }, { weekday: "monday" }), ["2027-01-11"]);
  const p = de(occ, "program");
  assert.equal(p.length, 3);
  assert.deepEqual({ date: p[0]!.date, status: p[0]!.status, code: p[0]!.code }, { date: "2027-01-12", status: "moved", code: "sync_moved_holiday" });
  assert.deepEqual({ status: p[1]!.status, code: p[1]!.code }, { status: "planned", code: undefined }, "the other iterations are untouched");
  const vendredi = de(placer(2, syncs({ active: false }, { weekday: "friday" }), ["2027-01-15"]), "program");
  assert.deepEqual({ date: vendredi[0]!.date, code: vendredi[0]!.code }, { date: "2027-01-14", code: "sync_moved_holiday" });
});

// Scenario "Leave period".
test("Leave period: an occurrence inside a leave period is cancelled, kept in the calendar with sync_cancelled_leave", () => {
  const occ = placer(2, syncs({ active: false }, {}), [], [{ from: "2027-01-11", to: "2027-01-15" }]);
  const p = de(occ, "program");
  assert.equal(p.length, 3, "a cancelled occurrence is still listed");
  assert.deepEqual({ date: p[0]!.date, status: p[0]!.status, code: p[0]!.code }, { date: "2027-01-13", status: "cancelled", code: "sync_cancelled_leave" });
  assert.equal(p[1]!.status, "planned");
});

// Scenario "Week without a working day".
test("Week without a working day: the occurrence is cancelled with sync_cancelled_no_working_day and not moved to another week", () => {
  const semaine = ["2027-01-11", "2027-01-12", "2027-01-13", "2027-01-14", "2027-01-15"];
  const occ = placer(2, syncs({ active: false }, {}), semaine);
  const p = de(occ, "program").filter((o) => o.iteration === 1);
  assert.equal(p.length, 1);
  assert.equal(p[0]!.status, "cancelled");
  assert.equal(p[0]!.code, "sync_cancelled_no_working_day");
  assert.ok(semaine.includes(p[0]!.date), "never dated in another week");
});

test("the placement is pure: the input is not modified, the same input gives the same occurrences", () => {
  const entree = { levels: 2, iterations: ITERATIONS, syncs: syncs({}, {}), feries: ["2027-01-13"], conges: [] as Array<{ from: string; to: string }> };
  const copie = structuredClone(entree);
  assert.deepEqual(placerSynchros(entree), placerSynchros(entree));
  assert.deepEqual(entree, copie);
});

// The annual calendar composed from the model (scenarios "One level" and "Two levels" of the calendar).
const RELEASE = {
  id: "release-synthetique-1",
  debut: "2027-01-04",
  fin: "2027-03-26",
  iterations: [
    { debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }, { debut: "2027-02-01", fin: "2027-02-12" },
    { debut: "2027-02-15", fin: "2027-02-26" }, { debut: "2027-03-01", fin: "2027-03-12" }, { debut: "2027-03-15", fin: "2027-03-26" },
  ],
  dateEvenement: "2027-03-29",
};
type Cycle = { id: string; dateEvenement: string | null; avertissements: string[]; jalons: Array<{ label: string; date: string | null }>; synchros: Occ[] };
const composer = (modele: Record<string, unknown>, releases: unknown[], feries: string[] = []) =>
  (composerCalendrierAnnuel({ modele, releases, feries }) as { cycles: Cycle[] }).cycles;

test("annual calendar, two levels: in each iteration of the cycle the Program Sync is preceded by one group sync", () => {
  const [c] = composer(modeleDeuxNiveaux(), [RELEASE]);
  const programmes = c!.synchros.filter((o) => o.type === "program");
  assert.equal(programmes.length, 6);
  for (const p of programmes) {
    const g = c!.synchros.filter((o) => o.type === "group" && o.iteration === p.iteration);
    assert.equal(g.length, 1);
    assert.ok(g[0]!.date < p.date);
  }
});

test("annual calendar, one level: the cycle holds no sync", () => {
  const modele = avec(modeleUnNiveau(), (m) => { m.syncs.group.active = true; m.syncs.program.active = true; });
  assert.deepEqual(composer(modele, [RELEASE])[0]!.synchros, []);
});

test("annual calendar: the milestones of the model are placed from the event date, its warnings are listed, a release without event date holds no milestone", () => {
  const cycles = composer(modeleUnNiveau(), [RELEASE, { ...RELEASE, id: "release-synthetique-2", dateEvenement: null }]);
  assert.equal(cycles.length, 2);
  assert.equal(cycles[0]!.dateEvenement, "2027-03-29");
  assert.deepEqual(cycles[0]!.jalons.map((j) => j.date), ["2027-03-01", "2027-03-08", "2027-03-15", "2027-03-15", "2027-03-22", "2027-03-22"]);
  assert.deepEqual(cycles[0]!.avertissements, []);
  assert.equal(cycles[1]!.dateEvenement, null);
  assert.deepEqual(cycles[1]!.jalons, []);
});

test("annual calendar: a date in a leave period of the model and a date on a holiday give the warnings, and the milestones avoid both", () => {
  const modele = avec(modeleUnNiveau(), (m) => { m.leavePeriods = [{ from: "2027-03-29", to: "2027-04-02" }]; });
  const [c] = composer(modele, [RELEASE]);
  assert.deepEqual(c!.avertissements, ["event_in_leave_period"]);
  assert.equal(c!.dateEvenement, "2027-03-29", "stored all the same, never refused");
  const [f] = composer(modeleUnNiveau(), [RELEASE], ["2027-03-29"]);
  assert.deepEqual(f!.avertissements, ["event_on_holiday"]);
  for (const j of f!.jalons) assert.notEqual(j.date, "2027-03-29");
});
