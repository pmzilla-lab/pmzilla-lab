// Slice 1 of mothra-conviction-wip-age, task 10.2, scenario "Defaults listed, nothing recorded" (row U of "Tests", server side; design D6, H-5, H-11). Written before the
// code: red while the module is absent. No database, no route, no real data. The "Default edited" row is db/conviction-wip-age-seuil.test.ts.
//
// Interface expected (a different shape is a spec question, not a reason to loosen a row): mothra/server/src/fiches/seuils-defaut.ts exports
// `SEUILS_PAR_DEFAUT: ReadonlyArray<{ code: string; value: number }>`, the list the threshold administration offers (H-11), never read by the verdict.
// Not covered here: how the administration shows it (no route field and no threshold form is specified). Replaces: nothing. Removal: permanent while the kind is served.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { SeuilsNonFixes, couplesIncoherents, seuilDansLesBornes } from "@mothra/contract";

import { creerServiceAgeTravail } from "../src/fiches/age-travail.ts";
import { contrat } from "./aide.ts";
import { DepotMemoire } from "./depot-memoire.ts";

// A variable specifier: the type check of the suite does not fail on a module that does not exist yet.
const MODULE = "../src/fiches/seuils-defaut.ts";
const offered = async (): Promise<ReadonlyArray<{ code: string; value: number }>> => ((await import(MODULE)) as { SEUILS_PAR_DEFAUT: ReadonlyArray<{ code: string; value: number }> }).SEUILS_PAR_DEFAUT;

const D6: Array<[string, number]> = [
  ["sample_p85_min_items", 20],
  ["wip_age_month_ends_min", 6],
  ["wip_age_rise_min", 20],
  ["wip_age_trend_rank_min", 0.5],
  ["wip_inflow_ratio_balance_max", 1.1],
  ["wip_inflow_ratio_min", 1.2],
  ["wip_start_coverage_min", 80],
];

test("scenario Defaults listed, nothing recorded: the seven defaults of D6, each once, no other", async () => {
  const list = (await offered()).map((s): [string, number] => [s.code, s.value]).sort((a, b) => a[0].localeCompare(b[0]));
  assert.deepEqual(list, D6);
});

test("scenario Defaults listed, nothing recorded: each offered value can be recorded as it is (bounds and ordered ratio pair)", async () => {
  const list = await offered();
  for (const s of list) assert.ok(seuilDansLesBornes(s.code, s.value), "out of bounds: " + s.code);
  assert.deepEqual(couplesIncoherents(list.map((s) => ({ ...s, setOn: "2026-10-27" }))), []);
});

test("scenario Defaults listed, nothing recorded: the offer records nothing and the sheet still answers 409 THRESHOLDS_NOT_SET", async () => {
  await offered();
  const depot = new DepotMemoire();
  const service = creerServiceAgeTravail({
    acces: { lireVue: async () => [] },
    contrat,
    lireSeuil: async () => null,
    depot,
    identifiantEquipe: (x) => x,
    mode: { jeu: "synthetic" },
  });
  await assert.rejects(service.verifierCreation({ chart: "wip_age", scope: "product" }), SeuilsNonFixes);
  await assert.rejects(service.calculerCorps({ id: "f1", chart: "wip_age", scope: "product", dataDate: "2026-11-05" }), SeuilsNonFixes);
  assert.deepEqual(await depot.seuils(), []);
  // H-11: the list is never read by the verdict; the service reads the history only.
  assert.doesNotMatch(readFileSync(new URL("../src/fiches/age-travail.ts", import.meta.url), "utf8"), /seuils-defaut|SEUILS_PAR_DEFAUT/);
});
