// The two rules of total and share, frozen through the package entry that the move of the rules does not change (the guard of the
// automatic pass, task 5.3, R-20261123-20 B4 and R-20261123-30): `totalDePlage` and `partDeDebitEnCorrection` by `src/index.ts`. These rules refuse a total or a share
// when a term is masked (they close the difference attack): this file freezes values, the masked cell of the highest threshold met and of the floor, the
// rounding of the share, the errors and their messages. It freezes an existing behaviour: it is green before and after the move.
// The third rule of total, written for the page of a cycle, left with that page (removal change, task 3.2).
// Replaces: nothing. Removal: permanent while the two rules exist.
import assert from "node:assert/strict";
import { test } from "node:test";

import { cellule, partDeDebitEnCorrection, totalDePlage } from "../src/index.ts";
import type { Cellule, PeriodeCompte } from "../src/index.ts";

// The threshold of the cases: a value given by the caller, no longer a floor of the code.
const PLANCHER = 5;
const v = (n: number): Cellule => cellule(n, PLANCHER);
const m = (seuil = PLANCHER): Cellule => ({ state: "masked", threshold: seuil });
const masquee = (seuil: number): Cellule => ({ state: "masked", threshold: seuil });

// ---- totalDePlage ------------------------------------------------------------------------------------------------------------------
const TROIS_VISIBLES: PeriodeCompte[] = [
  { period: "2026-Q1", count: v(10) },
  { period: "2026-Q2", count: v(7) },
  { period: "2026-Q3", count: v(5) },
];

test("totalDePlage: the sum of the counts when no period of the range is masked", () => {
  assert.deepEqual(totalDePlage(TROIS_VISIBLES, "2026-Q1", "2026-Q3"), { state: "value", value: 22 });
  assert.deepEqual(totalDePlage(TROIS_VISIBLES, "2026-Q2", "2026-Q3"), { state: "value", value: 12 });
  assert.deepEqual(totalDePlage(TROIS_VISIBLES, "2026-Q2", "2026-Q2"), { state: "value", value: 7 });
});

test("totalDePlage: one masked period masks the total, whatever the others are, and no value is kept", () => {
  const donnees: PeriodeCompte[] = [
    { period: "2026-Q1", count: v(500) },
    { period: "2026-Q2", count: m() },
    { period: "2026-Q3", count: v(500) },
  ];
  const t = totalDePlage(donnees, "2026-Q1", "2026-Q3");
  assert.deepEqual(t, { state: "masked", threshold: PLANCHER });
  assert.equal("value" in t, false);
});

test("totalDePlage: a masked period outside the range does not mask the total", () => {
  const donnees: PeriodeCompte[] = [
    { period: "2026-Q1", count: m() },
    { period: "2026-Q2", count: v(8) },
    { period: "2026-Q3", count: v(9) },
  ];
  assert.deepEqual(totalDePlage(donnees, "2026-Q2", "2026-Q3"), { state: "value", value: 17 });
});

test("totalDePlage: the masked total carries the highest threshold met, and its own when it is the only one", () => {
  const donnees: PeriodeCompte[] = [
    { period: "2026-Q1", count: m(10) },
    { period: "2026-Q2", count: m(7) },
    { period: "2026-Q3", count: m(PLANCHER) },
  ];
  assert.deepEqual(totalDePlage(donnees, "2026-Q1", "2026-Q3"), { state: "masked", threshold: 10 });
  assert.deepEqual(totalDePlage(donnees, "2026-Q2", "2026-Q3"), { state: "masked", threshold: 7 });
  assert.deepEqual(totalDePlage(donnees, "2026-Q3", "2026-Q3"), { state: "masked", threshold: PLANCHER });
});

test("totalDePlage: the range crosses a year boundary", () => {
  const donnees: PeriodeCompte[] = [
    { period: "2025-Q4", count: v(6) },
    { period: "2026-Q1", count: v(6) },
  ];
  assert.deepEqual(totalDePlage(donnees, "2025-Q4", "2026-Q1"), { state: "value", value: 12 });
});

test("totalDePlage: a missing period, a duplicated one or a bad range is a caller error, with its message", () => {
  assert.throws(() => totalDePlage([{ period: "2026-Q1", count: v(6) }], "2026-Q1", "2026-Q2"), { name: "TypeError", message: "plage : période manquante" });
  assert.throws(
    () => totalDePlage([{ period: "2026-Q1", count: v(6) }, { period: "2026-Q1", count: v(7) }], "2026-Q1", "2026-Q1"),
    { name: "TypeError", message: "plage : période en double" },
  );
  assert.throws(() => totalDePlage([], "2026-Q3", "2026-Q1"), { name: "TypeError", message: "plage : trimestres attendus, dans l'ordre" });
  assert.throws(() => totalDePlage([], "bad", "2026-Q1"), { name: "TypeError", message: "plage : trimestres attendus, dans l'ordre" });
  assert.throws(() => totalDePlage([], "2026-Q1", "bad"), { name: "TypeError", message: "plage : trimestres attendus, dans l'ordre" });
});

// ---- partDeDebitEnCorrection -------------------------------------------------------------------------------------------------------
test("partDeDebitEnCorrection: the share is given only when neither term is masked", () => {
  assert.deepEqual(partDeDebitEnCorrection(v(10), v(30)), { state: "value", value: 25 });
  assert.deepEqual(partDeDebitEnCorrection(v(12), v(12)), { state: "value", value: 50 });
  assert.deepEqual(partDeDebitEnCorrection(m(), v(30)), { state: "masked", threshold: PLANCHER });
  assert.deepEqual(partDeDebitEnCorrection(v(10), m()), { state: "masked", threshold: PLANCHER });
  assert.deepEqual(partDeDebitEnCorrection(m(), m()), { state: "masked", threshold: PLANCHER });
});

test("partDeDebitEnCorrection: the masked share carries the highest threshold met, and no value", () => {
  assert.deepEqual(partDeDebitEnCorrection(masquee(8), masquee(6)), { state: "masked", threshold: 8 });
  assert.deepEqual(partDeDebitEnCorrection(masquee(6), masquee(8)), { state: "masked", threshold: 8 });
  assert.deepEqual(partDeDebitEnCorrection(masquee(9), v(30)), { state: "masked", threshold: 9 });
  assert.deepEqual(partDeDebitEnCorrection(v(30), masquee(9)), { state: "masked", threshold: 9 });
  assert.equal("value" in partDeDebitEnCorrection(m(), v(30)), false);
});

test("partDeDebitEnCorrection: the share in percent is rounded to one decimal", () => {
  assert.deepEqual(partDeDebitEnCorrection(v(10), v(25)), { state: "value", value: 28.6 });
  assert.deepEqual(partDeDebitEnCorrection(v(5), v(15)), { state: "value", value: 25 });
  assert.deepEqual(partDeDebitEnCorrection(v(5), v(1000)), { state: "value", value: 0.5 });
  assert.deepEqual(partDeDebitEnCorrection(v(5), v(5)), { state: "value", value: 50 });
});
