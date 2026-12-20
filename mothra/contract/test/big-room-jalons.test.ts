// Task 4.1 of mothra-bigroom-event-plan (task 4.5; requirement "Milestones are placed in calendar days before the event, anchored, and moved earlier out of
// leave periods and non-working days"; BR29): written first by the tester agent, without reading the code. Level U, invented dates. Red by construction.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: `placerJalons({ debutEvenement, jalons, feries, conges })`, exported by
// `contract/src/big-room/pur.ts`, with `jalons` = [{ label, offsetDays, anchor }] (anchor: null or a lower-case English weekday), `feries` = ISO dates of the
// organiser's calendar, `conges` = [{ from, to }]; it returns, in the order of `jalons`, [{ label, date, code? }] with `date` an ISO date, or null together with
// the code `milestone_unplaceable` (never a guess). Non-working days are Saturday, Sunday and the holidays.
import assert from "node:assert/strict";
import { test } from "node:test";

import { placerJalons } from "../src/big-room/pur.ts";

type Jalon = { label: string; offsetDays: number; anchor: string | null };
type Place = { label: string; date: string | null; code?: string };
const placer = (debutEvenement: string, jalons: Jalon[], feries: string[] = [], conges: Array<{ from: string; to: string }> = []): Place[] =>
  placerJalons({ debutEvenement, jalons, feries, conges }) as Place[];
const JOUR = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];
const jourDe = (iso: string): string => JOUR[new Date(`${iso}T00:00:00Z`).getUTCDay()]!;
const decaler = (iso: string, jours: number): string => new Date(Date.parse(`${iso}T00:00:00Z`) + jours * 86400000).toISOString().slice(0, 10);

// Scenario "Anchor": offset 16 days, Tuesday anchor, event on a Monday, the date falls on a Saturday.
test("Anchor: D-16 falls on a Saturday and is placed on the Tuesday before", () => {
  const [j] = placer("2027-03-08", [{ label: "announcement", offsetDays: 16, anchor: "tuesday" }]);
  assert.equal(decaler("2027-03-08", -16), "2027-02-20");
  assert.equal(jourDe("2027-02-20"), "saturday");
  assert.deepEqual(j, { label: "announcement", date: "2027-02-16" });
  assert.equal(jourDe(j!.date!), "tuesday");
});

test("without an anchor the date is D minus the offset in calendar days when it is a working day outside any leave period", () => {
  const r = placer("2027-03-08", [{ label: "a", offsetDays: 28, anchor: null }, { label: "b", offsetDays: 21, anchor: null }, { label: "c", offsetDays: 7, anchor: null }]);
  assert.deepEqual(r.map((x) => x.date), ["2027-02-08", "2027-02-15", "2027-03-01"]);
  assert.ok(r.every((x) => x.code === undefined));
});

test("an anchor on the same weekday as the computed date keeps the date (the same day, not the week before)", () => {
  const [j] = placer("2027-03-08", [{ label: "a", offsetDays: 28, anchor: "monday" }]);
  assert.equal(j!.date, "2027-02-08");
});

test("without an anchor a Saturday or a Sunday is moved to the previous working day", () => {
  assert.equal(placer("2027-03-08", [{ label: "a", offsetDays: 16, anchor: null }])[0]!.date, "2027-02-19", "Saturday to Friday");
  assert.equal(placer("2027-03-08", [{ label: "a", offsetDays: 15, anchor: null }])[0]!.date, "2027-02-19", "Sunday to Friday");
});

// Scenario "Leave period".
test("Leave period: a milestone inside a leave period is placed before the period, on a working day", () => {
  const conges = [{ from: "2027-02-01", to: "2027-02-12" }];
  const [j] = placer("2027-03-08", [{ label: "a", offsetDays: 28, anchor: null }], [], conges);
  assert.equal(j!.date, "2027-01-29", "D-28 is 8 February, inside the period: the day before is a Sunday, so the previous working day, Friday 29 January");
});

