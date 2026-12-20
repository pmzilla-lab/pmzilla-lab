// Task 4.1 of mothra-bigroom-event-plan (task 4.5; requirements "The annual calendar is proposed from the cadence and the number of cycles is deduced", "The event
// date is proposed and set by the organiser, with warnings and no refusal"; BR27): written first by the tester agent, without reading the code. Level U,
// invented dates. Red by construction: the functions do not exist yet.
// Assumptions of the tester not settled by the spec (names "to confirm at their task", BR27), to confirm and never to weaken, all exported by
// `contract/src/big-room/pur.ts`: `proposerAnnee({ debut, longueur, cadence: { iterationsPerCycle, transitionIterations, eventWeekWithoutIteration } })` returns
// the cycles [{ debut, fin, iterations: [{ debut, fin }] }] (debut = start of the first iteration, fin = end of the last one, iterations by the rule of
// `proposerIterations`), the first cycle starting at `debut` (a Monday); between two cycles there is the event week when configured (one week, Monday to
// Friday, covered by no iteration) and the transition iterations (`transitionIterations` iterations of `longueur` days, outside any cycle), so the next cycle
// starts at (end of the previous cycle's last iteration slot) + 7 days when the event week is configured, + `longueur` days per transition iteration. The
// number of cycles is the length of `iterationsPerCycle`, never an input. `proposerDateEvenement({ debutCycleSuivant, feries, conges })` returns the first
// working day (Monday to Friday, not in `feries`) of the week before the first day of the next cycle, `conges` being [{ from, to }]. 
// `avertissementsDateEvenement({ date, feries, conges })` returns the warning codes (`event_on_holiday`, `event_in_leave_period`), never a refusal.
import assert from "node:assert/strict";
import { test } from "node:test";

import { avertissementsDateEvenement, proposerAnnee, proposerDateEvenement, verifierCalendrier } from "../src/big-room/pur.ts";

type Cycle = { debut: string; fin: string; iterations: Array<{ debut: string; fin: string }> };
const cadence = (iterationsPerCycle: number[], transitionIterations = 0, eventWeekWithoutIteration = false) => ({ iterationsPerCycle, transitionIterations, eventWeekWithoutIteration });
const annee = (iterationsPerCycle: number[], transitionIterations = 0, eventWeek = false): Cycle[] =>
  proposerAnnee({ debut: "2027-01-04", longueur: 14, cadence: cadence(iterationsPerCycle, transitionIterations, eventWeek) }) as Cycle[];

// Scenario "Cycles of different lengths".
test("Cycles of different lengths: each cycle holds its own number of iterations and passes the calendar checks", () => {
  const cycles = annee([6, 4]);
  assert.equal(cycles.length, 2);
  assert.equal(cycles[0]!.iterations.length, 6);
  assert.equal(cycles[1]!.iterations.length, 4);
  for (const c of cycles) {
    assert.deepEqual(verifierCalendrier({ debut: c.debut, fin: c.fin, iterations: c.iterations }), { ok: true }, `cycle from ${c.debut}`);
  }
  assert.deepEqual([cycles[0]!.debut, cycles[0]!.fin], ["2027-01-04", "2027-03-26"]);
  assert.equal(cycles[1]!.debut, "2027-03-29", "no event week, no transition: the next cycle starts on the next Monday");
  assert.deepEqual([cycles[1]!.iterations[0], cycles[1]!.iterations[3]], [{ debut: "2027-03-29", fin: "2027-04-09" }, { debut: "2027-05-10", fin: "2027-05-21" }]);
});

test("the number of cycles is deduced from the cadence, never accepted as an input", () => {
  const trois = annee([6, 4, 5]);
  assert.equal(trois.length, 3);
  const avecNombre = proposerAnnee({ debut: "2027-01-04", longueur: 14, cadence: cadence([6, 4]), nombreDeCycles: 5, cycleCount: 5, count: 5 } as never) as Cycle[];
  assert.equal(avecNombre.length, 2, "a typed count changes nothing");
});

