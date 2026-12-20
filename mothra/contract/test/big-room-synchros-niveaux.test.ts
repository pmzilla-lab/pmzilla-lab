// Requirement "With three levels, a group sync is placed for each grouping level" and the amended "Sync dates follow the holidays and leave periods with a
// reason" (scenarios "Three levels" and "Group sync of level 3 with two levels"; design BR28, BR33), added by Ada's amendment of 2026-12-15: written first by the tester
// agent, without reading the code. Level U, invented dates. Red by construction.
// Assumptions of the tester not settled by the spec, to confirm and never to weaken: the group sync of level 3 is the key `syncs.groupLevel3` of the model (same
// fields as `syncs.group`, which stays the group sync of level 2); each group occurrence of `placerSynchros` carries `level` (2 or 3), the Program Sync none
// (absent or null); `placerSynchros` receives `syncs` with the three keys; the invalid positions are `syncs.groupLevel3` (fewer than three levels, or an order
// of the nominal days that breaks level 2 before level 3 before the Program Sync).
import assert from "node:assert/strict";
import { test } from "node:test";

import { composerCalendrierAnnuel, placerSynchros, validerModele } from "../src/big-room/pur.ts";
import { avec, cataloguesSynthetiques, modeleDeuxNiveaux } from "./modele-synthetique.ts";

type Occ = { type: string; iteration: number; date: string; status: string; code?: string; level?: number | null };
const cat = cataloguesSynthetiques();
const verdict = (m: unknown) => validerModele(m, cat) as { ok: boolean; code?: string; positions?: string[] };
const jour = (weekday: string, active = true) => ({ active, weekday, weekOfIteration: 2, durationMinutes: 30, firstDurationMinutes: 45 });

// Three levels, two groups of level 3, group sync of level 2 on the Monday of the second week, of level 3 on the Tuesday, Program Sync on the Wednesday.
const troisNiveaux = () => avec(modeleDeuxNiveaux(), (m) => {
  m.levels = 3;
  m.groups = { level3: 2 };
  m.syncs.group = jour("monday");
  m.syncs.groupLevel3 = jour("tuesday");
  m.syncs.program = jour("wednesday");
});
const ITERATIONS = [{ debut: "2027-01-04", fin: "2027-01-15" }, { debut: "2027-01-18", fin: "2027-01-29" }];
const placer = (levels: number, syncs: Record<string, unknown>, feries: string[] = []): Occ[] =>
  placerSynchros({ levels, iterations: ITERATIONS, syncs, feries, conges: [] } as never) as Occ[];
const syncsDe = (m: Record<string, any>) => m.syncs as Record<string, unknown>;

test("Three levels: the three-level model is valid", () => {
  assert.equal(verdict(troisNiveaux()).ok, true, JSON.stringify(verdict(troisNiveaux())));
});

test("Three levels: each iteration holds, in date order, one group sync of level 2, one group sync of level 3 and one Program Sync, each group occurrence carrying its level", () => {
  const occ = placer(3, syncsDe(troisNiveaux())).sort((a, b) => (a.date < b.date ? -1 : 1));
  const premiere = occ.filter((o) => o.iteration === 1);
  assert.deepEqual(premiere.map((o) => [o.type, o.level ?? null, o.date]), [["group", 2, "2027-01-11"], ["group", 3, "2027-01-12"], ["program", null, "2027-01-13"]]);
  const seconde = occ.filter((o) => o.iteration === 2);
  assert.deepEqual(seconde.map((o) => [o.type, o.level ?? null, o.date]), [["group", 2, "2027-01-25"], ["group", 3, "2027-01-26"], ["program", null, "2027-01-27"]]);
  assert.ok(occ.every((o) => o.status === "planned" && o.code === undefined));
});

test("Two levels: the group sync carries level 2 and none of level 3 is placed", () => {
  const m = modeleDeuxNiveaux() as Record<string, any>;
  const occ = placer(2, syncsDe(m));
  assert.deepEqual([...new Set(occ.filter((o) => o.type === "group").map((o) => o.level))], [2]);
  assert.ok(occ.filter((o) => o.type === "program").every((o) => o.level === undefined || o.level === null));
});

test("a level-3 group sync on a holiday moves with its reason code and keeps its level", () => {
  const occ = placer(3, syncsDe(troisNiveaux()), ["2027-01-12"]);
  const g3 = occ.find((o) => o.type === "group" && o.level === 3 && o.iteration === 1)!;
  assert.equal(g3.status, "moved");
  assert.equal(g3.code, "sync_moved_holiday");
});

test("the annual calendar passes the level of each group sync through", () => {
  const m = troisNiveaux();
  const { cycles } = composerCalendrierAnnuel({ modele: m, releases: [{ id: "r1", debut: "2027-01-04", fin: "2027-01-15", iterations: [ITERATIONS[0]!], dateEvenement: null }], feries: [] }) as unknown as { cycles: Array<{ synchros: Occ[] }> };
  assert.deepEqual(cycles[0]!.synchros.map((o) => o.level ?? null).sort(), [2, 3, null].sort());
});

// Scenario "Group sync of level 3 with two levels".
test("Group sync of level 3 with two levels: the model is invalid with BIG_ROOM_MODEL_INVALID and a position, never a value", () => {
  assert.equal(verdict(troisNiveaux()).ok, true, "guard: the same sync is valid with three levels, so the refusal below is the level count");
  const m = avec(modeleDeuxNiveaux(), (x) => { x.syncs.groupLevel3 = jour("tuesday"); });
  const v = verdict(m);
  assert.equal(v.ok, false);
  assert.equal(v.code, "BIG_ROOM_MODEL_INVALID");
  assert.ok(v.positions!.some((p) => p.startsWith("syncs")), JSON.stringify(v.positions));
  assert.equal(verdict(avec(m, (x) => { x.syncs.groupLevel3.active = false; })).ok, false, "configured is enough: an inactive level-3 group sync with two levels is refused too");
});

test("the order of the nominal days: level 3 before level 2, level 3 after the Program Sync, or the same day, make the model invalid", () => {
  const cas: Array<[string, (x: Record<string, any>) => void]> = [
    ["level 3 before level 2", (x) => { x.syncs.group = jour("tuesday"); x.syncs.groupLevel3 = jour("monday"); }],
    ["level 3 after the Program Sync", (x) => { x.syncs.groupLevel3 = jour("thursday"); }],
    ["level 2 and level 3 the same day", (x) => { x.syncs.groupLevel3 = jour("monday"); }],
  ];
  assert.equal(verdict(troisNiveaux()).ok, true, "guard: the base model is valid, so each refusal below is the order");
  for (const [nom, poser] of cas) {
    const v = verdict(avec(troisNiveaux(), poser));
    assert.equal(v.ok, false, nom);
    assert.equal(v.code, "BIG_ROOM_MODEL_INVALID", nom);
    assert.ok(v.positions!.some((p) => p.startsWith("syncs")), nom);
  }
});

test("the order is read on the weeks of the iteration too: level 3 on an earlier week than level 2 is invalid", () => {
  assert.equal(verdict(troisNiveaux()).ok, true, "guard: the base model is valid");
  const v = verdict(avec(troisNiveaux(), (x) => { x.syncs.group.weekOfIteration = 3; }));
  assert.equal(v.ok, false);
});
