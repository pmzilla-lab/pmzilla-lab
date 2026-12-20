// Task 4.1 of mothra-bigroom-event-plan (task 4.4; BR21, BR25, BR27): the text of the migration of the slice, read as a file (level U, no database): the migration
// is expected under the number 0053 (0052 is carried by need 1b, not yet on main, so the number is left free: Ulysse's brief of 15/12), creates only `mothra`
// tables, grants SELECT and INSERT to the storage role and nothing else, holds no UPDATE, DELETE or TRUNCATE right and no person, address or key column.
// The real rights and constraints are checked by db/big-room-evenement.test.ts through the dbtest. Red by construction: the file does not exist yet.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

const DOSSIER = new URL("../../../db/migrations/", import.meta.url).pathname;
const fichiers = () => readdirSync(DOSSIER).filter((f) => f.startsWith("0053_"));
const texte = () => readFileSync(DOSSIER + fichiers()[0], "utf8");

test("migration 0053 exists, once, and is named for the big room event plan", () => {
  assert.equal(fichiers().length, 1, "exactly one migration numbered 0053");
  assert.match(fichiers()[0]!, /big_room/, "named for the big room planning");
  assert.match(fichiers()[0]!, /\.sql$/);
});

test("migration 0053 creates mothra tables only and touches no other schema", () => {
  const t = texte();
  const creations = [...t.matchAll(/CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.]+)/gi)].map((m) => m[1]!);
  assert.ok(creations.length >= 2, "two tables at least: the dated event dates and the model copied into a release");
  for (const nom of creations) assert.match(nom, /^mothra\./, `table outside the mothra schema: ${nom}`);
  assert.ok(creations.some((n) => /event/.test(n)), "a table of the event dates");
  assert.ok(creations.some((n) => /model/.test(n)), "a table of the copied model");
  assert.doesNotMatch(t, /\b(?:ALTER|DROP)\s+TABLE\b/i, "no change of an existing table");
  assert.doesNotMatch(t, /\bflow\./, "no read or write of the flow schema (the slice reads no flow data)");
});

test("migration 0053 grants the storage role SELECT and INSERT only, to no other role", () => {
  const t = texte();
  const octrois = [...t.matchAll(/GRANT\s+([\s\S]*?)\s+ON\s+([\s\S]*?)\s+TO\s+([\w, ]+?);/gi)];
  assert.ok(octrois.length >= 1, "a GRANT is expected");
  for (const [, droits, , role] of octrois) {
    assert.match(role!, /^pmzilla_mothra$/, `granted to ${role}`);
    assert.match(droits!.replace(/\s+/g, " ").trim(), /^SELECT, ?INSERT$/i, `rights granted: ${droits}`);
  }
  assert.doesNotMatch(t, /\b(?:UPDATE|DELETE|TRUNCATE)\b[^;]*\bTO\b/i);
});

test("migration 0053 holds no key, person, address or title column and no password", () => {
  const t = texte().replace(/--.*$/gm, "");
  const corps = [...t.matchAll(/CREATE\s+TABLE[^(]*\(([\s\S]*?)\n\);/gi)].map((m) => m[1]!).join("\n");
  assert.ok(corps.length > 0, "the columns are read");
  for (const ligne of corps.split("\n")) {
    const nom = ligne.trim().split(/\s+/)[0] ?? "";
    assert.doesNotMatch(nom, /^(?:.*(?:key|jira|epic|title|titre|ticket|team|equipe|name|nom|mail|address|adresse|person|phone|user|account|login|author)|password)/i, `column ${nom}`);
  }
  assert.doesNotMatch(t, /PASSWORD|CREATE\s+ROLE|\bLOGIN\b/i);
});

test("migration 0053 records the writer by the account role only, as the earlier tables of the module do", () => {
  const t = texte();
  assert.match(t, /recorded_by[^\n]*agile_lead|created_by[^\n]*agile_lead/, "the role agile_lead alone, never the account identifier (R-20261116-52)");
});
