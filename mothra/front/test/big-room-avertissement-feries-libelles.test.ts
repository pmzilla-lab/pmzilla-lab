// Requirements "The event plan warns when the organiser's holiday calendar is missing" and "With three levels, a group sync is placed for each grouping level" (design
// BR26, BR33, "Labels of the catalogues": the warning `bigRoom.warning.holiday_calendar_missing` and the label naming the level of a group sync are new keys of
// both catalogues under the key parity), added by Ada's amendment of 2026-12-15: written first by the tester agent, without reading the code. Level U on the catalogues
// and on the map of the warnings of the page. Red by construction.
// Assumptions of the tester, to confirm and never to weaken: the warning code maps to its catalogue key in `CLES_AVERTISSEMENT`; the label of the level of a group sync
// is the key `bigRoom.sync.level` (text with a {level} placeholder); both texts are non-empty in English and French and differ between the languages.
import assert from "node:assert/strict";
import { test } from "node:test";

import { CLES_AVERTISSEMENT } from "../src/i18n/bigRoom.ts";
import { catalogues } from "../src/i18n/langue.ts";

const en = catalogues.en as Record<string, string>;
const fr = catalogues.fr as Record<string, string>;

test("the warning holiday_calendar_missing is shown through its catalogue key, in both languages, with different texts", () => {
  assert.equal(CLES_AVERTISSEMENT.holiday_calendar_missing, "bigRoom.warning.holiday_calendar_missing");
  for (const catalogue of [en, fr]) assert.ok(typeof catalogue["bigRoom.warning.holiday_calendar_missing"] === "string" && catalogue["bigRoom.warning.holiday_calendar_missing"]!.length > 0);
  assert.notEqual(en["bigRoom.warning.holiday_calendar_missing"], fr["bigRoom.warning.holiday_calendar_missing"]);
});

test("the label of the level of a group sync exists in both languages, carries the level, and differs between the languages", () => {
  for (const catalogue of [en, fr]) assert.match(catalogue["bigRoom.sync.level"] ?? "", /\{level\}/);
  assert.notEqual(en["bigRoom.sync.level"], fr["bigRoom.sync.level"]);
});

test("the two existing warnings stay in the map", () => {
  assert.equal(CLES_AVERTISSEMENT.event_on_holiday, "bigRoom.warning.event_on_holiday");
  assert.equal(CLES_AVERTISSEMENT.event_in_leave_period, "bigRoom.warning.event_in_leave_period");
});
