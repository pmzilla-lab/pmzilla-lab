// Gap (c) found by Ada's review of mothra-bigroom-event-plan: design BR9, "the start of the server logs the code and the calendar's position in the
// configuration, never a date list", and requirement "Holidays come from data files of the deployment configuration" (the file absent or unreadable, the
// calendar undeclared). The reader returns the fault `HOLIDAY_CALENDAR_MISSING` with its position; the start logs it only when a path is named (a null path,
// the file the configuration does not name, is silent) and never for the calendar the model names but the file does not declare.
// Assumptions of the tester, to confirm and never to weaken: the position is "(file)" for an absent, unreadable or unnamed file and the opaque code of the
// calendar for an undeclared one; the code and the position are fields of one log line; no date of the file is ever in the log (the SHALL NOT of the requirement).
import assert from "node:assert/strict";
import { test } from "node:test";

import { modeleUnNiveau } from "./modele-synthetique.ts";
import { cheminAbsent, depotQuiSert, ecrire, monter } from "./big-room-aide-propositions.ts";

const LIGNE = (texte: string, code: string): string | undefined => texte.split("\n").find((l) => l.includes(code));

test("Holiday file named but absent: the start logs HOLIDAY_CALENDAR_MISSING and the position (file), no date", async () => {
  const { depot } = depotQuiSert([]);
  const { app, journal } = await monter(depot, ecrire(modeleUnNiveau()), cheminAbsent());
  const ligne = LIGNE(journal.texte(), "HOLIDAY_CALENDAR_MISSING");
  assert.ok(ligne !== undefined, "no log line holds the code");
  assert.match(ligne!, /"position":"\(file\)"/);
  assert.doesNotMatch(journal.texte(), /\d{4}-\d{2}-\d{2}\b.*HOLIDAY|HOLIDAY.*"20\d{2}-\d{2}-\d{2}"/);
  await app.close();
});

test("Holiday file unreadable (not JSON): the start logs the code and the position (file), never a value of the file", async () => {
  const { depot } = depotQuiSert([]);
  const { app, journal } = await monter(depot, ecrire('{ "calendars": { "cal-a": ["2027-12-25"'), ecrire('{ "calendars": { "cal-a": ["2027-12-25"'));
  const ligne = LIGNE(journal.texte(), "HOLIDAY_CALENDAR_MISSING");
  assert.ok(ligne !== undefined, "no log line holds the code");
  assert.match(ligne!, /"position":"\(file\)"/);
  assert.ok(!journal.texte().includes("2027-12-25"), "a holiday date is in the log");
  await app.close();
});

test("Holiday file not named by the deployment configuration (null): the start logs the code and the position (file) all the same", async () => {
  const { depot } = depotQuiSert([]);
  const { app, journal } = await monter(depot, ecrire(modeleUnNiveau()), null);
  const ligne = LIGNE(journal.texte(), "HOLIDAY_CALENDAR_MISSING");
  assert.ok(ligne !== undefined, "no log line holds the code: an absent file is silent");
  assert.match(ligne!, /"position":"\(file\)"/);
  await app.close();
});

test("Calendar of the model undeclared by the file: the start logs the code and the opaque code of the calendar as position, no date", async () => {
  const { depot } = depotQuiSert([]);
  const { app, journal } = await monter(depot, ecrire(modeleUnNiveau()), ecrire({ calendars: { "cal-b": ["2027-12-25"] } }));
  const ligne = LIGNE(journal.texte(), "HOLIDAY_CALENDAR_MISSING");
  assert.ok(ligne !== undefined, "no log line holds the code: the calendar cal-a of the model is not declared");
  assert.match(ligne!, /"position":"cal-a"/);
  assert.ok(!journal.texte().includes("2027-12-25"), "a holiday date is in the log");
  await app.close();
});

test("control: a file that declares the calendar of the model logs no HOLIDAY_CALENDAR_MISSING", async () => {
  const { depot } = depotQuiSert([]);
  const { app, journal } = await monter(depot, ecrire(modeleUnNiveau()), ecrire({ calendars: { "cal-a": ["2027-12-25"] } }));
  assert.ok(!journal.texte().includes("HOLIDAY_CALENDAR_MISSING"));
  await app.close();
});
