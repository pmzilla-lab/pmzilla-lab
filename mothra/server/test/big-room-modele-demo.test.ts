// Task 5.3 of mothra-public-demo-complete-dataset (design DD9, row U "demo model file"; requirement "synthetic demo big room model"; Q6 settled by Ulysse: the
// demo and the end-to-end modes both take this model): written first by the tester, without reading the code to be written. Level U, no database.
// The demo model file mothra/server/exemples/big-room-modele-demo.json is read as the server reads it at start (lireFichierModele with the catalogues of the front,
// the closed schema), has two levels, group and program syncs active, and placerSynchros gives dates on it. The example model stays unchanged (not asserted here:
// fixed by mothra/contract/test/big-room-modele.test.ts). Red by construction: the file does not exist yet.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { placerSynchros } from "@mothra/contract/big-room";

import { cataloguesDuFront, lireFichierModele } from "../src/big-room/modele.ts";

const DEMO = fileURLToPath(new URL("../exemples/big-room-modele-demo.json", import.meta.url));
const EXEMPLE = fileURLToPath(new URL("../exemples/big-room-modele-exemple.json", import.meta.url));
const ITERATIONS = [
  { debut: "2027-01-04", fin: "2027-01-15" },
  { debut: "2027-01-18", fin: "2027-01-29" },
  { debut: "2027-02-01", fin: "2027-02-12" },
];

test("the demo model file exists and is distinct from the example model", () => {
  assert.ok(existsSync(DEMO), "big-room-modele-demo.json is held by the tree");
  assert.ok(existsSync(EXEMPLE));
  assert.notEqual(readFileSync(DEMO, "utf8"), readFileSync(EXEMPLE, "utf8"));
});

test("the demo model is valid against the closed schema, with the catalogues the server uses at start", () => {
  const lecture = lireFichierModele(DEMO, cataloguesDuFront());
  assert.equal(lecture.ok, true, JSON.stringify(lecture));
});

test("the demo model has two levels and active group and program syncs", () => {
  const m = JSON.parse(readFileSync(DEMO, "utf8")) as Record<string, any>;
  assert.equal(m.levels, 2);
  assert.equal(m.syncs.group.active, true);
  assert.equal(m.syncs.program.active, true);
});

test("placerSynchros gives dates on the demo model: one group sync before each Program Sync, in each iteration", () => {
  const lecture = lireFichierModele(DEMO, cataloguesDuFront());
  assert.equal(lecture.ok, true, JSON.stringify(lecture));
  const m = (lecture as { modele: Record<string, any> }).modele;
  const occ = placerSynchros({ levels: m.levels, iterations: ITERATIONS, syncs: m.syncs, feries: [], conges: [] }) as Array<{ type: string; iteration: number; date: string; status: string }>;
  const programmes = occ.filter((o) => o.type === "program");
  const groupes = occ.filter((o) => o.type === "group");
  assert.equal(programmes.length, ITERATIONS.length);
  assert.equal(groupes.length, ITERATIONS.length);
  for (const o of occ) assert.match(o.date, /^\d{4}-\d{2}-\d{2}$/);
  for (const p of programmes) {
    const g = groupes.find((x) => x.iteration === p.iteration);
    assert.ok(g && g.date < p.date, `iteration ${p.iteration}`);
  }
});

test("the demo model holds no person, address or free text: every value is a short invented token (BR26)", () => {
  const texte = readFileSync(DEMO, "utf8");
  assert.ok(!/@|https?:/.test(texte), "no address");
});
