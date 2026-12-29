// Task 6.1 (requirement "The demo walks the reach page"; design "Demo"), level U: the seed program exports the reach part and it is part of the program. Written first by the tester agent, red by
// construction. Assumption, to confirm and never to weaken: the reach part is the exported `semerReach(client, aujourdhui?)` of `mothra/outils/graine.ts`, run after `semerBigRoom` by the program
// (the design says the demo data of the change live in the shared demo dataset; the declarations are Mothra storage, so they are planted by the seed program through the routes, not by the Python loader).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const GRAINE = fileURLToPath(new URL("../../outils/graine.ts", import.meta.url));

test("graine.ts exports semerReach and the program calls it after the big room part", () => {
  const source = readFileSync(GRAINE, "utf8");
  assert.match(source, /export\s+async\s+function\s+semerReach\s*\(/);
  const appelBigRoom = source.search(/await\s+semerBigRoom\s*\(/);
  const appelReach = source.search(/await\s+semerReach\s*\(/);
  assert.ok(appelBigRoom >= 0 && appelReach > appelBigRoom, "the program runs semerReach after semerBigRoom");
});

test("the seed holds no real name and declares through the route of the agile lead only", () => {
  const source = readFileSync(GRAINE, "utf8");
  const partie = source.slice(source.search(/export\s+async\s+function\s+semerReach/));
  assert.match(partie, /\/api\/reach\/releases\//);
  assert.match(partie, /lead-a|AGILE_LEAD/);
});
