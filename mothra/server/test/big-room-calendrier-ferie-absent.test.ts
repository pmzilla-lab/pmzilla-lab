// Requirement "The event plan warns when the organiser's holiday calendar is missing" (scenario "Organiser's holiday calendar missing"; design BR27,
// "Codes in answers"), added by Ada's amendment of 2026-12-15, and the level of a group sync in the annual calendar ("Three levels", BR33): written first by the
// tester agent, without reading the code. Level U, invented identifiers and dates, a storage double, no database. Red by construction.
// Assumptions of the tester, to confirm and never to weaken: the warning is the string `holiday_calendar_missing` in the `avertissements` array of the event plan
// (GET event-plan), of the event-date answer (PUT event-date) and of every cycle of the annual calendar; the three answers succeed (200) and are computed with
// no holiday; the missing cases are the variable absent (null), the file absent, unreadable, the calendar of the model undeclared or declared with an invalid
// date; a file that declares the calendar carries no such warning and keeps `event_on_holiday`; each group sync occurrence of the annual calendar carries its
// `level` (2 or 3), the Program Sync none (absent or null); the group sync of level 3 is the key `syncs.groupLevel3` of the model.
import assert from "node:assert/strict";
import { test } from "node:test";

import { avec, modeleDeuxNiveaux, modeleUnNiveau } from "./modele-synthetique.ts";
import { BASE, ORGANISATEUR, cheminAbsent, depotQuiSert, ecrire, monter, release } from "./big-room-aide-propositions.ts";

const AVERTISSEMENT = "holiday_calendar_missing";
const PLAN = (id: string) => `${BASE}/releases/${id}/event-plan`;
const DATE = (id: string) => `${BASE}/releases/${id}/event-date`;
const ANNUEL = `${BASE}/annual-calendar?year=2027`;

const MANQUES: Array<[string, () => string | null]> = [
  ["variable absent", () => null],
  ["file absent", () => cheminAbsent()],
  ["file unreadable", () => ecrire('{ "calendars": { "cal-a": ["2027-12-27"')],
  ["calendar of the model undeclared", () => ecrire({ calendars: { "cal-b": ["2027-12-27"] } })],
  ["calendar declared with an invalid date", () => ecrire({ calendars: { "cal-a": ["2027-12-27", "not-a-date"] } })],
];

async function lire(fichierFeries: string | null, modele = modeleUnNiveau()) {
  const { depot } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", modele, "2027-12-27")], true);
  const { app, journal } = await monter(depot, ecrire(modele), fichierFeries);
  const plan = await app.inject({ method: "GET", url: PLAN("r1"), headers: ORGANISATEUR });
  const date = await app.inject({ method: "PUT", url: DATE("r1"), headers: ORGANISATEUR, payload: { date: "2027-12-27" } });
  const annuel = await app.inject({ method: "GET", url: ANNUEL, headers: ORGANISATEUR });
  return { app, journal, plan, date, annuel };
}

test("Organiser's holiday calendar missing: the event plan, the event-date answer and the annual calendar succeed, each carrying holiday_calendar_missing and no holiday warning", async () => {
  for (const [nom, fichier] of MANQUES) {
    const { app, plan, date, annuel } = await lire(fichier());
    assert.equal(plan.statusCode, 200, `${nom} plan: ${plan.body}`);
    assert.equal(date.statusCode, 200, `${nom} date: ${date.body}`);
    assert.equal(annuel.statusCode, 200, `${nom} annual: ${annuel.body}`);
    const avertissementsPlan = (plan.json() as { avertissements: string[] }).avertissements;
    const avertissementsDate = (date.json() as { avertissements: string[] }).avertissements;
    const cycles = (annuel.json() as { cycles: Array<{ avertissements: string[] }> }).cycles;
    assert.ok(avertissementsPlan.includes(AVERTISSEMENT), `${nom} plan: ${avertissementsPlan.join(",")}`);
    assert.ok(avertissementsDate.includes(AVERTISSEMENT), `${nom} date: ${avertissementsDate.join(",")}`);
    assert.equal(cycles.length, 1, nom);
    assert.ok(cycles[0]!.avertissements.includes(AVERTISSEMENT), `${nom} annual: ${cycles[0]!.avertissements.join(",")}`);
    for (const liste of [avertissementsPlan, avertissementsDate, cycles[0]!.avertissements]) assert.ok(!liste.includes("event_on_holiday"), `${nom}: computed with no holiday`);
    await app.close();
  }
});

