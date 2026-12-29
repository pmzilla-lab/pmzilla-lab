// The migration of the lasting team numbers (mothra-bigroom-team-labels, R-1114, design D1), written before the code by the tester agent. Level U: the text of
// the migration alone. Number 0070: 0069 is taken by R-1117.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const PATH = new URL("../../../db/migrations/0070_mothra_team_numbers.sql", import.meta.url);
const code = (): string => readFileSync(PATH, "utf8").split("\n").map((line) => line.split("--")[0]).join("\n").replace(/\s+/g, " ");

test("the table holds an identifier and a number only, the number unique and 1 or more; no row is written", () => {
  const sql = code();
  const body = /CREATE TABLE mothra\.team_numbers \((.*?)\);/.exec(sql)?.[1];
  assert.ok(body !== undefined, "mothra.team_numbers is not created");
  assert.deepEqual([...body.matchAll(/(?:^|,) *([a-z_]+) +(?:text|integer|bigint|timestamptz|date)\b/g)].map((m) => m[1]), ["team_id", "number"]);
  assert.match(body, /team_id text PRIMARY KEY/);
  assert.match(body, /number integer\b[^,]*\bUNIQUE\b|UNIQUE \(number\)/);
  assert.match(body, /CHECK \(number (>= 1|> 0)\)/);
  assert.doesNotMatch(sql, /INSERT INTO/i);
});

test("the storage role gets read and insert only, and no other role anything", () => {
  const grants = [...code().matchAll(/GRANT ([^;]+);/g)].map((m) => m[1]!.trim());
  assert.deepEqual(grants, ["SELECT, INSERT ON mothra.team_numbers TO pmzilla_mothra"]);
});