test("Leave period with an anchor: placed before the period on its anchor weekday", () => {
  const conges = [{ from: "2027-02-01", to: "2027-02-12" }];
  const [j] = placer("2027-03-08", [{ label: "a", offsetDays: 28, anchor: "tuesday" }], [], conges);
  assert.equal(j!.date, "2027-01-26");
  assert.equal(jourDe(j!.date!), "tuesday");
});

// Scenario "Holiday".
test("Holiday: a milestone on a holiday of the organiser's calendar is placed on the previous working day", () => {
  assert.equal(placer("2027-03-08", [{ label: "a", offsetDays: 21, anchor: null }], ["2027-02-15"])[0]!.date, "2027-02-12", "holiday on a Monday: the Friday before");
  assert.equal(placer("2027-03-08", [{ label: "a", offsetDays: 20, anchor: null }], ["2027-02-16"])[0]!.date, "2027-02-15");
  assert.equal(placer("2027-03-08", [{ label: "a", offsetDays: 20, anchor: null }], ["2027-02-16", "2027-02-15"])[0]!.date, "2027-02-12", "two holidays in a row");
});

test("the placement is repeated until the date no longer moves: a leave period that ends the day before a holiday weekend", () => {
  // D-28 = 8 Feb inside leave 8-12 Feb; day before = Sunday 7 Feb; Friday 5 Feb is a holiday; so Thursday 4 Feb.
  const r = placer("2027-03-08", [{ label: "a", offsetDays: 28, anchor: null }], ["2027-02-05"], [{ from: "2027-02-08", to: "2027-02-12" }]);
  assert.equal(r[0]!.date, "2027-02-04");
});

// "SHALL never move a milestone later": a property over many offsets, anchors and calendars.
test("a milestone is never placed after D minus its offset, always on a working day outside a leave period, on its anchor weekday when it has one", () => {
  const feries = ["2027-02-15", "2027-02-16", "2027-01-01", "2027-02-02"];
  const conges = [{ from: "2027-01-18", to: "2027-01-29" }, { from: "2027-02-09", to: "2027-02-10" }];
  for (const anchor of [null, "monday", "tuesday", "thursday", "friday"]) {
    for (let offset = 1; offset <= 70; offset += 1) {
      const [j] = placer("2027-03-08", [{ label: "m", offsetDays: offset, anchor }], feries, conges);
      assert.equal(j!.code, undefined, `offset ${offset}, anchor ${anchor}`);
      const date = j!.date!;
      const nominale = decaler("2027-03-08", -offset);
      assert.ok(date <= nominale, `never later: ${date} after ${nominale}`);
      assert.ok(!["saturday", "sunday"].includes(jourDe(date)), `a weekend day: ${date}`);
      assert.ok(!feries.includes(date), `a holiday: ${date}`);
      assert.ok(!conges.some((c) => c.from <= date && date <= c.to), `in a leave period: ${date}`);
      if (anchor !== null) assert.equal(jourDe(date), anchor, `anchor ${anchor}, offset ${offset}`);
    }
  }
});

test("milestone_unplaceable: a milestone pushed more than 365 days before the event has no date and the code, the other milestones are placed", () => {
  const conges = [{ from: "2026-12-01", to: "2028-02-20" }];
  const r = placer("2028-03-06", [{ label: "late", offsetDays: 28, anchor: null }, { label: "ok", offsetDays: 7, anchor: null }], [], conges);
  assert.deepEqual(r[0], { label: "late", date: null, code: "milestone_unplaceable" });
  assert.equal(r[1]!.date, "2028-02-28");
  assert.equal(r[1]!.code, undefined);
});

test("the placement is pure: the input is not modified and the order of the milestones is kept", () => {
  const entree = { debutEvenement: "2027-03-08", jalons: [{ label: "z", offsetDays: 7, anchor: null }, { label: "a", offsetDays: 28, anchor: "tuesday" }], feries: ["2027-02-15"], conges: [] as Array<{ from: string; to: string }> };
  const copie = structuredClone(entree);
  const r = placerJalons(entree) as Place[];
  assert.deepEqual(r.map((x) => x.label), ["z", "a"]);
  assert.deepEqual(entree, copie);
  assert.deepEqual(placerJalons(entree), r);
});
