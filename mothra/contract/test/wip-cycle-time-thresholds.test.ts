// Conviction "a high work in progress lengthens the cycle time" (golem#23), slice 0, task 2.3: the five threshold codes, their bounds,
// the ordered pair. The contract holds bounds of validity, never an adopted value (see bornes-seuils.ts). Written before the code.
import assert from "node:assert/strict";
import { test } from "node:test";

import { BORNES_SEUILS, codeDeSeuilConnu, couplesIncoherents, seuilDansLesBornes } from "../src/bornes-seuils.ts";
import { CODES_SEUILS, SHEET_CHARTS } from "../src/listes-fiche.ts";
import { TOUS_LES_CODES_SEUILS } from "../src/corps-fiche.ts";

const CINQ = ["wip_cycle_rank_min", "wip_cycle_rank_null_max", "wip_level_spread_min", "wip_cycle_pairs_min", "wip_start_coverage_min"];
const ecrit = (code: string, value: number) => ({ code, value, setOn: "2026-12-19" });

// Design D5, "Exposure of the codes", task 5.2: the five codes enter the served lists with the kind, and their bounds join BORNES_SEUILS.
// Reverses the slice 0 rows that held the codes and the kind outside until this task (scenario "Kind hidden before its page", its end).
test("from task 5.2 the five codes are in TOUS_LES_CODES_SEUILS, in BORNES_SEUILS and among the served values of CODES_SEUILS", () => {
  assert.deepEqual([...CODES_SEUILS.wipCycle].sort(), [...CINQ].sort());
  const servis = new Set<string>(Object.values(CODES_SEUILS).flat() as string[]);
  for (const code of CINQ) {
    assert.equal(TOUS_LES_CODES_SEUILS.includes(code), true, code);
    assert.equal(servis.has(code), true, code);
    assert.equal(Object.hasOwn(BORNES_SEUILS, code), true, code);
    assert.equal(codeDeSeuilConnu(code), true, code);
  }
});

test("les valeurs par défaut de la spec sont dans les bornes ; NaN et l'infini n'y sont jamais", () => {
  const defauts: Array<[string, number]> = [["wip_cycle_rank_min", 0.5], ["wip_cycle_rank_null_max", 0.1], ["wip_level_spread_min", 20], ["wip_cycle_pairs_min", 6], ["wip_start_coverage_min", 80]];
  for (const [code, valeur] of defauts) {
    assert.equal(seuilDansLesBornes(code, valeur), true, code);
    assert.equal(seuilDansLesBornes(code, Number.NaN), false, code);
    assert.equal(seuilDansLesBornes(code, Number.POSITIVE_INFINITY), false, code);
  }
});

test("hors bornes : un rho au-delà de 1, un nombre de paires nul ou fractionnaire, une part au-delà de 100", () => {
  assert.equal(seuilDansLesBornes("wip_cycle_rank_min", 1.5), false);
  assert.equal(seuilDansLesBornes("wip_cycle_rank_null_max", 1.5), false);
  assert.equal(seuilDansLesBornes("wip_cycle_pairs_min", 0), false);
  assert.equal(seuilDansLesBornes("wip_cycle_pairs_min", 7.5), false);
  assert.equal(seuilDansLesBornes("wip_level_spread_min", 101), false);
  assert.equal(seuilDansLesBornes("wip_start_coverage_min", 101), false);
  assert.equal(seuilDansLesBornes("wip_start_coverage_min", -1), false);
});

test("couple ordonné strictement : null_max 0,5 avec min 0,5 et 0,6 avec 0,5 sont refusés, les deux codes nommés ; 0,1 avec 0,5 passe", () => {
  assert.deepEqual(couplesIncoherents([ecrit("wip_cycle_rank_null_max", 0.5), ecrit("wip_cycle_rank_min", 0.5)]), ["wip_cycle_rank_null_max", "wip_cycle_rank_min"]);
  assert.deepEqual(couplesIncoherents([ecrit("wip_cycle_rank_null_max", 0.6), ecrit("wip_cycle_rank_min", 0.5)]), ["wip_cycle_rank_null_max", "wip_cycle_rank_min"]);
  assert.deepEqual(couplesIncoherents([ecrit("wip_cycle_rank_null_max", 0.1), ecrit("wip_cycle_rank_min", 0.5)]), []);
});

// Argus review c910d6b6d, F1 / R-20261219-20 A-1: the guarantee "under 6 visible pairs, never contradicted" is held by the contract, not by a recorded threshold.
test("wip_cycle_pairs_min : 5 est refusé, 6 est accepté (borne minimale 6, A-1)", () => {
  assert.equal(seuilDansLesBornes("wip_cycle_pairs_min", 1), false);
  assert.equal(seuilDansLesBornes("wip_cycle_pairs_min", 5), false);
  assert.equal(seuilDansLesBornes("wip_cycle_pairs_min", 6), true);
  assert.equal(seuilDansLesBornes("wip_cycle_pairs_min", 120), true);
});

test("la dernière valeur compte pour le couple : une ancienne valeur fautive corrigée ne bloque plus", () => {
  const h = [{ code: "wip_cycle_rank_null_max", value: 0.5, setOn: "2026-12-19" }, { code: "wip_cycle_rank_min", value: 0.5, setOn: "2026-12-19" }, { code: "wip_cycle_rank_null_max", value: 0.1, setOn: "2026-12-20" }];
  assert.deepEqual(couplesIncoherents(h), []);
});

test("from task 5.2 the kind wip_cycle_time is in the closed list of sheet kinds (design D10)", () => {
  assert.equal((SHEET_CHARTS as readonly string[]).includes("wip_cycle_time"), true);
});
