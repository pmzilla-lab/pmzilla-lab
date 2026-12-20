// Review 251-1a (P6): row U "settings" of the design pyramid (« scale and thresholds read from the settings of the organisation, the neutral defaults while
// none is stored »), which had no unit test: the level B only checked that the columns are not null, so a neutral value changed or two values swapped in the
// creation of a release broke nothing. Written first, without the code: the choice of the four values is a pure function of the contract,
// `reglagesDeRelease(ligne)`, called by `creerRelease` of the storage in place of its four `??`.
// Assumption of the tester, to confirm and never to weaken: the name `reglagesDeRelease`, its argument `{ s, m, l, seuil }` (each a number or null; the whole
// argument undefined when the settings table is empty), its result `{ tailleS, tailleM, tailleL, seuilDeCharge }` (the shape of REGLAGES_NEUTRES).
import assert from "node:assert/strict";
import { test } from "node:test";

import * as pur from "../src/big-room/pur.ts";

const choisir = (ligne: unknown): unknown => {
  const f = (pur as Record<string, unknown>).reglagesDeRelease;
  assert.equal(typeof f, "function", "reglagesDeRelease absent du contrat (sous-chemin ./big-room)");
  return (f as (l: unknown) => unknown)(ligne);
};

test("the neutral values are exactly S 5, M 20, L 45 and the load threshold 80", () => {
  assert.deepEqual({ ...pur.REGLAGES_NEUTRES }, { tailleS: 5, tailleM: 20, tailleL: 45, seuilDeCharge: 80 });
  assert.ok(Object.isFrozen(pur.REGLAGES_NEUTRES));
});

test("no stored settings (no row): the release carries exactly the neutral values", () => {
  assert.deepEqual(choisir(undefined), { tailleS: 5, tailleM: 20, tailleL: 45, seuilDeCharge: 80 });
});

test("a row of nulls: the neutral values", () => {
  assert.deepEqual(choisir({ s: null, m: null, l: null, seuil: null }), { tailleS: 5, tailleM: 20, tailleL: 45, seuilDeCharge: 80 });
});

test("a complete row: the stored values, each in its own place (no two values swapped)", () => {
  assert.deepEqual(choisir({ s: 3, m: 11, l: 29, seuil: 65 }), { tailleS: 3, tailleM: 11, tailleL: 29, seuilDeCharge: 65 });
});

test("a partial row: the stored value where there is one, the neutral value elsewhere, column by column", () => {
  assert.deepEqual(choisir({ s: null, m: 11, l: null, seuil: 65 }), { tailleS: 5, tailleM: 11, tailleL: 45, seuilDeCharge: 65 });
  assert.deepEqual(choisir({ s: 3, m: null, l: 29, seuil: null }), { tailleS: 3, tailleM: 20, tailleL: 29, seuilDeCharge: 80 });
});

test("a stored zero is a value, not an absence", () => {
  assert.deepEqual(choisir({ s: 0, m: 0, l: 0, seuil: 0 }), { tailleS: 0, tailleM: 0, tailleL: 0, seuilDeCharge: 0 });
});
