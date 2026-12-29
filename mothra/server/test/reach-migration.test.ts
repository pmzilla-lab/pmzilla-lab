// Task 4.1, requirement "Declarations are insert-only and carry no identity" (design D2): the text of the migration of `mothra.reach_declarations`, read as a file (level U, no
// database), found by its content (the number is left free, other changes may take the next one). Red by construction: no migration creates the table yet. The real rights are
// checked by db/reach-declarations.test.ts through the dbtest. Also the rights matrix: the entry of the new table is in the matrix file.
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

const DOSSIER = new URL("../../../db/migrations/", import.meta.url).pathname;
const fichiers = () => readdirSync(DOSSIER).filter((f) => f.endsWith(".sql") && /mothra\.reach_declarations/.test(readFileSync(DOSSIER + f, "utf8")));
const texte = () => readFileSync(DOSSIER + fichiers()[0], "utf8").replace(/--.*$/gm, "");

test("one migration creates mothra.reach_declarations, once, and names the reach in its file name", () => {
  assert.equal(fichiers().length, 1, "exactly one migration creates the table");
  assert.match(fichiers()[0]!, /reach/);
  assert.match(texte(), /CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?mothra\.reach_declarations\b/i);
});

test("the table holds the release identifier, the three counts and the date, and nothing else", () => {
  const corps = /CREATE\s+TABLE[^(]*\(([\s\S]*?)\n\);/i.exec(texte())?.[1] ?? "";
  assert.ok(corps.length > 0, "the columns are read");
  const colonnes = corps.split("\n").map((l) => l.trim().split(/\s+/)[0] ?? "").filter((n) => n !== "" && !/^(?:PRIMARY|CONSTRAINT|CHECK|FOREIGN|UNIQUE|\)|,)/i.test(n));
  assert.equal(colonnes.length, 5, "five columns: " + colonnes.join(", "));
  for (const attendu of [/release/i, /solution/i, /need/i, /outcome/i, /(?:declared|created|recorded)_?at|date/i]) assert.ok(colonnes.some((c) => attendu.test(c)), String(attendu));
  for (const c of colonnes) assert.doesNotMatch(c, /team|equipe|account|user|author|created_by|recorded_by|epic|key|jira|name|title/i, "column " + c);
});

test("the counts are whole and not negative (a CHECK in the database), the declaration holds at least one epic", () => {
  assert.match(texte(), /CHECK\s*\([^)]*>=\s*0/i);
  assert.match(texte(), /CHECK[^;]*(?:\+|>\s*0|>=\s*1)/i, "a total of 0 is refused by the database too");
});

test("the storage role gets SELECT and INSERT and nothing else, no other role gets anything", () => {
  const octrois = [...texte().matchAll(/GRANT\s+([\s\S]*?)\s+ON\s+([\s\S]*?)\s+TO\s+([\w, ]+?);/gi)];
  assert.ok(octrois.length >= 1, "a GRANT is expected");
  for (const [, droits, , role] of octrois) {
    assert.match(role!, /^pmzilla_mothra$/);
    assert.match(droits!.replace(/\s+/g, " ").trim(), /^SELECT, ?INSERT$/i);
  }
  assert.doesNotMatch(texte(), /\b(?:UPDATE|DELETE|TRUNCATE)\b[^;]*\bTO\b/i);
  assert.doesNotMatch(texte(), /PASSWORD|CREATE\s+ROLE|\bLOGIN\b|\bflow\./i);
});

test("the rights matrix lists the table with SELECT and INSERT for the storage role only", () => {
  const chemin = new URL("../../../tests/db/matrice_droits.json", import.meta.url).pathname;
  assert.ok(existsSync(chemin), "tests/db/matrice_droits.json is absent");
  const brut = readFileSync(chemin, "utf8");
  assert.match(brut, /reach_declarations/, "the new table is not in the matrix");
  assert.doesNotMatch(brut, /"(?:matrice|rights)_?[^"]*reach_declarations[^}]*"(?:UPDATE|DELETE)"/);
});
