// Task 4.12 of mothra-bigroom-event-plan (task 4.13; requirement "Levels of the big room model are capped at three", scenarios "Program Sync on a release covering
// one value stream" and "Program Sync over one group of level 3 is warned"; design BR28, BR33): written first by the tester agent, without reading the code.
// Level U on the catalogues and on the map of the warnings of the page. Red by construction: the key and the mapping do not exist yet.
// Assumptions of the tester, to confirm and never to weaken: the warning code `program_sync_single_group` maps to `bigRoom.warning.program_sync_single_group` in
// `CLES_AVERTISSEMENT`; both texts are non-empty in English and French, differ between the languages, and name no term of a named scaling framework.
import assert from "node:assert/strict";
import { test } from "node:test";

import { CLES_AVERTISSEMENT } from "../src/i18n/bigRoom.ts";
import { catalogues } from "../src/i18n/langue.ts";

const en = catalogues.en as Record<string, string>;
const fr = catalogues.fr as Record<string, string>;
const CLE = "bigRoom.warning.program_sync_single_group";

test("the warning program_sync_single_group is shown through its catalogue key, in both languages, with different texts", () => {
  assert.equal(CLES_AVERTISSEMENT.program_sync_single_group, CLE);
  for (const catalogue of [en, fr]) assert.ok(typeof catalogue[CLE] === "string" && catalogue[CLE]!.trim().length > 0, "the key exists in both catalogues");
  assert.notEqual(en[CLE], fr[CLE]);
});

test("key parity: the new key is in both catalogues or in neither, and its text names no term of a named scaling framework", () => {
  assert.equal(CLE in en, CLE in fr);
  for (const terme of ["SAFe", "PI Planning", "Program Increment", "Release Train", "Scrum of Scrums", "increment"]) {
    assert.doesNotMatch(en[CLE] ?? "", new RegExp(terme, "i"), terme);
    assert.doesNotMatch(fr[CLE] ?? "", new RegExp(terme, "i"), terme);
  }
});

test("the existing warnings stay in the map", () => {
  assert.equal(CLES_AVERTISSEMENT.event_on_holiday, "bigRoom.warning.event_on_holiday");
  assert.equal(CLES_AVERTISSEMENT.event_in_leave_period, "bigRoom.warning.event_in_leave_period");
  assert.equal(CLES_AVERTISSEMENT.holiday_calendar_missing, "bigRoom.warning.holiday_calendar_missing");
});
