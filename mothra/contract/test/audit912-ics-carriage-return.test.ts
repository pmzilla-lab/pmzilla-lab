// Audit R-912, S8: a carriage return alone in a written label opens no line of the calendar file. Invented values.
import assert from "node:assert/strict";
import { test } from "node:test";

import { catalogue, donnees, fonction } from "./big-room-documents-aide.ts";

test("no carriage return stands without its line feed", () => {
  const labels = { ...catalogue("en"), "bigRoom.doc.purpose.day": "one\rATTENDEE:x" };
  const file = fonction("composerIcs")(donnees(), labels) as string;
  assert.ok(file.includes("ATTENDEE:x"), "the label is in the file: without it this test would prove nothing");
  assert.doesNotMatch(file, /\r(?!\n)/);
});