// Scenario "Event week without iteration".
test("Event week without iteration: no proposed iteration covers the week before the first day of the next cycle", () => {
  const cycles = annee([6, 4], 0, true);
  assert.equal(cycles[0]!.fin, "2027-03-26");
  assert.equal(cycles[1]!.debut, "2027-04-05", "the event week 29 March to 2 April sits between the cycles");
  const semaine = ["2027-03-29", "2027-03-30", "2027-03-31", "2027-04-01", "2027-04-02"];
  for (const c of cycles) {
    for (const it of c.iterations) {
      assert.ok(!semaine.some((j) => it.debut <= j && j <= it.fin), `iteration ${it.debut} to ${it.fin} covers the event week`);
    }
  }
  for (const c of cycles) assert.deepEqual(verifierCalendrier({ debut: c.debut, fin: c.fin, iterations: c.iterations }), { ok: true });
});

test("transition iterations sit outside any cycle: they push the next cycle by their length", () => {
  const sans = annee([6, 4], 0, false);
  const avec1 = annee([6, 4], 1, false);
  assert.equal(avec1[0]!.iterations.length, 6);
  assert.equal(avec1[1]!.debut, "2027-04-12", "one transition iteration of 14 days");
  assert.equal(sans[1]!.debut, "2027-03-29");
  const avecEtSemaine = annee([6, 4], 1, true);
  assert.equal(avecEtSemaine[1]!.debut, "2027-04-19", "event week (7 days) and one transition iteration (14 days)");
});

test("the proposal is pure and the first cycle is proposed from the given start", () => {
  const entree = { debut: "2027-01-04", longueur: 14, cadence: cadence([6, 4], 1, true) };
  const copie = structuredClone(entree);
  assert.deepEqual(proposerAnnee(entree), proposerAnnee(entree));
  assert.deepEqual(entree, copie);
});

// Requirement "The event date is proposed ...": the first working day of the week before the first day of the next cycle.
test("proposed event date: the first working day of the week before the first day of the next cycle", () => {
  assert.equal(proposerDateEvenement({ debutCycleSuivant: "2027-04-05", feries: [], conges: [] }), "2027-03-29");
  assert.equal(proposerDateEvenement({ debutCycleSuivant: "2027-03-29", feries: [], conges: [] }), "2027-03-22");
});

test("proposed event date: a holiday on the Monday gives the next working day of that same week", () => {
  assert.equal(proposerDateEvenement({ debutCycleSuivant: "2027-04-05", feries: ["2027-03-29"], conges: [] }), "2027-03-30");
  assert.equal(proposerDateEvenement({ debutCycleSuivant: "2027-04-05", feries: ["2027-03-29", "2027-03-30"], conges: [] }), "2027-03-31");
});

test("proposed event date: a function of the year of the next cycle only, pure, and the proposal is stored by nobody (a string)", () => {
  const entree = { debutCycleSuivant: "2028-01-03", feries: ["2027-12-27"], conges: [] };
  const copie = structuredClone(entree);
  assert.equal(proposerDateEvenement(entree), "2027-12-28", "the week of 27 December: the Monday is a holiday");
  assert.deepEqual(entree, copie);
});

// Scenario "Date in a leave period": warning codes, never a refusal.
test("warnings: a date on a holiday gives event_on_holiday, in a leave period event_in_leave_period, both when both, none otherwise", () => {
  const feries = ["2027-05-13"];
  const conges = [{ from: "2027-08-02", to: "2027-08-27" }];
  assert.deepEqual(avertissementsDateEvenement({ date: "2027-05-13", feries, conges }), ["event_on_holiday"]);
  assert.deepEqual(avertissementsDateEvenement({ date: "2027-08-10", feries, conges }), ["event_in_leave_period"]);
  assert.deepEqual([...avertissementsDateEvenement({ date: "2027-08-10", feries: ["2027-08-10"], conges })].sort(), ["event_in_leave_period", "event_on_holiday"]);
  assert.deepEqual(avertissementsDateEvenement({ date: "2027-03-08", feries, conges }), []);
  assert.deepEqual(avertissementsDateEvenement({ date: "2027-08-02", feries, conges }), ["event_in_leave_period"], "the first day of the period is inside it");
  assert.deepEqual(avertissementsDateEvenement({ date: "2027-08-27", feries, conges }), ["event_in_leave_period"], "the last day of the period is inside it");
  assert.deepEqual(avertissementsDateEvenement({ date: "2027-08-30", feries, conges }), [], "the day after the period is outside it");
});
