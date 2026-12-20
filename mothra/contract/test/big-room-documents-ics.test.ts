// Task 5.1 of mothra-bigroom-event-documents (task 5.3; requirement "Invitations are calendar files that hold no address or person and are never sent"; BR31): written first by the tester agent, without reading the code. Level U, invented values only (design
// BR35). Red by construction. Assumptions of the tester not settled by the spec, to confirm and never to weaken: the pure functions are exported by
// `contract/src/big-room/pur.ts` (package export `@mothra/contract/big-room`); every input shape is pinned in `big-room-documents-aide.ts`, the one place to
// correct if the closed schema of task 5.4 names a key otherwise.
import assert from "node:assert/strict";
import { test } from "node:test";

import { SENTINELLE, catalogue, donnees, fonction } from "./big-room-documents-aide.ts";

const ics = (d = donnees(), langue: "en" | "fr" = "en", quoi?: string): string => fonction("composerIcs")(d, catalogue(langue), quoi) as string;
const lignes = (t: string) => t.split(/\r?\n/);
const evenements = (t: string) => t.split("BEGIN:VEVENT").slice(1).map((b) => b.split("END:VEVENT")[0]!);
const prop = (bloc: string, nom: string) => lignes(bloc).find((l) => l.startsWith(nom + ":") || l.startsWith(nom + ";"));

test("Sentinel content: METHOD:PUBLISH, one neutral ORGANIZER, no ATTENDEE, no @, no key-shaped string, no URL, no sentinel name, roles only in the description", () => {
  const t = ics();
  assert.match(t, /^BEGIN:VCALENDAR/);
  assert.ok(lignes(t).includes("METHOD:PUBLISH"));
  assert.ok(!/ATTENDEE/i.test(t) && !t.includes("@"));
  assert.ok(!t.includes(SENTINELLE) && !/https?:|www\./i.test(t) && !/\b[0-9a-f]{32,}\b/i.test(t) && !/VTIMEZONE/.test(t));
  const organisateurs = lignes(t).filter((l) => l.startsWith("ORGANIZER"));
  assert.equal(evenements(t).length > 0, true);
  for (const e of evenements(t)) assert.equal(lignes(e).filter((l) => l.startsWith("ORGANIZER")).length, 1);
  assert.ok(organisateurs.every((o) => /CN=en\|/.test(o) && /:urn:uuid:11111111-2222-4333-8444-555555555555/.test(o) && !o.includes("mailto")));
  for (const e of evenements(t)) assert.match(prop(e, "DESCRIPTION") ?? "", /en\|/);
});

test("one event per day of the event and per readiness review, times in UTC, no recurrence rule", () => {
  const t = ics();
  const kinds = evenements(t);
  assert.ok(kinds.some((e) => /DTSTART:20270308T090000Z/.test(e)));
  assert.ok(kinds.some((e) => /20270301/.test(e)), "readiness review occurrence");
  assert.ok(!/RRULE/.test(t));
});

test("a time zone other than UTC is converted to UTC in the file", () => {
  const d = donnees({ timeZone: "Europe/Paris" });
  assert.ok(evenements(ics(d)).some((e) => /DTSTART:20270308T080000Z/.test(e)));
});

test("Event date changed: each occurrence keeps its UID and its SEQUENCE is higher", () => {
  const avant = ics(donnees({ sequence: 0 }));
  const apres = ics(donnees({ sequence: 1 }));
  const uids = (t: string) => evenements(t).map((e) => prop(e, "UID")).sort();
  assert.deepEqual(uids(apres), uids(avant));
  assert.equal(new Set(uids(avant)).size, uids(avant).length);
  for (const e of evenements(apres)) assert.equal(prop(e, "SEQUENCE"), "SEQUENCE:1");
  for (const e of evenements(avant)) assert.equal(prop(e, "SEQUENCE"), "SEQUENCE:0");
});

test("a UID is derived from the release identifier, never from a name", () => {
  for (const e of evenements(ics())) assert.match(prop(e, "UID") ?? "", /11111111-2222-4333-8444-555555555555/);
});

test("Annual calendar file: milestones are all-day entries (VALUE=DATE), cancelled and moved syncs keep their reason, no RRULE", () => {
  const d = donnees({ syncs: [{ kind: "program", level: null, date: "2027-03-24", start: "10:00", minutes: 60, code: "sync_moved_holiday" }, { kind: "group", level: 2, date: null, start: null, minutes: 30, code: "sync_cancelled_leave" }] });
  const t = ics(d, "en", "annual-calendar");
  assert.ok(lignes(t).some((l) => /^DTSTART;VALUE=DATE:20270208$/.test(l)));
  assert.match(t, /sync_moved_holiday|en\|[^\r\n]*sync_moved_holiday/);
  assert.ok(!/RRULE|ATTENDEE|@/.test(t));
});

// Review of 253, P1: in real storage the release identifier is an integer; BR31 asks for an urn:uuid: URI derived from it, deterministic, never the raw integer.
test("ORGANIZER with an integer release identifier is a well-formed urn:uuid, stable, and the UIDs are derived from it too", () => {
  const d = donnees({ release: { id: "42" } });
  const t = ics(d);
  const organisateurs = lignes(t).filter((l) => l.startsWith("ORGANIZER"));
  assert.ok(organisateurs.length > 0);
  for (const o of organisateurs) assert.match(o, /:urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/, o);
  assert.equal(ics(d), t, "same release, same file");
  assert.ok(!/\b[0-9a-f]{32,}\b/i.test(t), "no 32-character hexadecimal string");
  const uids = evenements(t).map((e) => prop(e, "UID"));
  assert.equal(new Set(uids).size, uids.length);
  assert.ok(uids.every((u) => !/^UID:42-/.test(u ?? "")), "a UID is not the bare integer");
  const autre = ics(donnees({ release: { id: "43" } }));
  assert.notEqual(lignes(autre).find((l) => l.startsWith("ORGANIZER")), organisateurs[0], "another release, another URN");
});

test("one language per file: with the French catalogue no English text appears", () => {
  const t = ics(donnees(), "fr");
  assert.ok(/fr\|/.test(t) && !/en\|/.test(t));
});