test("Organiser's holiday calendar missing: the event date is stored (the write is reached, never refused), and the start log holds the code and a position, never a date", async () => {
  for (const [nom, fichier] of MANQUES) {
    const { depot, appels } = depotQuiSert([release("r1", "2027-11-22", "2027-12-03", modeleUnNiveau())], true);
    const { app, journal } = await monter(depot, ecrire(modeleUnNiveau()), fichier());
    const r = await app.inject({ method: "PUT", url: DATE("r1"), headers: ORGANISATEUR, payload: { date: "2027-12-27" } });
    assert.equal(r.statusCode, 200, `${nom}: ${r.body}`);
    assert.ok(appels.includes("ecrireDateEvenement"), `${nom}: the date is stored`);
    const ligne = journal.texte().split("\n").find((l) => l.includes("HOLIDAY_CALENDAR_MISSING"));
    assert.ok(ligne !== undefined, `${nom}: the start log holds the code`);
    assert.match(ligne!, /"position":"[^"]+"/, nom);
    assert.ok(!journal.texte().includes("2027-12-27"), `${nom}: a date of the file or of the request is in the log`);
    await app.close();
  }
});

test("control: a file that declares the calendar of the model carries no holiday_calendar_missing and keeps event_on_holiday", async () => {
  const { app, journal, plan, date, annuel } = await lire(ecrire({ calendars: { "cal-a": ["2027-12-27"] } }));
  for (const r of [plan, date, annuel]) assert.equal(r.statusCode, 200, r.body);
  assert.ok(!plan.body.includes(AVERTISSEMENT) && !date.body.includes(AVERTISSEMENT) && !annuel.body.includes(AVERTISSEMENT));
  assert.ok((date.json() as { avertissements: string[] }).avertissements.includes("event_on_holiday"));
  assert.ok(!journal.texte().includes("HOLIDAY_CALENDAR_MISSING"));
  await app.close();
});

test("the warning is in the closed answers: the three routes name it without any other new field and without the label of the model", async () => {
  const { app, plan, annuel } = await lire(null);
  assert.deepEqual(Object.keys(plan.json() as object).sort(), ["avertissements", "dateEvenement", "jalons", "synchros"]);
  assert.deepEqual(Object.keys((annuel.json() as { cycles: object[] }).cycles[0]!).sort(), ["avertissements", "dateEvenement", "debut", "fin", "id", "jalons", "synchros"]);
  await app.close();
});

// Scenario "Three levels", seen through the annual calendar.
test("Three levels: each iteration of the annual calendar holds, in date order, a group sync of level 2, a group sync of level 3 and a Program Sync with no level", async () => {
  const jour = (weekday: string) => ({ active: true, weekday, weekOfIteration: 2, durationMinutes: 30, firstDurationMinutes: 45 });
  const modele = avec(modeleDeuxNiveaux(), (m) => {
    m.levels = 3;
    m.groups = { level3: 2 };
    m.syncs.group = jour("monday");
    m.syncs.groupLevel3 = jour("tuesday");
    m.syncs.program = jour("wednesday");
  });
  const { depot } = depotQuiSert([release("r1", "2027-01-04", "2027-01-15", modele)]);
  const { app } = await monter(depot, ecrire(modele), ecrire({ calendars: { "cal-a": [] } }));
  const r = await app.inject({ method: "GET", url: ANNUEL, headers: ORGANISATEUR });
  assert.equal(r.statusCode, 200, r.body);
  const { cycles } = r.json() as { cycles: Array<{ synchros: Array<{ type: string; rank: number; date: string; level?: number | null }> }> };
  const syncs = [...cycles[0]!.synchros].sort((a, b) => (a.date < b.date ? -1 : 1));
  assert.deepEqual(syncs.map((s) => [s.type, s.level ?? null, s.date]), [["group", 2, "2027-01-11"], ["group", 3, "2027-01-12"], ["program", null, "2027-01-13"]]);
  await app.close();
});

test("Group sync of level 3 with two levels: the model file is invalid, the routes answer 500 BIG_ROOM_MODEL_INVALID and the start log holds the code and a position", async () => {
  const modele = avec(modeleDeuxNiveaux(), (m) => { m.syncs.groupLevel3 = { active: true, weekday: "tuesday", weekOfIteration: 2, durationMinutes: 30, firstDurationMinutes: 45 }; });
  const { depot, appels } = depotQuiSert([]);
  const { app, journal } = await monter(depot, ecrire(modele), ecrire({ calendars: { "cal-a": [] } }));
  const r = await app.inject({ method: "GET", url: ANNUEL, headers: ORGANISATEUR });
  assert.equal(r.statusCode, 500, r.body);
  assert.deepEqual(r.json(), { error: "BIG_ROOM_MODEL_INVALID" });
  assert.deepEqual(appels, []);
  assert.match(journal.texte(), /BIG_ROOM_MODEL_INVALID[^\n]*syncs|syncs[^\n]*BIG_ROOM_MODEL_INVALID/);
  await app.close();
});
